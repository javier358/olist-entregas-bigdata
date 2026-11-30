"""Configuración en un solo lugar. Todo se puede cambiar con variables de entorno, sin tocar el código."""
import os

HDFS_BASE = os.getenv("OLIST_HDFS", "hdfs://127.0.0.1:9000/user/certus/olist")
ORIGINAL = f"{HDFS_BASE}/original"
PLATA = os.getenv("OLIST_PLATA", f"{HDFS_BASE}/aa4/plata")
ORO = os.getenv("OLIST_ORO", f"{HDFS_BASE}/aa4/oro")

MONGO_URI = os.getenv("OLIST_MONGO_URI", "mongodb://127.0.0.1:27017/?replicaSet=rs0")
MONGO_DB = os.getenv("OLIST_MONGO_DB", "olist_aa4")

VERSION_REGLAS = "2.0"

# Semáforo de posventa (días de atraso en la entrega). Sale de la AA3: desde 8 días la
# calificación promedio cae a 1,7 estrellas.
DIAS_AMBAR = 1
DIAS_ROJO = 8

# Modelo de riesgo: aprende con los pedidos comprados antes de este mes y se prueba después.
MES_CORTE = os.getenv("OLIST_MES_CORTE", "2018-01")
SEMILLA = 42

# Estados de pedido que todavía no llegan al cliente.
ESTADOS_EN_CAMINO = ("created", "approved", "invoiced", "processing", "shipped")
