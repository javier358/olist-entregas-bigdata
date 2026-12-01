"""Panel de posventa (Puntual): lee los resultados desde MongoDB y arma una página web interactiva.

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

import marca
from marca import AZUL, AMARILLO, SEMAFORO, TEXTO_SUAVE

URI = os.getenv("OLIST_MONGO_URI", "mongodb://127.0.0.1:27017/?replicaSet=rs0")
BASE = os.getenv("OLIST_MONGO_DB", "olist_aa4")
SALIDA = Path(__file__).with_name("panel_posventa.html")


def n(x, d=0):
    return f"{x:,.{d}f}".replace(",", " ").replace(".", ",")


def estilo(fig, alto=340):
    fig.update_layout(height=alto, margin=dict(l=50, r=20, t=16, b=40), template="simple_white",
                      font=dict(family="Segoe UI, Arial", size=13, color=AZUL), separators=", ",
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)")
    fig.update_yaxes(showgrid=True, gridcolor="#EDF0F6")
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
    alertas = list(bd["alertas_posventa"].find(filtro, {"_id": 0}).sort("probabilidad", -1).limit(12))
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
    estilo(f1)

    meses = sorted([m for m in por["mes"] if m["pedidos"] >= 100], key=lambda m: m["grupo"])
    f2 = go.Figure(go.Scatter(x=[m["grupo"] for m in meses], y=[m["porcentaje_a_tiempo"] for m in meses],
                              mode="lines+markers", line=dict(color=AZUL, width=3), fill="tozeroy",
                              fillcolor="rgba(255,201,60,0.15)", marker=dict(color=AMARILLO, size=8),
                              hovertemplate="%{x}: %{y:.1f} %<extra></extra>"))
    f2.update_yaxes(title="% a tiempo", range=[70, 100])
    estilo(f2)

    etiquetas = {0: "A tiempo", 1: "1 a 3 días", 4: "4 a 7 días", 8: "8 o más"}
    f3 = go.Figure(go.Bar(x=[etiquetas.get(t["_id"], str(t["_id"])) for t in tramos],
                          y=[round(t["calificacion"], 2) for t in tramos],
                          marker_color=[SEMAFORO["verde"], SEMAFORO["ambar"], SEMAFORO["ambar"], SEMAFORO["rojo"]],
                          text=[n(t["calificacion"], 1) + " ★" for t in tramos], textposition="outside",
                          customdata=[t["pedidos"] for t in tramos],
                          hovertemplate="%{x}: %{y:.2f} estrellas (%{customdata} pedidos)<extra></extra>"))
    f3.update_yaxes(range=[0, 5.4], title="estrellas (1 a 5)")
    estilo(f3)

    sem = ejecucion["semaforo"]
    orden = ["verde", "ambar", "rojo", "en_camino", "sin_entrega"]
    f4 = go.Figure(go.Pie(labels=["A tiempo", "1 a 7 días tarde", "8+ días tarde", "En camino", "Sin entrega"],
                          values=[sem.get(k, 0) for k in orden], hole=0.62,
                          marker=dict(colors=[SEMAFORO[k] for k in orden], line=dict(color="#fff", width=2)),
                          sort=False))
    estilo(f4)

    rojos = rojos[::-1]
    f5 = go.Figure(go.Bar(y=[r["_id"] for r in rojos], x=[r["pedidos"] for r in rojos], orientation="h",
                          marker_color=SEMAFORO["rojo"], text=[r["pedidos"] for r in rojos], textposition="outside",
                          hovertemplate="%{y}: %{x} clientes<extra></extra>"))
    estilo(f5, 360)
    return f1, f2, f3, f4, f5


def tarjeta(valor, texto, color, detalle=""):
    return (f'<div class="tarjeta kpi" style="border-top:4px solid {color}"><div class="texto">{texto}</div>'
            f'<div class="valor">{valor}</div><div class="detalle">{detalle}</div></div>')


def caja(titulo, ayuda, contenido):
    return f'<section class="caja"><h3>{titulo}</h3><p class="ayuda">{ayuda}</p>{contenido}</section>'


def construir():
    bd = MongoClient(URI, serverSelectionTimeoutMS=10000)[BASE]
    ejecucion, ind, tramos, alertas, rojos, conteo = datos(bd)
    general = next(i for i in ind if i["dimension"] == "general")
    m = ejecucion["modelo"]
    figs = graficos(ejecucion, ind, tramos, rojos)
    g = [f.to_html(full_html=False, include_plotlyjs=(k == 0), config={"displaylogo": False, "responsive": True})
         for k, f in enumerate(figs)]
    filas = "".join(
        f"<tr><td class='codigo'>{html.escape(a['id_pedido'][:10])}…</td><td>{a['estado_cliente']}</td>"
        f"<td>{html.escape(str(a.get('categoria_principal') or '-').replace('_', ' '))}</td>"
        f"<td>{a['fecha_prometida']:%d/%m/%Y}</td>"
        f"<td><span class='chip alto'>{n(100 * a['probabilidad'])} %</span></td></tr>"
        for a in alertas)
    tarjetas = "".join([
        tarjeta(n(ejecucion["pedidos"]), "Pedidos analizados", AZUL, "7 archivos unidos en MongoDB"),
        tarjeta(f"{n(general['porcentaje_a_tiempo'], 1)} %", "Entregados a tiempo", SEMAFORO["verde"],
                "meta de la tienda: 90 %"),
        tarjeta(n(general["puntaje_promedio"], 2) + " ★", "Calificación promedio", AMARILLO, "de 1 a 5 estrellas"),
        tarjeta(n(conteo.get("entregado_con_atraso|alto", 0)), "Clientes para llamar hoy", SEMAFORO["rojo"],
                "recibieron 8 o más días tarde"),
        tarjeta(n(conteo.get("riesgo_de_atraso|alto", 0)), "Pedidos en camino en riesgo", SEMAFORO["ambar"],
                "vigilar antes de que se atrasen"),
    ])
    nota_modelo = (f"Riesgo estimado con Spark MLlib. En la prueba con pedidos de 2018, entre los que el modelo marcó "
                   f"como más riesgosos se atrasó el {n(m['precision_top10'], 1)} %, frente al "
                   f"{n(m['tasa_atraso_prueba'], 1)} % del total: sirve para priorizar, no para adivinar.")
    tabla_riesgo = ("<table><tr><th>Pedido</th><th>Estado</th><th>Categoría</th><th>Prometido</th><th>Riesgo</th></tr>"
                    + filas + "</table><p class='nota'>" + nota_modelo + "</p>")
    secciones = [
        caja("Puntualidad por estado",
             "Los 15 estados con más ventas. En amarillo, los que no llegan a la meta del 90 %.", g[0]),
        caja("Puntualidad mes a mes",
             "Se ven las caídas de noviembre de 2017 (Black Friday) y de febrero y marzo de 2018.", g[1]),
        caja("Cómo afecta el atraso a la calificación",
             "Consulta de agregación en MongoDB sobre los pedidos con reseña.", g[2]),
        caja("Semáforo de posventa", "Todos los pedidos según cuánto se atrasaron.", g[3]),
        caja("Clientes para llamar, por estado",
             "Pedidos entregados con 8 o más días de atraso (lista de Diego).", g[4]),
        caja("Pedidos en camino con más riesgo",
             "Para vigilar primero, ordenados por la probabilidad de atraso.", tabla_riesgo),
    ]
    cajas = "\n".join(f'<div class="fila">{secciones[i]}{secciones[i + 1]}</div>' for i in range(0, 6, 2))
    pagina = f"""<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{marca.NOMBRE} · Resumen de entregas y posventa</title>
<link rel="icon" href="{marca.FAVICON}">
<style>{marca.CSS_BASE}
.tarjetas{{display:grid;grid-template-columns:repeat(5,1fr);gap:16px;margin-bottom:18px}}
.kpi{{padding:16px 18px}} .kpi .texto{{font-size:13px;font-weight:600;color:{TEXTO_SUAVE}}}
.kpi .valor{{font-size:32px;font-weight:800;margin:4px 0}} .kpi .detalle{{font-size:12px;color:{TEXTO_SUAVE}}}
.fila{{display:grid;grid-template-columns:1fr 1fr;gap:16px;margin-bottom:16px}}
.caja{{padding:18px 18px 8px}} .caja h3{{margin:0;font-size:17px}}
.ayuda{{margin:4px 0 6px;font-size:13px;color:{TEXTO_SUAVE}}}
table{{border-collapse:collapse;width:100%;font-size:14px;margin-top:6px}}
th,td{{padding:8px 10px;border-bottom:1px solid #EDF0F6;text-align:left}}
th{{font-size:12px;text-transform:uppercase;letter-spacing:.4px;color:{TEXTO_SUAVE};background:#F7F8FC}}
.codigo{{font-family:Consolas,monospace;font-size:13px}}
.chip.alto{{background:#FDE8E8;color:{SEMAFORO['rojo']}}}
.nota{{font-size:12px;color:{TEXTO_SUAVE};margin:10px 0 8px}}
@media(max-width:1100px){{.tarjetas{{grid-template-columns:repeat(2,1fr)}}.fila{{grid-template-columns:1fr}}}}
</style></head><body>
{marca.barra("panel")}
<header class="portada"><h1>Resumen de entregas y posventa</h1>
<p>Para Rosa (logística) y Diego (atención al cliente) · Actualizado desde MongoDB con la ejecución
{html.escape(ejecucion['_id'])} del {ejecucion['fecha']:%d/%m/%Y %H:%M} (UTC)</p></header>
<main>
<div class="tarjetas">{tarjetas}</div>
{cajas}
</main>
<footer class="pie"><span><b>{marca.NOMBRE}</b> · {marca.EQUIPO}</span>
<span>Datos públicos de Olist (2016-2018) · Generado el {datetime.now():%d/%m/%Y %H:%M}</span></footer>
</body></html>"""
    SALIDA.write_text(pagina, encoding="utf-8")
    print(f"Panel guardado en {SALIDA} ({SALIDA.stat().st_size // 1024} KB)")


if __name__ == "__main__":
    construir()
