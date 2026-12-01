"""Marca del producto: nombre, colores, logo y estilos que comparten el panel y las consultas en vivo.

Puntual es el nombre que le pusimos a nuestra solución para la tienda: un panel de entregas y posventa.
"""

NOMBRE = "Puntual"
LEMA = "Entregas a tiempo, clientes que vuelven"
CLIENTE = "Tienda en línea · Brasil"
EQUIPO = "Hecho por el Grupo 2 – CERTUS"

AZUL = "#0B1F4B"
AZUL_MEDIO = "#16306B"
AMARILLO = "#FFC93C"
GRIS = "#B7C2D9"
FONDO = "#F3F5FA"
TEXTO_SUAVE = "#4A5A80"
SEMAFORO = {"verde": "#2E9E5B", "ambar": "#F2A93B", "rojo": "#D64545", "en_camino": "#4A5A80", "sin_entrega": GRIS}

FUENTE = "'Segoe UI', 'Helvetica Neue', Arial, sans-serif"

# Logo: un reloj con un visto, porque el producto mide si el pedido llega a tiempo.
LOGO_SVG = f"""<svg class="logo" viewBox="0 0 48 48" width="40" height="40" aria-hidden="true">
<rect width="48" height="48" rx="12" fill="{AMARILLO}"/>
<circle cx="24" cy="24" r="13" fill="none" stroke="{AZUL}" stroke-width="4"/>
<path d="M24 15v9l6 4" fill="none" stroke="{AZUL}" stroke-width="4" stroke-linecap="round"/>
<circle cx="36" cy="36" r="8" fill="{AZUL}"/>
<path d="M32.5 36l2.5 2.5 4.5-5" fill="none" stroke="{AMARILLO}" stroke-width="2.4" stroke-linecap="round"
 stroke-linejoin="round"/></svg>"""

FAVICON = ("data:image/svg+xml," + LOGO_SVG.replace('class="logo" ', "").replace("#", "%23")
           .replace("\n", "").replace('"', "'"))

CSS_BASE = f"""
*{{box-sizing:border-box}}
body{{font-family:{FUENTE};margin:0;background:{FONDO};color:{AZUL};-webkit-font-smoothing:antialiased}}
.barra{{background:{AZUL};color:#fff;display:flex;align-items:center;gap:14px;padding:14px 32px;
 position:sticky;top:0;z-index:10;box-shadow:0 2px 10px #0003}}
.marca{{display:flex;align-items:center;gap:12px;text-decoration:none;color:#fff}}
.marca b{{font-size:22px;letter-spacing:.3px}} .marca small{{display:block;color:{GRIS};font-size:12px}}
.menu{{margin-left:auto;display:flex;gap:6px}}
.menu a{{color:{GRIS};text-decoration:none;padding:8px 14px;border-radius:8px;font-size:14px;font-weight:600}}
.menu a:hover{{background:{AZUL_MEDIO};color:#fff}} .menu a.activo{{background:{AMARILLO};color:{AZUL}}}
.cliente{{font-size:12px;color:{GRIS};border:1px solid {AZUL_MEDIO};padding:5px 10px;border-radius:20px}}
.portada{{background:linear-gradient(120deg,{AZUL} 0%,{AZUL_MEDIO} 100%);color:#fff;padding:26px 32px 64px}}
.portada h1{{margin:0;font-size:28px}} .portada p{{margin:6px 0 0;color:{GRIS};font-size:14px}}
main{{padding:0 32px 24px;margin-top:-44px}}
.tarjeta,.caja{{background:#fff;border-radius:14px;box-shadow:0 4px 18px #0b1f4b14;border:1px solid #e6e9f2}}
.pie{{display:flex;justify-content:space-between;color:{TEXTO_SUAVE};font-size:12px;padding:18px 32px 28px}}
.chip{{display:inline-block;padding:2px 9px;border-radius:12px;font-size:12px;font-weight:700}}
"""


def barra(activo="panel", enlace_panel="panel_posventa.html", enlace_consultas="http://localhost:8050/"):
    """Barra superior con el logo y el menú. `activo` marca la sección actual."""
    def item(clave, texto, url):
        return f'<a href="{url}" class="{"activo" if clave == activo else ""}">{texto}</a>'
    return (f'<nav class="barra"><a class="marca" href="{enlace_panel}">{LOGO_SVG}'
            f'<span><b>{NOMBRE}</b><small>{LEMA}</small></span></a>'
            f'<div class="menu">{item("panel", "Resumen", enlace_panel)}'
            f'{item("consultas", "Consultas en vivo", enlace_consultas)}</div>'
            f'<span class="cliente">{CLIENTE}</span></nav>')
