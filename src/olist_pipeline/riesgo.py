"""Alerta de posventa (la parte innovadora).

1. Un modelo de Spark MLlib aprende, con los pedidos ya entregados, qué pedidos suelen atrasarse.
   Solo usa datos que se conocen al momento de la compra: el plazo prometido, el flete, el peso,
   y cómo se portaron antes el vendedor y la ruta (estado del vendedor -> estado del cliente).
2. Para medir qué tan bueno es, aprende con las compras anteriores a config.MES_CORTE y se prueba
   con las posteriores, como en la vida real: se entrena con el pasado y se usa en el futuro.
3. Para avisar, se vuelve a entrenar con todo lo entregado y se generan dos listas:
   - riesgo_de_atraso: pedidos que aún no llegan y tienen alta probabilidad de atrasarse.
   - entregado_con_atraso: pedidos que ya llegaron 8 días tarde o más (semáforo rojo).
"""
from pyspark.ml import Pipeline
from pyspark.ml.classification import GBTClassifier
from pyspark.ml.evaluation import BinaryClassificationEvaluator
from pyspark.ml.feature import OneHotEncoder, StringIndexer, VectorAssembler
from pyspark.ml.functions import vector_to_array
from pyspark.sql import functions as F

from . import config

BASICAS = ["dias_prometidos", "dias_para_despachar", "importe_flete", "importe_articulos",
           "cantidad_articulos", "peso_kg", "misma_region", "mes_compra"]
HISTORIAL = ["tasa_atraso_vendedor", "pedidos_vendedor", "tasa_atraso_ruta", "dias_ruta", "margen_plazo"]
NUMERICAS = BASICAS + HISTORIAL
CATEGORICAS = ["estado_cliente", "estado_vendedor"]
PESO_PREVIO = 20  # suaviza vendedores con pocos pedidos: se parecen al promedio general


def preparar(hechos):
    """Columnas básicas en número y sin vacíos; etiqueta 1 = llegó tarde."""
    df = hechos
    for c in BASICAS:
        df = df.withColumn(c, F.coalesce(F.col(c).cast("double"), F.lit(0.0)))
    for c in CATEGORICAS:
        df = df.withColumn(c, F.coalesce(F.col(c), F.lit("NA")))
    df = df.withColumn("ruta", F.concat_ws("-", "estado_vendedor", "estado_cliente"))
    return df.withColumn("atraso", F.when(F.col("a_tiempo"), 0.0).when(F.col("a_tiempo") == F.lit(False), 1.0))


def historial(entregados):
    """Cómo se portaron antes vendedores y rutas. Se calcula solo con pedidos del pasado."""
    tasa_global = entregados.agg(F.avg("atraso")).first()[0]
    dias_global = entregados.agg(F.avg("dias_entrega")).first()[0]
    vendedores = entregados.groupBy("vendedor_principal").agg(
        F.count("*").alias("pedidos_vendedor"),
        ((F.sum("atraso") + PESO_PREVIO * tasa_global) / (F.count("*") + PESO_PREVIO)).alias("tasa_atraso_vendedor"))
    rutas = entregados.groupBy("ruta").agg(
        ((F.sum("atraso") + PESO_PREVIO * tasa_global) / (F.count("*") + PESO_PREVIO)).alias("tasa_atraso_ruta"),
        ((F.sum("dias_entrega") + PESO_PREVIO * dias_global) / (F.count("*") + PESO_PREVIO)).alias("dias_ruta"))
    return {"tasa_global": tasa_global, "dias_global": dias_global, "vendedores": vendedores, "rutas": rutas}


def con_historial(df, h):
    return (df.join(h["vendedores"], "vendedor_principal", "left").join(h["rutas"], "ruta", "left")
            .fillna({"pedidos_vendedor": 0.0, "tasa_atraso_vendedor": h["tasa_global"],
                     "tasa_atraso_ruta": h["tasa_global"], "dias_ruta": h["dias_global"]})
            .withColumn("pedidos_vendedor", F.col("pedidos_vendedor").cast("double"))
            .withColumn("margen_plazo", F.col("dias_prometidos") - F.col("dias_ruta")))


def _tubo():
    indices = [StringIndexer(inputCol=c, outputCol=f"{c}_idx", handleInvalid="keep") for c in CATEGORICAS]
    unos = OneHotEncoder(inputCols=[f"{c}_idx" for c in CATEGORICAS],
                         outputCols=[f"{c}_vec" for c in CATEGORICAS], handleInvalid="keep")
    juntar = VectorAssembler(inputCols=NUMERICAS + [f"{c}_vec" for c in CATEGORICAS], outputCol="variables")
    modelo = GBTClassifier(labelCol="atraso", featuresCol="variables", maxIter=60, maxDepth=5,
                           stepSize=0.1, seed=config.SEMILLA)
    return Pipeline(stages=indices + [unos, juntar, modelo])


def con_probabilidad(df):
    return df.withColumn("probabilidad", F.round(vector_to_array("probability")[1], 4))


def evaluar(pred):
    auc = BinaryClassificationEvaluator(labelCol="atraso", rawPredictionCol="rawPrediction",
                                        metricName="areaUnderROC").evaluate(pred)
    umbral = pred.approxQuantile("probabilidad", [0.9], 0.001)[0]
    fila = pred.agg(
        F.count("*").alias("n"), F.sum("atraso").alias("atrasos"),
        F.sum(F.when(F.col("probabilidad") >= umbral, 1).otherwise(0)).alias("n_top"),
        F.sum(F.when(F.col("probabilidad") >= umbral, F.col("atraso")).otherwise(0)).alias("atrasos_top"),
    ).first()
    return {"auc": round(auc, 3),
            "tasa_atraso_prueba": round(100 * fila["atrasos"] / fila["n"], 1),
            "precision_top10": round(100 * fila["atrasos_top"] / fila["n_top"], 1),
            "captura_top10": round(100 * fila["atrasos_top"] / fila["atrasos"], 1),
            "pedidos_prueba": int(fila["n"])}


def entrenar(hechos, mes_corte=config.MES_CORTE):
    """Evalúa con pasado/futuro y devuelve (modelo final, historial final, métricas)."""
    datos = preparar(hechos)
    entregados = datos.where("entrega_valida").cache()
    pasado = entregados.where(F.col("anio_mes") < mes_corte)
    futuro = entregados.where(F.col("anio_mes") >= mes_corte)

    h_pasado = historial(pasado)
    modelo_prueba = _tubo().fit(con_historial(pasado, h_pasado))
    pred = con_probabilidad(modelo_prueba.transform(con_historial(futuro, h_pasado))).cache()
    metricas = {"mes_corte": mes_corte, "pedidos_entreno": pasado.count(), **evaluar(pred)}
    pred.unpersist()

    # Modelo final para las alertas: aprende con todo lo entregado.
    h_total = historial(entregados)
    total = con_historial(entregados, h_total)
    modelo = _tubo().fit(total)
    prob = con_probabilidad(modelo.transform(total))
    metricas["umbral_alto"], metricas["umbral_medio"] = [
        round(x, 4) for x in prob.approxQuantile("probabilidad", [0.9, 0.75], 0.001)]
    entregados.unpersist()
    return modelo, h_total, metricas


def generar_alertas(modelo, h, hechos, metricas):
    """Devuelve un DataFrame con las alertas para atención al cliente."""
    datos = preparar(hechos)
    en_camino = con_probabilidad(modelo.transform(con_historial(datos.where("semaforo = 'en_camino'"), h)))
    riesgo = (en_camino
              .withColumn("nivel", F.when(F.col("probabilidad") >= metricas["umbral_alto"], "alto")
                          .when(F.col("probabilidad") >= metricas["umbral_medio"], "medio").otherwise("bajo"))
              .select("id_pedido", F.lit("riesgo_de_atraso").alias("tipo"), "nivel", "probabilidad",
                      F.lit(None).cast("int").alias("dias_atraso"), "estado_cliente", "categoria_principal",
                      "fecha_compra", "fecha_prometida"))
    atrasados = (hechos.where("semaforo = 'rojo'")
                 .select("id_pedido", F.lit("entregado_con_atraso").alias("tipo"), F.lit("alto").alias("nivel"),
                         F.lit(None).cast("double").alias("probabilidad"), "dias_atraso", "estado_cliente",
                         "categoria_principal", "fecha_compra", "fecha_prometida"))
    return riesgo.unionByName(atrasados)
