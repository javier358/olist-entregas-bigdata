"""Pruebas del historial que usa el modelo de riesgo (sin entrenar el modelo completo)."""
from olist_pipeline import riesgo


def test_vendedor_con_pocos_pedidos_se_parece_al_promedio(spark):
    # 1 pedido atrasado de un vendedor nuevo no debe darle 100 % de atraso.
    datos = spark.createDataFrame(
        [("v1", "SP-SP", 1.0, 5)] + [("v2", "SP-SP", 0.0, 5)] * 99,
        "vendedor_principal string, ruta string, atraso double, dias_entrega int")
    h = riesgo.historial(datos)
    tasa_v1 = h["vendedores"].where("vendedor_principal = 'v1'").first()["tasa_atraso_vendedor"]
    assert 0.01 < tasa_v1 < 0.1


def test_etiqueta_de_atraso(spark):
    hechos = spark.createDataFrame(
        [(True, "SP", "RJ"), (False, "SP", "SP"), (None, None, "SP")],
        "a_tiempo boolean, estado_cliente string, estado_vendedor string")
    for c in riesgo.BASICAS:
        hechos = hechos.withColumn(c, hechos["a_tiempo"].cast("double"))
    etiquetas = [r["atraso"] for r in riesgo.preparar(hechos).collect()]
    assert etiquetas == [0.0, 1.0, None]
