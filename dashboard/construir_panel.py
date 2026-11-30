"""Panel de posventa: lee los resultados desde MongoDB y arma una página web interactiva.

    python dashboard/construir_panel.py            -> dashboard/panel_posventa.html

La página funciona sin internet (lleva Plotly dentro) y se abre con doble clic en cualquier navegador.
Todo lo que muestra viene de MongoDB: indicadores ya calculados, alertas y una consulta de agregación.
"""
import html
import os
import sys
from datetime import datetime
from pathlib import Path

import plotly.graph_objects as go
from pymongo import MongoClient

URI = os.getenv("OLIST_MONGO_URI", "mongodb://127.0.0.1:27017/?replicaSet=rs0")
BASE = os.getenv("OLIST_MONGO_DB", "olist_aa4")
SALIDA = Path(__file__).with_name("panel_posventa.html")
AZUL, AMARILLO, GRIS = "#0B1F4B", "#FFC93C", "#B7C2D9"
SEMAFORO = {"verde": "#2E9E5B", "ambar": "#F2A93B", "rojo": "#D64545", "en_camino": "#4A5A80", "sin_entrega": GRIS}


def n(x, d=0):
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",")


def estilo(fig, titulo, alto=380):
    fig.update_layout(title=titulo, height=alto, margin=dict(l=50, r=20, t=60, b=40), template="simple_white",
                      font=dict(family="Arial", size=13, color=AZUL), title_font=dict(size=16), separators=", ")
    return fig


def datos(bd):
    ejecucion = bd["ejecuciones"].find_one(sort=[("fecha", -1)])
    if ejecucion is None:
        sys.exit("No hay ejecuciones en MongoDB: corre primero scripts/ejecutar.sh")
    eid = ejecucion["_id"]
    ind = list(bd["indicadores"].find({"ejecucion_id": eid}, {"_id": 0}))
    # Consulta de agregación en MongoDB: calificación promedio según días de atraso.
    tramos = list(bd["pedidos"].aggregate([
        {"$match": {"entrega.a_tiempo": {"$ne": None}, "resena.puntaje": {"$ne": None}}},
        {"$bucket": {"groupBy": "$entrega.dias_atraso", "boundaries": [0, 1, 4, 8, 10000],
                     "output": {"pedidos": {"$sum": 1}, "calificacion": {"$avg": "$resena.puntaje"}}}}]))
    filtro = {"ejecucion_id": eid, "tipo": "riesgo_de_atraso", "nivel": "alto"}
    alertas = list(bd["alertas_posventa"].find(filtro, {"_id": 0}).sort("probabilidad", -1).limit(15))
    rojos = list(bd["alertas_posventa"].aggregate([
        {"$match": {"ejecucion_id": eid, "tipo": "entregado_con_atraso"}},
        {"$group": {"_id": "$estado_cliente", "pedidos": {"$sum": 1}}}, {"$sort": {"pedidos": -1}}, {"$limit": 10}]))
    conteo_alertas = {f"{d['_id']['tipo']}|{d['_id']['nivel']}": d["n"] for d in bd["alertas_posventa"].aggregate([
        {"$match": {"ejecucion_id": eid}},
        {"$group": {"_id": {"tipo": "$tipo", "nivel": "$nivel"}, "n": {"$sum": 1}}}])}
    return ejecucion, ind, tramos, alertas, rojos, conteo_alertas


def graficos(ejecucion, ind, tramos, rojos):
    por = {d: [i for i in ind if i["dimension"] == d] for d in ("estado", "mes", "general")}
    estados = sorted(por["estado"], key=lambda i: -i["pedidos"])[:15]
    f1 = go.Figure(go.Bar(x=[e["grupo"] for e in estados], y=[e["porcentaje_a_tiempo"] for e in estados],
                          marker_color=[AMARILLO if e["porcentaje_a_tiempo"] < 90 else AZUL for e in estados],
                          text=[n(e["porcentaje_a_tiempo"], 1) for e in estados], textposition="outside",
                          hovertemplate="%{x}: %{y:.1f} % a tiempo<extra></extra>"))
    f1.update_yaxes(range=[70, 100], title="% a tiempo")
    estilo(f1, "% de pedidos a tiempo en los 15 estados con más ventas (amarillo: menos de 90 %)")

    meses = sorted([m for m in por["mes"] if m["pedidos"] >= 100], key=lambda m: m["grupo"])
    f2 = go.Figure(go.Scatter(x=[m["grupo"] for m in meses], y=[m["porcentaje_a_tiempo"] for m in meses],
                              mode="lines+markers", line=dict(color=AZUL, width=3),
                              marker=dict(color=AMARILLO, size=8),
                              hovertemplate="%{x}: %{y:.1f} %<extra></extra>"))
    f2.update_yaxes(title="% a tiempo")
    estilo(f2, "Puntualidad mes a mes (se ven las caídas de noviembre 2017 y febrero-marzo 2018)")

    etiquetas = {0: "0 días", 1: "1 a 3", 4: "4 a 7", 8: "8 o más"}
    f3 = go.Figure(go.Bar(x=[etiquetas.get(t["_id"], str(t["_id"])) for t in tramos],
                          y=[round(t["calificacion"], 2) for t in tramos], marker_color=AZUL,
                          text=[n(t["calificacion"], 1) for t in tramos], textposition="outside",
                          customdata=[t["pedidos"] for t in tramos],
                          hovertemplate="%{x} días de atraso: %{y:.2f} estrellas "
                                        "(%{customdata} pedidos)<extra></extra>"))
    f3.update_yaxes(range=[0, 5], title="estrellas (1 a 5)")
    f3.update_xaxes(title="días de atraso")
    estilo(f3, "Calificación promedio según días de atraso (consulta de agregación en MongoDB)")

    sem = ejecucion["semaforo"]
    orden = ["verde", "ambar", "rojo", "en_camino", "sin_entrega"]
    f4 = go.Figure(go.Pie(labels=["A tiempo", "1 a 7 días tarde", "8+ días tarde", "En camino", "Sin entrega"],
                          values=[sem.get(k, 0) for k in orden], hole=0.55,
                          marker=dict(colors=[SEMAFORO[k] for k in orden]), sort=False))
    estilo(f4, "Semáforo de posventa (todos los pedidos)")

    rojos = rojos[::-1]
    f5 = go.Figure(go.Bar(y=[r["_id"] for r in rojos], x=[r["pedidos"] for r in rojos], orientation="h",
                          marker_color=SEMAFORO["rojo"], text=[r["pedidos"] for r in rojos], textposition="outside"))
    estilo(f5, "Clientes a contactar: pedidos con 8+ días de atraso, por estado")
    return f1, f2, f3, f4, f5


def tarjeta(valor, texto):
    return f'<div class="tarjeta"><div class="valor">{valor}</div><div class="texto">{texto}</div></div>'


def construir():
    bd = MongoClient(URI, serverSelectionTimeoutMS=10000)[BASE]
    ejecucion, ind, tramos, alertas, rojos, conteo = datos(bd)
    general = next(i for i in ind if i["dimension"] == "general")
    m = ejecucion["modelo"]
    figs = graficos(ejecucion, ind, tramos, rojos)
    piezas = [f.to_html(full_html=False, include_plotlyjs=(k == 0), config={"displaylogo": False})
              for k, f in enumerate(figs)]
    filas = "".join(
        f"<tr><td>{html.escape(a['id_pedido'][:12])}…</td><td>{a['estado_cliente']}</td>"
        f"<td>{html.escape(str(a.get('categoria_principal') or '-'))}</td>"
        f"<td>{a['fecha_prometida']:%d/%m/%Y}</td><td><b>{n(100 * a['probabilidad'])} %</b></td></tr>"
        for a in alertas)
    tarjetas = "".join([
        tarjeta(n(ejecucion["pedidos"]), "pedidos procesados"),
        tarjeta(f"{n(general['porcentaje_a_tiempo'], 1)} %", "entregados a tiempo"),
        tarjeta(n(general["puntaje_promedio"], 2), "estrellas en promedio"),
        tarjeta(n(conteo.get("entregado_con_atraso|alto", 0)), "clientes a contactar (8+ días tarde)"),
        tarjeta(n(conteo.get("riesgo_de_atraso|alto", 0)), "pedidos en camino con riesgo alto"),
    ])
    pagina = f"""<!doctype html><html lang="es"><head><meta charset="utf-8">
<title>Panel de posventa - Grupo 2</title>
<style>
body{{font-family:Arial,sans-serif;margin:0;background:#F4F6FA;color:{AZUL}}}
header{{background:{AZUL};color:white;padding:22px 32px}} header h1{{margin:0;font-size:26px}}
header p{{margin:6px 0 0;color:{GRIS}}} main{{padding:20px 32px}}
.tarjetas{{display:grid;grid-template-columns:repeat(5,1fr);gap:14px;margin-bottom:18px}}
.tarjeta{{background:white;border-radius:10px;padding:16px;box-shadow:0 1px 3px #0002}}
.valor{{font-size:30px;font-weight:bold}} .texto{{font-size:13px;color:#4A5A80}}
.fila{{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-bottom:14px}}
.caja{{background:white;border-radius:10px;padding:8px;box-shadow:0 1px 3px #0002}}
table{{border-collapse:collapse;width:100%;font-size:14px}}
th,td{{padding:7px 10px;border-bottom:1px solid #E5E7EB;text-align:left}}
th{{background:{AZUL};color:white}} .nota{{font-size:12px;color:#4A5A80;margin-top:6px}}
</style></head><body>
<header><h1>Panel de posventa · entregas a tiempo y clientes en riesgo</h1>
<p>Grupo 2 – CERTUS · Datos públicos de Olist · Ejecución {html.escape(ejecucion['_id'])} ·
{ejecucion['fecha']:%d/%m/%Y %H:%M} (UTC) · Fuente: MongoDB, base {BASE}</p></header>
<main>
<div class="tarjetas">{tarjetas}</div>
<div class="fila"><div class="caja">{piezas[0]}</div><div class="caja">{piezas[1]}</div></div>
<div class="fila"><div class="caja">{piezas[2]}</div><div class="caja">{piezas[3]}</div></div>
<div class="fila"><div class="caja">{piezas[4]}</div>
<div class="caja"><h3>Pedidos en camino con mayor riesgo de atraso (para vigilar primero)</h3>
<table><tr><th>Pedido</th><th>Estado</th><th>Categoría</th><th>Fecha prometida</th><th>Riesgo</th></tr>{filas}</table>
<p class="nota">Riesgo calculado con Spark MLlib. En la prueba con pedidos de 2018, de los pedidos que el modelo
marcó como más riesgosos se atrasó el {n(m['precision_top10'], 1)} %, frente al {n(m['tasa_atraso_prueba'], 1)} %
del total: sirve para priorizar, no para adivinar. Las fechas son de 2016 a 2018 porque Olist publicó datos
históricos; en una tienda real esta lista se actualizaría cada día.</p></div></div>
<p class="nota">Generado el {datetime.now():%d/%m/%Y %H:%M} con dashboard/construir_panel.py</p>
</main></body></html>"""
    SALIDA.write_text(pagina, encoding="utf-8")
    print(f"Panel guardado en {SALIDA} ({SALIDA.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    construir()
