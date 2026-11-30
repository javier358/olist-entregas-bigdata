"""Pruebas de las reglas del negocio con datos pequeños hechos a mano (no son datos de Olist)."""
from datetime import datetime

import pytest

from olist_pipeline import calidad, transformar

F1 = datetime(2018, 1, 1, 10, 0)
PROMETIDA = datetime(2018, 1, 10)


def _tablas(spark, entrega=datetime(2018, 1, 8), estado="delivered", resenas=None):
    """Un pedido con 2 artículos y 2 pagos."""
    return {
        "clientes": spark.createDataFrame([("c1", "u1", "01000", "sao paulo", "SP")],
                                          "id_cliente string, id_cliente_unico string, codigo_postal string, "
                                          "ciudad string, estado string"),
        "vendedores": spark.createDataFrame([("v1", "20000", "rio", "RJ")],
                                            "id_vendedor string, codigo_postal string, ciudad string, estado string"),
        "productos": spark.createDataFrame([("p1", "esporte", 500.0, 1)],
                                           "id_producto string, categoria string, peso_g double, fotos int"),
        "pedidos": spark.createDataFrame(
            [("o1", "c1", estado, F1, F1, F1, entrega, PROMETIDA)],
            "id_pedido string, id_cliente string, estado_pedido string, fecha_compra timestamp, "
            "fecha_aprobacion timestamp, fecha_envio timestamp, fecha_entrega timestamp, fecha_prometida timestamp"),
        "articulos_pedido": spark.createDataFrame(
            [("o1", 1, "p1", "v1", F1, 10.0, 2.0), ("o1", 2, "p1", "v1", F1, 15.0, 3.0)],
            "id_pedido string, nro_articulo int, id_producto string, id_vendedor string, "
            "fecha_limite_envio timestamp, precio double, flete double"),
        "pagos": spark.createDataFrame([("o1", 1, "credit_card", 3, 20.0), ("o1", 2, "voucher", 1, 10.0)],
                                       "id_pedido string, nro_pago int, tipo_pago string, cuotas int, monto double"),
        "resenas": spark.createDataFrame(
            resenas or [("r1", "o1", 5, True, datetime(2018, 1, 9))],
            "id_resena string, id_pedido string, puntaje int, tiene_comentario boolean, fecha_resena timestamp"),
    }


def test_un_pedido_queda_en_una_sola_fila(spark):
    hechos = transformar.construir_hechos(_tablas(spark))
    fila = hechos.collect()
    assert len(fila) == 1  # 2 artículos x 2 pagos no deben convertirse en 4 filas
    assert fila[0]["cantidad_articulos"] == 2
    assert float(fila[0]["importe_articulos"]) == 25.0
    assert float(fila[0]["importe_pagado"]) == 30.0
    assert fila[0]["misma_region"] == 0  # cliente en SP, vendedor en RJ


@pytest.mark.parametrize("entrega, esperado, atraso", [
    (datetime(2018, 1, 8), "verde", 0),
    (datetime(2018, 1, 12), "ambar", 2),
    (datetime(2018, 1, 20), "rojo", 10),
])
def test_semaforo_segun_dias_de_atraso(spark, entrega, esperado, atraso):
    fila = transformar.construir_hechos(_tablas(spark, entrega=entrega)).first()
    assert fila["semaforo"] == esperado
    assert fila["dias_atraso"] == atraso


def test_pedido_en_camino(spark):
    fila = transformar.construir_hechos(_tablas(spark, entrega=None, estado="shipped")).first()
    assert fila["semaforo"] == "en_camino"
    assert fila["a_tiempo"] is None


def test_se_usa_la_ultima_resena(spark):
    resenas = [("r1", "o1", 5, False, datetime(2018, 1, 9)), ("r2", "o1", 1, True, datetime(2018, 1, 15))]
    fila = transformar.construir_hechos(_tablas(spark, resenas=resenas)).first()
    assert fila["puntaje"] == 1


def test_calidad_detiene_si_hay_claves_repetidas(spark):
    t = _tablas(spark)
    t["pedidos"] = t["pedidos"].unionByName(t["pedidos"])  # el mismo pedido dos veces
    informe = calidad.revisar(t)
    assert informe["claves_repetidas"]["pedidos"] == 1
    with pytest.raises(calidad.ErrorCalidadDatos):
        calidad.validar(informe)


def test_calidad_pasa_con_datos_correctos(spark):
    assert calidad.validar(calidad.revisar(_tablas(spark)))


def test_indicador_porcentaje_a_tiempo(spark):
    hechos = transformar.construir_hechos(_tablas(spark))
    fila = transformar.indicadores_por(hechos, "estado_cliente").first()
    assert fila["grupo"] == "SP" and fila["porcentaje_a_tiempo"] == 100.0
