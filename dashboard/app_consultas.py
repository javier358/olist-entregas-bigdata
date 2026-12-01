"""Puntual · consultas en vivo: una página web local que le hace preguntas a MongoDB en el momento.

    python dashboard/app_consultas.py            -> abrir http://localhost:8050

Se elige un filtro (estado, meses, días de atraso...) y la página envía la consulta a MongoDB, muestra el
resultado, un gráfico y el texto exacto de la consulta. También permite marcar a un cliente como «llamado»,
que es una escritura real en MongoDB. Solo usa la biblioteca estándar de Python, PyMongo y Plotly.
"""
import json
import os
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from plotly.offline import get_plotlyjs
from pymongo import MongoClient

import consultas as q
import marca

URI = os.getenv("OLIST_MONGO_URI", "mongodb://127.0.0.1:27017/?replicaSet=rs0")
BASE = os.getenv("OLIST_MONGO_DB", "olist_aa4")
PUERTO = int(os.getenv("PUNTUAL_PUERTO", "8050"))
CARPETA = Path(__file__).parent
bd = MongoClient(URI, serverSelectionTimeoutMS=8000)[BASE]


def ultima_ejecucion():
    e = bd["ejecuciones"].find_one({"estado": "completa"}, sort=[("fecha", -1)], projection={"_id": 1, "fecha": 1})
    if e is None:
        raise q.FiltroInvalido("No hay ejecuciones en MongoDB: corre primero scripts/ejecutar.sh")
    return e


def ejecutar(c):
    col = bd[c["coleccion"]]
    if c["operacion"] == "aggregate":
        return list(col.aggregate(c["pipeline"]))
    if c["operacion"] == "find_one":
        d = col.find_one(c["filtro"])
        return [d] if d else []
    if c["operacion"] == "update_one":
        r = col.update_one(c["filtro"], c["cambio"])
        return [{"encontrados": r.matched_count, "modificados": r.modified_count}]
    cursor = col.find(c["filtro"], c.get("proyeccion"))
    if c.get("orden"):
        cursor = cursor.sort(c["orden"])
    return list(cursor.limit(c.get("limite", 20)))


def armar(nombre, p):
    if nombre in ("llamar", "riesgo"):
        return getattr(q, nombre)(p, ultima_ejecucion()["_id"])
    if nombre in ("resumen", "por_estado", "por_mes", "categorias", "atrasados", "pedido"):
        return getattr(q, nombre)(p)
    raise q.FiltroInvalido(f"Consulta desconocida: {nombre}")


def responder_consulta(nombre, p):
    c = armar(nombre, p)
    inicio = time.perf_counter()
    filas = ejecutar(c)
    extra = {}
    if nombre == "pedido" and filas:
        eid = ultima_ejecucion()["_id"]
        extra["alertas"] = list(bd["alertas_posventa"].find({"ejecucion_id": eid, "id_pedido": filas[0]["_id"]},
                                                            {"_id": 0}))
    if nombre == "llamar":
        base = {k: v for k, v in c["filtro"].items() if k != "contactado"}
        extra["total"] = bd["alertas_posventa"].count_documents(base)
        extra["llamados"] = bd["alertas_posventa"].count_documents({**base, "contactado": True})
    ms = (time.perf_counter() - inicio) * 1000
    return {"filas": filas, "consulta": q.como_mongosh(c), "ms": round(ms, 1), "n": len(filas), **extra}


def opciones():
    meses = list(bd["pedidos"].aggregate([{"$group": {"_id": None, "min": {"$min": "$fecha_compra"},
                                                      "max": {"$max": "$fecha_compra"}}}]))[0]
    e = ultima_ejecucion()
    return {"estados": sorted(x for x in bd["pedidos"].distinct("cliente.estado") if x),
            "desde": f"{meses['min']:%Y-%m}", "hasta": f"{meses['max']:%Y-%m}",
            "ejecucion": e["_id"], "fecha": f"{e['fecha']:%d/%m/%Y %H:%M}", "base": BASE}


def a_json(o):
    if isinstance(o, datetime):
        return o.strftime("%d/%m/%Y")
    return str(o)


def pagina():
    plantilla = (CARPETA / "consultas_en_vivo.html").read_text(encoding="utf-8")
    reemplazos = {"{{CSS_BASE}}": marca.CSS_BASE, "{{BARRA}}": marca.barra("consultas", "/panel", "/"),
                  "{{NOMBRE}}": marca.NOMBRE, "{{EQUIPO}}": marca.EQUIPO, "{{FAVICON}}": marca.FAVICON,
                  "{{AZUL}}": marca.AZUL, "{{AMARILLO}}": marca.AMARILLO, "{{ROJO}}": marca.SEMAFORO["rojo"],
                  "{{VERDE}}": marca.SEMAFORO["verde"], "{{AMBAR}}": marca.SEMAFORO["ambar"],
                  "{{SUAVE}}": marca.TEXTO_SUAVE}
    for k, v in reemplazos.items():
        plantilla = plantilla.replace(k, v)
    return plantilla


class Manejador(BaseHTTPRequestHandler):
    def _enviar(self, codigo, cuerpo, tipo="application/json; charset=utf-8"):
        datos = cuerpo if isinstance(cuerpo, bytes) else cuerpo.encode("utf-8")
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(datos)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(datos)

    def _json(self, codigo, obj):
        self._enviar(codigo, json.dumps(obj, ensure_ascii=False, default=a_json))

    def _atender(self, accion):
        try:
            accion()
        except q.FiltroInvalido as e:
            self._json(400, {"error": str(e)})
        except Exception as e:  # MongoDB apagado u otro problema: la página lo muestra en vez de colgarse
            self._json(500, {"error": f"{type(e).__name__}: {e}"})

    def do_GET(self):
        url = urlparse(self.path)
        p = {k: v[0] for k, v in parse_qs(url.query).items()}
        if url.path == "/":
            return self._enviar(200, pagina(), "text/html; charset=utf-8")
        if url.path == "/plotly.js":
            return self._enviar(200, get_plotlyjs(), "application/javascript; charset=utf-8")
        if url.path == "/panel":
            panel = CARPETA / "panel_posventa.html"
            if not panel.exists():
                return self._enviar(404, "Primero genera el panel: python dashboard/construir_panel.py",
                                    "text/plain; charset=utf-8")
            html = panel.read_text(encoding="utf-8").replace('href="panel_posventa.html"', 'href="/panel"')
            return self._enviar(200, html.replace('href="http://localhost:8050/"', 'href="/"'),
                                "text/html; charset=utf-8")
        if url.path == "/api/opciones":
            return self._atender(lambda: self._json(200, opciones()))
        if url.path.startswith("/api/"):
            nombre = url.path[5:]
            return self._atender(lambda: self._json(200, responder_consulta(nombre, p)))
        self._enviar(404, "No encontrado", "text/plain; charset=utf-8")

    def do_POST(self):
        if self.path == "/api/contactar":
            def accion():
                largo = min(int(self.headers.get("Content-Length") or 0), 10_000)
                cuerpo = json.loads(self.rfile.read(largo) or b"{}")
                c = q.marcar_contactado(cuerpo.get("id_pedido"), ultima_ejecucion()["_id"],
                                        bool(cuerpo.get("contactado")))
                inicio = time.perf_counter()
                r = ejecutar(c)[0]
                self._json(200, {**r, "consulta": q.como_mongosh(c),
                                 "ms": round((time.perf_counter() - inicio) * 1000, 1)})
            return self._atender(accion)
        self._enviar(404, "No encontrado", "text/plain; charset=utf-8")

    def log_message(self, formato, *args):
        print(f"[{datetime.now():%H:%M:%S}] {self.command} {self.path.split('?')[0]}")


if __name__ == "__main__":
    bd.command("ping")
    print(f"{marca.NOMBRE} · consultas en vivo conectadas a MongoDB ({BASE})")
    print(f"Abre http://localhost:{PUERTO} en el navegador. Para cerrar: Ctrl + C")
    ThreadingHTTPServer(("127.0.0.1", PUERTO), Manejador).serve_forever()
