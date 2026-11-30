"""Transformación: de los CSV originales a tablas limpias (plata) y a la tabla de hechos (oro).

Cada función recibe DataFrames y devuelve DataFrames, sin leer ni escribir archivos. Así se pueden
probar con datos pequeños (ver tests/) y reutilizar en el notebook.
"""
from pyspark.sql import Window
from pyspark.sql import functions as F
from pyspark.sql.types import DecimalType

from . import config

DINERO = DecimalType(10, 2)


# ------------------------------------------------------------------ plata: nombres, tipos y reglas
def limpiar(crudo):
    """Recibe {nombre: DataFrame crudo} y devuelve las 7 tablas limpias con nombres en español."""
    c = crudo
    return {
        "clientes": c["customers"].select(
            F.col("customer_id").alias("id_cliente"),
            F.col("customer_unique_id").alias("id_cliente_unico"),
            F.col("customer_zip_code_prefix").alias("codigo_postal"),
            F.col("customer_city").alias("ciudad"),
            F.upper("customer_state").alias("estado")),
        "vendedores": c["sellers"].select(
            F.col("seller_id").alias("id_vendedor"),
            F.col("seller_zip_code_prefix").alias("codigo_postal"),
            F.col("seller_city").alias("ciudad"),
            F.upper("seller_state").alias("estado")),
        "productos": c["products"].select(
            F.col("product_id").alias("id_producto"),
            F.coalesce("product_category_name", F.lit("sin_categoria")).alias("categoria"),
            F.col("product_weight_g").alias("peso_g"),
            F.col("product_photos_qty").alias("fotos")),
        "pedidos": c["orders"].select(
            F.col("order_id").alias("id_pedido"),
            F.col("customer_id").alias("id_cliente"),
            F.col("order_status").alias("estado_pedido"),
            F.col("order_purchase_timestamp").alias("fecha_compra"),
            F.col("order_approved_at").alias("fecha_aprobacion"),
            F.col("order_delivered_carrier_date").alias("fecha_envio"),
            F.col("order_delivered_customer_date").alias("fecha_entrega"),
            F.col("order_estimated_delivery_date").alias("fecha_prometida")),
        "articulos_pedido": c["order_items"].select(
            F.col("order_id").alias("id_pedido"),
            F.col("order_item_id").alias("nro_articulo"),
            F.col("product_id").alias("id_producto"),
            F.col("seller_id").alias("id_vendedor"),
            F.col("shipping_limit_date").alias("fecha_limite_envio"),
            F.col("price").cast(DINERO).alias("precio"),
            F.col("freight_value").cast(DINERO).alias("flete")),
        "pagos": c["order_payments"].select(
            F.col("order_id").alias("id_pedido"),
            F.col("payment_sequential").alias("nro_pago"),
            F.col("payment_type").alias("tipo_pago"),
            F.col("payment_installments").alias("cuotas"),
            F.col("payment_value").cast(DINERO).alias("monto")),
        "resenas": c["order_reviews"].select(
            F.col("review_id").alias("id_resena"),
            F.col("order_id").alias("id_pedido"),
            F.col("review_score").alias("puntaje"),
            F.col("review_comment_message").isNotNull().alias("tiene_comentario"),
            F.col("review_creation_date").alias("fecha_resena")),
    }


CLAVES = {"clientes": ["id_cliente"], "vendedores": ["id_vendedor"], "productos": ["id_producto"],
          "pedidos": ["id_pedido"], "articulos_pedido": ["id_pedido", "nro_articulo"],
          "pagos": ["id_pedido", "nro_pago"], "resenas": ["id_resena", "id_pedido"]}


# ------------------------------------------------------------------ oro: una fila por pedido
def ultima_resena(resenas):
    """Si un pedido tiene varias reseñas, se queda con la más reciente."""
    orden = Window.partitionBy("id_pedido").orderBy(F.col("fecha_resena").desc(), F.col("id_resena"))
    return (resenas.withColumn("n", F.row_number().over(orden)).where("n = 1")
            .select("id_pedido", "puntaje", "tiene_comentario"))


def construir_hechos(t):
    """Une las 7 tablas en una fila por pedido con todo lo necesario para indicadores y riesgo.

    Los artículos y pagos se resumen ANTES de unir, para no multiplicar filas (un pedido con
    3 artículos y 2 pagos no debe convertirse en 6 filas).
    """
    art = (t["articulos_pedido"]
           .join(t["productos"].select("id_producto", "categoria", "peso_g"), "id_producto", "left")
           .join(t["vendedores"].select("id_vendedor", F.col("estado").alias("estado_vendedor")),
                 "id_vendedor", "left"))
    res_art = art.groupBy("id_pedido").agg(
        F.count("*").alias("cantidad_articulos"),
        F.sum("precio").alias("importe_articulos"),
        F.sum("flete").alias("importe_flete"),
        F.round(F.sum(F.coalesce("peso_g", F.lit(0.0))) / 1000, 3).alias("peso_kg"),
        F.first("categoria", ignorenulls=True).alias("categoria_principal"),
        F.first("id_vendedor", ignorenulls=True).alias("vendedor_principal"),
        F.first("estado_vendedor", ignorenulls=True).alias("estado_vendedor"),
        F.min("fecha_limite_envio").alias("fecha_limite_envio"))
    res_pag = t["pagos"].groupBy("id_pedido").agg(
        F.sum("monto").alias("importe_pagado"),
        F.max("cuotas").alias("cuotas"),
        F.first("tipo_pago").alias("tipo_pago"))

    entregado = ((F.col("estado_pedido") == "delivered") & F.col("fecha_entrega").isNotNull()
                 & F.col("fecha_prometida").isNotNull())
    hechos = (t["pedidos"]
              .join(t["clientes"].select("id_cliente", F.col("estado").alias("estado_cliente")),
                    "id_cliente", "left")
              .join(res_art, "id_pedido", "left")
              .join(res_pag, "id_pedido", "left")
              .join(ultima_resena(t["resenas"]), "id_pedido", "left")
              .withColumn("entrega_valida", entregado)
              .withColumn("a_tiempo", F.when(entregado, F.col("fecha_entrega") <= F.col("fecha_prometida")))
              .withColumn("dias_entrega", F.when(entregado, F.datediff("fecha_entrega", "fecha_compra")))
              .withColumn("dias_atraso", F.when(entregado, F.greatest(
                  F.datediff("fecha_entrega", "fecha_prometida"), F.lit(0))))
              .withColumn("dias_prometidos", F.datediff("fecha_prometida", "fecha_compra"))
              .withColumn("dias_para_despachar", F.datediff("fecha_limite_envio", "fecha_compra"))
              .withColumn("misma_region", (F.col("estado_cliente") == F.col("estado_vendedor")).cast("int"))
              .withColumn("mes_compra", F.month("fecha_compra"))
              .withColumn("anio_mes", F.date_format("fecha_compra", "yyyy-MM")))
    return marcar_semaforo(hechos)


def marcar_semaforo(hechos):
    """Semáforo de posventa: verde a tiempo, ámbar 1 a 7 días de atraso, rojo 8 o más.
    Los pedidos que aún no llegan quedan como 'en_camino'."""
    return hechos.withColumn(
        "semaforo",
        F.when(~F.col("entrega_valida"),
               F.when(F.col("estado_pedido").isin(*config.ESTADOS_EN_CAMINO), F.lit("en_camino"))
               .otherwise(F.lit("sin_entrega")))
        .when(F.col("dias_atraso") >= config.DIAS_ROJO, F.lit("rojo"))
        .when((F.col("dias_atraso") >= config.DIAS_AMBAR) | ~F.col("a_tiempo"), F.lit("ambar"))
        .otherwise(F.lit("verde")))


# ------------------------------------------------------------------ indicadores
def indicadores_por(hechos, columna):
    """% a tiempo, días promedio y calificación por estado, mes o categoría."""
    return (hechos.where("entrega_valida").groupBy(F.col(columna).alias("grupo")).agg(
        F.count("*").alias("pedidos"),
        F.round(100.0 * F.avg(F.col("a_tiempo").cast("int")), 2).alias("porcentaje_a_tiempo"),
        F.round(F.avg("dias_entrega"), 1).alias("dias_promedio"),
        F.round(F.avg("puntaje"), 2).alias("puntaje_promedio")))
