"""Prueba las cuatro propiedades ACID en la base olist_aa4 de MongoDB.

    python scripts/prueba_acid.py escribir     # A, C, I y la primera mitad de D
    sudo systemctl restart mongod              # se reinicia el servidor (durabilidad)
    python scripts/prueba_acid.py verificar    # segunda mitad de D

Ejemplo para entender ACID: una transferencia de dinero entre dos cuentas.
- Atomicidad: se descuenta de una cuenta y se abona en la otra, o no pasa nada. Nunca la mitad.
- Consistencia: no se aceptan datos que rompan las reglas (por ejemplo, un saldo negativo).
- Aislamiento: mientras la operación no termina, nadie más ve los cambios a medias.
- Durabilidad: lo que se confirmó no se pierde, aunque se vaya la luz.
"""
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

from pymongo import MongoClient
from pymongo.errors import DuplicateKeyError, OperationFailure, WriteError
from pymongo.read_concern import ReadConcern
from pymongo.write_concern import WriteConcern

URI = "mongodb://127.0.0.1:27017/?replicaSet=rs0"
SALIDA = Path("/opt/certus-bigdata/results/aa4-acid.json")
SEGURA = WriteConcern("majority", j=True)
MARCA = "prueba-durabilidad"


def ejecucion_actual(bd):
    return bd["ejecuciones"].find_one(sort=[("fecha", -1)])["_id"]


def atomicidad(cliente, bd):
    """Transacción con un indicador válido y otro inválido (127 % a tiempo). Debe fallar entera."""
    antes = bd["indicadores"].count_documents({"ejecucion_id": "prueba-acid"})
    error = None
    try:
        with cliente.start_session() as s:
            def operaciones(sesion):
                bd["indicadores"].insert_one({"ejecucion_id": "prueba-acid", "dimension": "estado", "grupo": "XX",
                                              "pedidos": 10, "porcentaje_a_tiempo": 90.0}, session=sesion)
                bd["indicadores"].insert_one({"ejecucion_id": "prueba-acid", "dimension": "estado", "grupo": "YY",
                                              "pedidos": 10, "porcentaje_a_tiempo": 127.0}, session=sesion)
            s.with_transaction(operaciones, read_concern=ReadConcern("snapshot"), write_concern=SEGURA)
    except (WriteError, OperationFailure) as e:
        error = type(e).__name__
    despues = bd["indicadores"].count_documents({"ejecucion_id": "prueba-acid"})
    return {"que_se_intento": "guardar 2 indicadores en una transaccion; el segundo tiene 127 % (imposible)",
            "error": error, "guardados_antes": antes, "guardados_despues": despues,
            "cumple": error is not None and antes == despues == 0}


def consistencia(bd):
    """Las reglas de validación y el índice único rechazan datos imposibles o repetidos."""
    r = {}
    try:
        bd["pedidos"].insert_one({"_id": "prueba-calificacion-7", "estado_pedido": "delivered",
                                  "fecha_compra": datetime.now(timezone.utc),
                                  "cliente": {"id_cliente": "x", "estado": "SP"}, "articulos": [],
                                  "semaforo": "verde", "resena": {"puntaje": 7}})
        r["calificacion_7"] = "aceptada (MAL)"
        bd["pedidos"].delete_one({"_id": "prueba-calificacion-7"})
    except WriteError:
        r["calificacion_7"] = "rechazada: Document failed validation"
    ejecucion = ejecucion_actual(bd)
    copia = bd["indicadores"].find_one({"ejecucion_id": ejecucion, "dimension": "estado"}, {"_id": 0})
    try:
        bd["indicadores"].insert_one(copia)
        r["indicador_repetido"] = "aceptado (MAL)"
    except DuplicateKeyError:
        r["indicador_repetido"] = f"rechazado: ya existe {copia['grupo']} en la ejecucion {ejecucion}"
    r["cumple"] = r["calificacion_7"].startswith("rechazada") and r["indicador_repetido"].startswith("rechazado")
    return r


def aislamiento(cliente, bd):
    """Lo que una transacción escribe no se ve desde afuera hasta que se confirma."""
    col = bd["prueba_acid"]
    col.delete_many({"_id": "prueba-aislamiento"})
    with cliente.start_session() as s:
        s.start_transaction(read_concern=ReadConcern("snapshot"), write_concern=SEGURA)
        col.insert_one({"_id": "prueba-aislamiento", "nota": "escrito dentro de la transaccion"}, session=s)
        dentro = col.find_one({"_id": "prueba-aislamiento"}, session=s) is not None
        afuera_antes = col.find_one({"_id": "prueba-aislamiento"}) is not None
        s.commit_transaction()
    afuera_despues = col.find_one({"_id": "prueba-aislamiento"}) is not None
    col.delete_one({"_id": "prueba-aislamiento"})
    return {"visible_dentro_de_la_transaccion": dentro, "visible_afuera_antes_de_confirmar": afuera_antes,
            "visible_afuera_despues_de_confirmar": afuera_despues,
            "cumple": dentro and not afuera_antes and afuera_despues}


def durabilidad_escribir(bd):
    col = bd.get_collection("prueba_acid", write_concern=SEGURA)
    momento = datetime.now(timezone.utc)
    col.replace_one({"_id": MARCA}, {"_id": MARCA, "escrito": momento}, upsert=True)
    return {"escrito": momento.isoformat(), "write_concern": "majority + diario (j=true)"}


def main(modo):
    cliente = MongoClient(URI, serverSelectionTimeoutMS=20000)
    bd = cliente["olist_aa4"]
    datos = json.loads(SALIDA.read_text(encoding="utf-8")) if SALIDA.exists() else {}
    if modo == "escribir":
        datos = {"fecha": datetime.now(timezone.utc).isoformat(), "atomicidad": atomicidad(cliente, bd),
                 "consistencia": consistencia(bd), "aislamiento": aislamiento(cliente, bd),
                 "durabilidad": durabilidad_escribir(bd)}
    else:
        doc = bd["prueba_acid"].find_one({"_id": MARCA})
        inicio = bd.command("serverStatus")["uptime"]
        datos["durabilidad"].update({"encontrado_tras_reinicio": doc is not None,
                                     "segundos_desde_que_arranco_mongod": inicio,
                                     "cumple": doc is not None and inicio < 600})
        bd["prueba_acid"].delete_one({"_id": MARCA})
    SALIDA.write_text(json.dumps(datos, indent=2, ensure_ascii=False, default=str), encoding="utf-8")
    print(json.dumps(datos, indent=2, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "escribir")
