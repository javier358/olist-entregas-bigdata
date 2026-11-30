"""Control de calidad: antes de guardar nada, se revisa que los datos respeten el modelo.

Si hay claves repetidas o registros sin su pedido, el proceso se detiene con ErrorCalidadDatos.
Es mejor no publicar números que publicar números equivocados.
"""
from pyspark.sql import functions as F

from .transformar import CLAVES


class ErrorCalidadDatos(Exception):
    """Los datos no cumplen las reglas del modelo; no se carga nada."""


RELACIONES = [  # (tabla hija, columna, tabla padre, columna del padre)
    ("pedidos", "id_cliente", "clientes", "id_cliente"),
    ("articulos_pedido", "id_pedido", "pedidos", "id_pedido"),
    ("articulos_pedido", "id_producto", "productos", "id_producto"),
    ("articulos_pedido", "id_vendedor", "vendedores", "id_vendedor"),
    ("pagos", "id_pedido", "pedidos", "id_pedido"),
    ("resenas", "id_pedido", "pedidos", "id_pedido"),
]


def revisar(t):
    """Devuelve un informe con filas, claves repetidas, registros huérfanos y vacíos críticos."""
    informe = {"filas": {}, "claves_repetidas": {}, "registros_sin_padre": {}, "vacios": {}}
    for nombre, df in t.items():
        total = df.count()
        distintos = df.select(*CLAVES[nombre]).distinct().count()
        informe["filas"][nombre] = total
        informe["claves_repetidas"][nombre] = total - distintos
    for hija, col, padre, col_padre in RELACIONES:
        sin_padre = (t[hija].select(col).join(t[padre].select(F.col(col_padre).alias(col)), col, "left_anti")
                     .count())
        informe["registros_sin_padre"][f"{hija} -> {padre}"] = sin_padre
    p = t["pedidos"]
    informe["vacios"] = {
        "pedidos sin fecha de compra": p.where(F.col("fecha_compra").isNull()).count(),
        "entregados sin fecha de entrega": p.where(
            (F.col("estado_pedido") == "delivered") & F.col("fecha_entrega").isNull()).count(),
        "calificaciones fuera de 1 a 5": t["resenas"].where(~F.col("puntaje").between(1, 5)).count(),
    }
    return informe


def validar(informe):
    """Lanza ErrorCalidadDatos si algo rompe el modelo. Los vacíos se informan, no detienen."""
    problemas = [f"{k}: {v} claves repetidas" for k, v in informe["claves_repetidas"].items() if v]
    problemas += [f"{k}: {v} registros sin su padre" for k, v in informe["registros_sin_padre"].items() if v]
    if informe["vacios"].get("pedidos sin fecha de compra"):
        problemas.append("hay pedidos sin fecha de compra")
    if informe["vacios"].get("calificaciones fuera de 1 a 5"):
        problemas.append("hay calificaciones fuera de 1 a 5")
    if problemas:
        raise ErrorCalidadDatos("; ".join(problemas))
    return True
