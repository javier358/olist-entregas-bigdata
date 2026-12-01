# Demostración en vivo, consultas y cierre

Parte de Javier · diapositivas 14 y 15 de la exposición.

## Puntual: el producto que recibe la tienda

Le pusimos nombre a la solución: **Puntual** («Entregas a tiempo, clientes que vuelven»). Tiene dos partes:

| Parte | Qué es | Cómo se abre |
|---|---|---|
| Resumen | Panel con los indicadores, gráficos y alertas | `python dashboard/construir_panel.py` y doble clic en `dashboard/panel_posventa.html` |
| Consultas en vivo | Página que le pregunta a MongoDB en el momento | `bash scripts/demo.sh consultas` y abrir http://localhost:8050 |

![Consultas en vivo](consultas_en_vivo.png)

## Consultas en vivo

Se eligen filtros (estado, meses, días de atraso, riesgo mínimo) y se pulsa **Consultar en MongoDB**. La página
muestra el resultado, un gráfico y **el texto exacto de la consulta** que se envió, con su tiempo en milisegundos.

| # | Consulta | Qué hace en MongoDB |
|---|---|---|
| 1 | Resumen con filtros | `aggregate` con `$match` y `$group`: pedidos, % a tiempo, estrellas y ventas |
| 2 | Puntualidad por estado | `aggregate` agrupando por `cliente.estado`, con orden a elegir |
| 3 | Puntualidad mes a mes | `aggregate` con `$dateToString` sobre la fecha de compra |
| 4 | Categorías que más se atrasan | `aggregate` con `$unwind` de los artículos |
| 5 | Pedidos más atrasados | `find` con `entrega.dias_atraso >= N`, ordenado de mayor a menor |
| 6 | Clientes para llamar | `find` en `alertas_posventa`; el botón «Marcar llamado» hace un `updateOne` real |
| 7 | Pedidos en camino en riesgo | `find` por probabilidad mínima del modelo de Spark MLlib |
| 8 | Buscar un pedido | `findOne` por código: el pedido completo con artículos y pagos |

Los filtros se revisan antes de consultar (estado válido, meses en formato AAAA-MM, números con límite), así que
desde la página no se puede enviar cualquier cosa a la base. Se puede abrir una consulta directa, por ejemplo
`http://localhost:8050/?c=por_estado&orden=peor`.

## Orden de la demostración

1. Lanzar el proceso completo (`3-Proceso-completo.cmd`), que tarda unos 2 minutos.
2. Mientras corre: conexiones (HDFS, YARN y MongoDB) y consultas en MongoDB.
3. Volver al proceso: cinco etapas y código de salida 0.
4. Prueba ACID (solo después del proceso, porque reinicia MongoDB).
5. Puntual: el resumen y las consultas en vivo, con los filtros que pida el profesor.
6. Notebook y GitHub.

## Cierre

- Rosa sabe dónde y cuándo fallan las entregas.
- Diego llama antes: 2 862 clientes con 8 o más días de atraso y una lista de pedidos en riesgo.
- El equipo corre todo con un comando, con GitHub, pruebas automáticas y ACID.
- Mejora futura: capa de tiempo real (Kafka + Spark Streaming) y un clúster de varias máquinas.
