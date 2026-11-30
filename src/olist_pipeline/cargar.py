"""Carga: guarda los resultados en MongoDB cuidando las propiedades ACID.

- Atomicidad: indicadores, alertas y el registro de la ejecución se guardan en UNA transacción:
  o se guarda todo o no se guarda nada.
- Consistencia: reglas de validación ($jsonSchema) e índices únicos rechazan datos imposibles
  o repetidos.
- Aislamiento: la transacción lee una "foto" fija de los datos (readConcern snapshot); nadie ve
  los cambios a medias.
- Durabilidad: se confirma con writeConcern "majority" y diario (j=True): lo confirmado queda en
  disco aunque el servidor se reinicie.
"""
from datetime import datetime, timezone

from pymongo import ASCENDING, DESCENDING, MongoClient, ReplaceOne
from pymongo.read_concern import ReadConcern
from pymongo.write_concern import WriteConcern

from . import config

ESCRITURA_SEGURA = WriteConcern("majority", j=True)

VALIDADORES = {
    "pedidos": {"$jsonSchema": {
        "bsonType": "object",
        "required": ["_id", "estado_pedido", "fecha_compra", "cliente", "articulos", "semaforo"],
        "properties": {
            "_id": {"bsonType": "string"},
            "estado_pedido": {"enum": ["delivered", "shipped", "canceled", "unavailable", "invoiced",
                                       "processing", "created", "approved"]},
            "fecha_compra": {"bsonType": "date"},
            "cliente": {"bsonType": "object", "required": ["id_cliente", "estado"]},
            "articulos": {"bsonType": "array"},
            "semaforo": {"enum": ["verde", "ambar", "rojo", "en_camino", "sin_entrega"]},
            "resena": {"bsonType": ["object", "null"],
                       "properties": {"puntaje": {"bsonType": "int", "minimum": 1, "maximum": 5}}},
        }}},
    "indicadores": {"$jsonSchema": {
        "bsonType": "object", "required": ["ejecucion_id", "dimension", "grupo", "pedidos", "porcentaje_a_tiempo"],
        "properties": {"dimension": {"enum": ["estado", "mes", "categoria", "general"]},
                       "porcentaje_a_tiempo": {"bsonType": "double", "minimum": 0, "maximum": 100}}}},
    "alertas_posventa": {"$jsonSchema": {
        "bsonType": "object", "required": ["ejecucion_id", "id_pedido", "tipo", "nivel"],
        "properties": {"tipo": {"enum": ["riesgo_de_atraso", "entregado_con_atraso"]},
                       "nivel": {"enum": ["alto", "medio", "bajo"]}}}},
    "ejecuciones": {"$jsonSchema": {
        "bsonType": "object", "required": ["_id", "fecha", "estado", "version_reglas"]}},
}

INDICES = {
    "pedidos": [([("cliente.estado", ASCENDING), ("semaforo", ASCENDING)], {}),
                ([("fecha_compra", DESCENDING)], {})],
    "indicadores": [([("ejecucion_id", ASCENDING), ("dimension", ASCENDING), ("grupo", ASCENDING)],
                     {"unique": True})],
    "alertas_posventa": [([("ejecucion_id", ASCENDING), ("id_pedido", ASCENDING)], {"unique": True}),
                         ([("ejecucion_id", ASCENDING), ("nivel", ASCENDING), ("probabilidad", DESCENDING)], {})],
}


def conectar(uri=config.MONGO_URI):
    """Conexión con reintentos de escritura y un tiempo máximo para no quedarse colgado."""
    cliente = MongoClient(uri, retryWrites=True, serverSelectionTimeoutMS=10000)
    cliente.admin.command("ping")  # falla aquí, con un mensaje claro, si MongoDB no responde
    return cliente


def preparar_base(bd):
    """Crea (o actualiza) colecciones, reglas de validación e índices. Se puede repetir sin problema."""
    existentes = bd.list_collection_names()
    for nombre, regla in VALIDADORES.items():
        if nombre in existentes:
            bd.command("collMod", nombre, validator=regla, validationLevel="strict")
        else:
            bd.create_collection(nombre, validator=regla, validationLevel="strict")
    for nombre, indices in INDICES.items():
        for campos, opciones in indices:
            bd[nombre].create_index(campos, **opciones)


def _documento(r):
    """Fila de Spark -> documento de pedido (artículos y pagos van dentro, como una boleta)."""
    return {
        "_id": r["id_pedido"],
        "estado_pedido": r["estado_pedido"],
        "fecha_compra": r["fecha_compra"],
        "cliente": {"id_cliente": r["id_cliente"], "estado": r["estado_cliente"]},
        "articulos": [a.asDict() for a in (r["articulos"] or [])],
        "pagos": [p.asDict() for p in (r["pagos"] or [])],
        "importe_pagado": float(r["importe_pagado"]) if r["importe_pagado"] is not None else None,
        "entrega": {"a_tiempo": r["a_tiempo"], "fecha_entrega": r["fecha_entrega"],
                    "fecha_prometida": r["fecha_prometida"], "dias_atraso": r["dias_atraso"]},
        "semaforo": r["semaforo"],
        "resena": _resena(r),
    }


def _resena(r):
    if r["puntaje"] is None:
        return None
    return {"puntaje": int(r["puntaje"]), "tiene_comentario": bool(r["tiene_comentario"])}


def cargar_pedidos(documentos_df, uri=config.MONGO_URI, base=config.MONGO_DB):
    """Carga en paralelo desde los ejecutores de Spark. ReplaceOne con upsert: si el proceso se
    repite, cada pedido se reemplaza por su código y nada se duplica (idempotente)."""
    def por_particion(filas):
        from pymongo import MongoClient as Cliente
        col = Cliente(uri)[base].get_collection("pedidos", write_concern=ESCRITURA_SEGURA)
        lote = []
        for fila in filas:
            d = _documento(fila)
            lote.append(ReplaceOne({"_id": d["_id"]}, d, upsert=True))
            if len(lote) == 2000:
                col.bulk_write(lote, ordered=False)
                lote = []
        if lote:
            col.bulk_write(lote, ordered=False)

    documentos_df.foreachPartition(por_particion)


def guardar_resultados(cliente, base, ejecucion, indicadores, alertas):
    """Guarda en una sola transacción ACID. Si algo falla en medio, MongoDB deshace todo."""
    bd = cliente[base]

    def operaciones(sesion):
        bd["indicadores"].insert_many(indicadores, session=sesion)
        if alertas:
            bd["alertas_posventa"].insert_many(alertas, session=sesion)
        bd["ejecuciones"].insert_one(ejecucion, session=sesion)

    with cliente.start_session() as sesion:
        sesion.with_transaction(operaciones, read_concern=ReadConcern("snapshot"),
                                write_concern=ESCRITURA_SEGURA)


def ahora():
    return datetime.now(timezone.utc)
