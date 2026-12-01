"""Consultas en vivo a MongoDB para la página de Puntual.

Cada función revisa los filtros que llegan desde la página y arma la consulta (filtro o agregación).
No se ejecuta nada aquí: así se puede probar sin MongoDB y la página muestra el texto exacto que se envió.
"""
import json
import re
from datetime import datetime

ESTADOS = ("AC", "AL", "AM", "AP", "BA", "CE", "DF", "ES", "GO", "MA", "MG", "MS", "MT", "PA", "PB", "PE", "PI",
           "PR", "RJ", "RN", "RO", "RR", "RS", "SC", "SE", "SP", "TO")
_MES = re.compile(r"^20\d\d-(0[1-9]|1[0-2])$")
_PEDIDO = re.compile(r"^[0-9a-f]{32}$")

A_TIEMPO = {"$avg": {"$cond": [{"$eq": ["$entrega.a_tiempo", True]}, 1,
                               {"$cond": [{"$eq": ["$entrega.a_tiempo", False]}, 0, None]}]}}


class FiltroInvalido(ValueError):
    """Un filtro que llegó desde la página no tiene el formato esperado."""


def estado(valor):
    valor = (valor or "").strip().upper()
    if valor and valor not in ESTADOS:
        raise FiltroInvalido(f"Estado desconocido: {valor}")
    return valor


def mes(valor):
    valor = (valor or "").strip()
    if valor and not _MES.match(valor):
        raise FiltroInvalido(f"Mes con formato incorrecto (se espera AAAA-MM): {valor}")
    return valor


def entero(valor, defecto, minimo, maximo):
    try:
        numero = int(valor) if valor not in (None, "") else defecto
    except (TypeError, ValueError):
        raise FiltroInvalido(f"Se esperaba un número entero: {valor}")
    return max(minimo, min(maximo, numero))


def codigo_pedido(valor):
    valor = (valor or "").strip().lower()
    if not _PEDIDO.match(valor):
        raise FiltroInvalido("El código de pedido tiene 32 caracteres (números y letras de la a a la f)")
    return valor


def _inicio(m):
    return datetime(int(m[:4]), int(m[5:]), 1)


def _siguiente(m):
    a, b = int(m[:4]), int(m[5:])
    return datetime(a + (b == 12), b % 12 + 1, 1)


def filtro_pedidos(p):
    """Filtro común: estado del cliente y rango de meses de compra."""
    f = {}
    e, desde, hasta = estado(p.get("estado")), mes(p.get("desde")), mes(p.get("hasta"))
    if desde and hasta and desde > hasta:
        raise FiltroInvalido("El mes «desde» es posterior al mes «hasta»")
    if e:
        f["cliente.estado"] = e
    if desde or hasta:
        f["fecha_compra"] = {}
        if desde:
            f["fecha_compra"]["$gte"] = _inicio(desde)
        if hasta:
            f["fecha_compra"]["$lt"] = _siguiente(hasta)
    return f


def _metricas():
    return {"pedidos": {"$sum": 1}, "a_tiempo": A_TIEMPO, "estrellas": {"$avg": "$resena.puntaje"},
            "atraso_promedio": {"$avg": "$entrega.dias_atraso"}}


def resumen(p):
    pipeline = [{"$match": filtro_pedidos(p)},
                {"$group": {"_id": None, **_metricas(), "importe": {"$sum": "$importe_pagado"},
                            "rojos": {"$sum": {"$cond": [{"$eq": ["$semaforo", "rojo"]}, 1, 0]}}}}]
    return {"coleccion": "pedidos", "operacion": "aggregate", "pipeline": pipeline}


ORDENES = {"pedidos": ("pedidos", -1), "peor": ("a_tiempo", 1), "mejor": ("a_tiempo", -1),
           "estrellas": ("estrellas", 1)}


def por_estado(p):
    campo, sentido = ORDENES.get(p.get("orden") or "pedidos", ORDENES["pedidos"])
    pipeline = [{"$match": filtro_pedidos(p)}, {"$group": {"_id": "$cliente.estado", **_metricas()}},
                {"$sort": {campo: sentido}}, {"$limit": 27}]
    return {"coleccion": "pedidos", "operacion": "aggregate", "pipeline": pipeline}


def por_mes(p):
    pipeline = [{"$match": filtro_pedidos(p)},
                {"$group": {"_id": {"$dateToString": {"format": "%Y-%m", "date": "$fecha_compra"}}, **_metricas()}},
                {"$match": {"pedidos": {"$gte": 30}}}, {"$sort": {"_id": 1}}]
    return {"coleccion": "pedidos", "operacion": "aggregate", "pipeline": pipeline}


def categorias(p):
    pipeline = [{"$match": filtro_pedidos(p)}, {"$unwind": "$articulos"},
                {"$group": {"_id": "$articulos.categoria", "articulos": {"$sum": 1}, "a_tiempo": A_TIEMPO,
                            "precio_promedio": {"$avg": "$articulos.precio"},
                            "flete_promedio": {"$avg": "$articulos.flete"}}},
                {"$match": {"_id": {"$ne": None}, "articulos": {"$gte": 50}}},
                {"$sort": {"a_tiempo": 1}}, {"$limit": 12}]
    return {"coleccion": "pedidos", "operacion": "aggregate", "pipeline": pipeline}


def atrasados(p):
    f = filtro_pedidos(p)
    f["entrega.dias_atraso"] = {"$gte": entero(p.get("min_dias"), 8, 1, 200)}
    return {"coleccion": "pedidos", "operacion": "find", "filtro": f,
            "proyeccion": {"cliente.estado": 1, "fecha_compra": 1, "entrega": 1, "resena.puntaje": 1,
                           "importe_pagado": 1},
            "orden": [("entrega.dias_atraso", -1)], "limite": entero(p.get("limite"), 20, 5, 100)}


def pedido(p):
    return {"coleccion": "pedidos", "operacion": "find_one", "filtro": {"_id": codigo_pedido(p.get("id"))}}


def llamar(p, ejecucion_id):
    f = {"ejecucion_id": ejecucion_id, "tipo": "entregado_con_atraso"}
    e = estado(p.get("estado"))
    if e:
        f["estado_cliente"] = e
    if p.get("pendientes") == "1":
        f["contactado"] = {"$ne": True}
    return {"coleccion": "alertas_posventa", "operacion": "find", "filtro": f, "proyeccion": {"_id": 0},
            "orden": [("dias_atraso", -1)], "limite": entero(p.get("limite"), 20, 5, 100)}


def riesgo(p, ejecucion_id):
    f = {"ejecucion_id": ejecucion_id, "tipo": "riesgo_de_atraso",
         "probabilidad": {"$gte": entero(p.get("min_prob"), 10, 0, 100) / 100}}
    e = estado(p.get("estado"))
    if e:
        f["estado_cliente"] = e
    return {"coleccion": "alertas_posventa", "operacion": "find", "filtro": f, "proyeccion": {"_id": 0},
            "orden": [("probabilidad", -1)], "limite": entero(p.get("limite"), 20, 5, 100)}


def marcar_contactado(id_pedido, ejecucion_id, contactado):
    filtro = {"ejecucion_id": ejecucion_id, "tipo": "entregado_con_atraso", "id_pedido": codigo_pedido(id_pedido)}
    cambio = ({"$set": {"contactado": True, "fecha_contacto": datetime.now()}} if contactado
              else {"$unset": {"contactado": "", "fecha_contacto": ""}})
    return {"coleccion": "alertas_posventa", "operacion": "update_one", "filtro": filtro, "cambio": cambio}


def _js(valor):
    def fechas(o):
        if isinstance(o, datetime):
            return f"@@ISODate('{o:%Y-%m-%dT%H:%M:%S}')@@"
        raise TypeError(type(o))
    texto = json.dumps(valor, ensure_ascii=False, default=fechas)
    texto = re.sub(r'"@@(.*?)@@"', r"\1", texto)
    return re.sub(r'"([A-Za-z_$][\w.$]*)":', lambda m: (m.group(1) if "." not in m.group(1) else f'"{m.group(1)}"')
                  + ":", texto)


def como_mongosh(c):
    """Texto de la consulta tal como se escribiría en mongosh, para mostrarlo en la página."""
    col = f"db.{c['coleccion']}"
    if c["operacion"] == "aggregate":
        etapas = ",\n  ".join(_js(e) for e in c["pipeline"])
        return f"{col}.aggregate([\n  {etapas}\n])"
    if c["operacion"] == "find_one":
        return f"{col}.findOne({_js(c['filtro'])})"
    if c["operacion"] == "update_one":
        return f"{col}.updateOne(\n  {_js(c['filtro'])},\n  {_js(c['cambio'])}\n)"
    orden = _js(dict(c.get("orden") or []))
    return (f"{col}.find(\n  {_js(c['filtro'])},\n  {_js(c.get('proyeccion') or {})}\n)"
            f".sort({orden}).limit({c.get('limite', 20)})")
