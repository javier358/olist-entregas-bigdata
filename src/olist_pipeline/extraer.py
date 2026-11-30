"""Extracción: lee los 7 archivos CSV de Olist desde HDFS con un esquema declarado.

Declarar el esquema (en vez de dejar que Spark lo adivine) evita sorpresas: si un archivo cambia
de forma, el programa falla de inmediato y con un mensaje claro (modo FAILFAST).
"""
from pyspark.sql.types import (DoubleType, IntegerType, StringType, StructField, StructType,
                               TimestampType)

S, I, D, T = StringType(), IntegerType(), DoubleType(), TimestampType()


def _esquema(*campos):
    return StructType([StructField(nombre, tipo, True) for nombre, tipo in campos])


ESQUEMAS = {
    "orders": _esquema(
        ("order_id", S), ("customer_id", S), ("order_status", S), ("order_purchase_timestamp", T),
        ("order_approved_at", T), ("order_delivered_carrier_date", T),
        ("order_delivered_customer_date", T), ("order_estimated_delivery_date", T)),
    "order_items": _esquema(
        ("order_id", S), ("order_item_id", I), ("product_id", S), ("seller_id", S),
        ("shipping_limit_date", T), ("price", D), ("freight_value", D)),
    "order_payments": _esquema(
        ("order_id", S), ("payment_sequential", I), ("payment_type", S),
        ("payment_installments", I), ("payment_value", D)),
    "order_reviews": _esquema(
        ("review_id", S), ("order_id", S), ("review_score", I), ("review_comment_title", S),
        ("review_comment_message", S), ("review_creation_date", T), ("review_answer_timestamp", T)),
    "customers": _esquema(
        ("customer_id", S), ("customer_unique_id", S), ("customer_zip_code_prefix", S),
        ("customer_city", S), ("customer_state", S)),
    "sellers": _esquema(
        ("seller_id", S), ("seller_zip_code_prefix", S), ("seller_city", S), ("seller_state", S)),
    "products": _esquema(
        ("product_id", S), ("product_category_name", S), ("product_name_lenght", I),
        ("product_description_lenght", I), ("product_photos_qty", I), ("product_weight_g", D),
        ("product_length_cm", D), ("product_height_cm", D), ("product_width_cm", D)),
}


def leer_csv(spark, carpeta, nombre):
    """Lee olist_<nombre>_dataset.csv respetando comillas y saltos de línea dentro de los textos."""
    return (spark.read
            .option("header", True)
            .option("multiLine", True)
            .option("quote", '"').option("escape", '"')
            .option("mode", "FAILFAST")
            .schema(ESQUEMAS[nombre])
            .csv(f"{carpeta}/olist_{nombre}_dataset.csv"))


def leer_todo(spark, carpeta):
    """Devuelve un diccionario {nombre: DataFrame} con los 7 archivos."""
    return {nombre: leer_csv(spark, carpeta, nombre) for nombre in ESQUEMAS}
