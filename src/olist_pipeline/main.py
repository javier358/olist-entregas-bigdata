"""Proceso completo: extraer -> revisar calidad -> transformar -> riesgo -> cargar.

    spark-submit --py-files dist/olist_pipeline.zip src/olist_pipeline/main.py
    (o simplemente: bash scripts/ejecutar.sh)

Control de errores: cada etapa queda registrada en el log. Si la calidad falla, no se carga nada
(código de salida 2); si MongoDB no responde, código 3; cualquier otro error, código 1.
Spark siempre se apaga al final, aunque haya un error.
"""
import json
import logging
import os
import shutil
import sys
import tempfile
import time
from pathlib import Path

from pymongo.errors import PyMongoError
from pyspark.sql import SparkSession
from pyspark.sql import functions as F

if __package__ in (None, ""):  # permite ejecutarlo como archivo con spark-submit
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    __package__ = "olist_pipeline"

from olist_pipeline import calidad, cargar, config, extraer, riesgo, transformar  # noqa: E402
from olist_pipeline.calidad import ErrorCalidadDatos  # noqa: E402

log = logging.getLogger("olist_pipeline")
RESULTADOS = Path(os.getenv("OLIST_RESULTADOS", "/opt/certus-bigdata/results"))


def configurar_log():
    RESULTADOS.mkdir(parents=True, exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[logging.StreamHandler(sys.stdout),
                                  logging.FileHandler(RESULTADOS / "aa4-pipeline.log", encoding="utf-8")])


def crear_spark(nombre="AA4 - Solucion integral entregas y posventa"):
    spark = SparkSession.builder.appName(nombre).getOrCreate()
    spark.sparkContext.setLogLevel("WARN")
    # Envía el paquete a los ejecutores para que puedan usar las funciones de carga.
    carpeta = Path(__file__).resolve().parent
    zip_base = Path(tempfile.mkdtemp()) / "olist_pipeline"
    shutil.make_archive(str(zip_base), "zip", root_dir=carpeta.parent, base_dir="olist_pipeline")
    spark.sparkContext.addPyFile(f"{zip_base}.zip")
    return spark


class Cronometro:
    def __init__(self):
        self.tiempos = {}

    def etapa(self, nombre):
        cron = self

        class _Etapa:
            def __enter__(self):
                log.info("Inicio: %s", nombre)
                self.t0 = time.time()

            def __exit__(self, tipo, *_):
                cron.tiempos[nombre] = round(time.time() - self.t0, 2)
                if tipo is None:
                    log.info("Fin: %s (%.2f s)", nombre, cron.tiempos[nombre])
        return _Etapa()


def documentos_pedido(hechos, plata):
    art = (plata["articulos_pedido"].join(plata["productos"].select("id_producto", "categoria"), "id_producto", "left")
           .groupBy("id_pedido").agg(F.collect_list(F.struct(
               "nro_articulo", "id_producto", "categoria", "id_vendedor",
               F.col("precio").cast("double").alias("precio"),
               F.col("flete").cast("double").alias("flete"))).alias("articulos")))
    pag = plata["pagos"].groupBy("id_pedido").agg(F.collect_list(F.struct(
        "nro_pago", "tipo_pago", "cuotas", F.col("monto").cast("double").alias("monto"))).alias("pagos"))
    return (hechos.select("id_pedido", "estado_pedido", "fecha_compra", "id_cliente", "estado_cliente",
                          "importe_pagado", "a_tiempo", "fecha_entrega", "fecha_prometida", "dias_atraso",
                          "semaforo", "puntaje", "tiene_comentario")
            .join(art, "id_pedido", "left").join(pag, "id_pedido", "left"))


def a_dict(filas, dimension):
    return [{"dimension": dimension, "grupo": str(r["grupo"]), "pedidos": int(r["pedidos"]),
             "porcentaje_a_tiempo": float(r["porcentaje_a_tiempo"]),
             "dias_promedio": None if r["dias_promedio"] is None else float(r["dias_promedio"]),
             "puntaje_promedio": None if r["puntaje_promedio"] is None else float(r["puntaje_promedio"])}
            for r in filas]


def ejecutar():
    configurar_log()
    cron = Cronometro()
    spark = None
    try:
        spark = crear_spark()
        ejecucion_id = spark.sparkContext.applicationId
        log.info("Ejecución %s | reglas %s", ejecucion_id, config.VERSION_REGLAS)

        with cron.etapa("1 extraer"):
            crudo = extraer.leer_todo(spark, config.ORIGINAL)
        with cron.etapa("2 limpiar y revisar calidad"):
            plata = transformar.limpiar(crudo)
            informe = calidad.revisar(plata)
            calidad.validar(informe)  # si falla, se detiene aquí y no se carga nada
            for nombre, df in plata.items():
                df.write.mode("overwrite").parquet(f"{config.PLATA}/{nombre}")
            plata = {n: spark.read.parquet(f"{config.PLATA}/{n}") for n in plata}
        with cron.etapa("3 tabla de hechos (oro)"):
            transformar.construir_hechos(plata).write.mode("overwrite").partitionBy("anio_mes") \
                .parquet(f"{config.ORO}/hechos_pedido")
            hechos = spark.read.parquet(f"{config.ORO}/hechos_pedido").cache()
            total = hechos.count()
        with cron.etapa("4 modelo de riesgo y alertas"):
            modelo, historial, metricas = riesgo.entrenar(hechos)
            alertas_df = riesgo.generar_alertas(modelo, historial, hechos, metricas)
            alertas = [dict(r.asDict(), ejecucion_id=ejecucion_id) for r in alertas_df.collect()]
            log.info("Modelo: AUC %.3f | alertas %d", metricas["auc"], len(alertas))
        with cron.etapa("5 cargar MongoDB"):
            cliente = cargar.conectar()
            bd = cliente[config.MONGO_DB]
            cargar.preparar_base(bd)
            cargar.cargar_pedidos(documentos_pedido(hechos, plata))
            indicadores = []
            for dim, col in (("estado", "estado_cliente"), ("mes", "anio_mes"), ("categoria", "categoria_principal")):
                indicadores += a_dict(transformar.indicadores_por(hechos, col).collect(), dim)
            general = transformar.indicadores_por(hechos.withColumn("todo", F.lit("TODOS")), "todo").collect()
            indicadores += a_dict(general, "general")
            for d in indicadores:
                d["ejecucion_id"] = ejecucion_id
            semaforo = {r["semaforo"]: r["count"] for r in hechos.groupBy("semaforo").count().collect()}
            ejecucion = {"_id": ejecucion_id, "fecha": cargar.ahora(), "estado": "completa",
                         "version_reglas": config.VERSION_REGLAS, "pedidos": total, "calidad": informe,
                         "modelo": metricas, "semaforo": semaforo, "tiempos_segundos": dict(cron.tiempos)}
            cargar.guardar_resultados(cliente, config.MONGO_DB, ejecucion, indicadores, alertas)

        # Se agrega el tiempo de la carga, que termina después de la transacción.
        bd["ejecuciones"].update_one({"_id": ejecucion_id}, {"$set": {"tiempos_segundos": dict(cron.tiempos)}})

        resumen = {"ejecucion_id": ejecucion_id, "pedidos": total, "calidad": informe, "modelo": metricas,
                   "semaforo": semaforo, "alertas": len(alertas), "tiempos_segundos": cron.tiempos,
                   "pedidos_en_mongodb": bd["pedidos"].count_documents({})}
        (RESULTADOS / "aa4-resumen.json").write_text(json.dumps(resumen, indent=2, ensure_ascii=False, default=str),
                                                     encoding="utf-8")
        log.info("PROCESO_OK %s", json.dumps(cron.tiempos))
        return 0
    except ErrorCalidadDatos as e:
        log.error("Calidad de datos: %s. No se cargó nada.", e)
        return 2
    except PyMongoError as e:
        log.error("MongoDB no respondió o rechazó la escritura: %s", e)
        return 3
    except Exception:
        log.exception("Error inesperado")
        return 1
    finally:
        if spark is not None:
            spark.stop()


if __name__ == "__main__":
    sys.exit(ejecutar())
