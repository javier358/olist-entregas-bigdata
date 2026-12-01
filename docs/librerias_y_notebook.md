# Framework, librerías y notebook

Parte de Jesus · diapositivas 4 y 5 de la exposición.

## Framework

**Apache Spark** corriendo sobre **Hadoop**: HDFS guarda los archivos y YARN reparte la memoria y los núcleos.

## Las 5 librerías y para qué usamos cada una

| # | Librería | Para qué la usamos | Dónde |
|---|---|---|---|
| 1 | PySpark (RDD) | Contar paso a paso, por ejemplo pedidos por estado | `notebooks/Grupo2_AA4_solucion.ipynb` |
| 2 | Spark SQL y DataFrame | Limpiar, unir las 7 tablas y hacer consultas en SQL | `src/olist_pipeline/transformar.py` |
| 3 | Spark MLlib | Modelo de riesgo de atraso | `src/olist_pipeline/riesgo.py` |
| 4 | PyMongo | Guardar y leer en MongoDB con transacciones | `src/olist_pipeline/cargar.py` |
| 5 | Plotly | Panel interactivo de posventa | `dashboard/construir_panel.py` |

## El notebook: tres formas de trabajar con Spark

```python
# RDD: pedidos por estado
filas.map(lambda c: (c[2], 1)).reduceByKey(lambda a, b: a + b)

# DataFrame: % a tiempo por mes
hechos.groupBy("anio_mes").agg(F.avg("a_tiempo"))

# Spark SQL: rutas con más pedidos y su atraso
spark.sql("SELECT ruta, COUNT(*), AVG(atraso) FROM hechos_pedido GROUP BY ruta")
```

Para comprobar que todo cuadra, calculamos el % a tiempo de cada mes con RDD y con DataFrame: dio lo mismo en los
**23 de 23 meses**.

## Buenas prácticas que seguimos

- El notebook importa el paquete `olist_pipeline`, así no hay código repetido.
- Cada columna tiene su tipo declarado al leer (esquema y modo `FAILFAST`).
- La configuración está en un solo archivo: `src/olist_pipeline/config.py`.
- 11 pruebas automáticas (`pytest`) y revisión de estilo (`flake8`).
- Un registro por etapa con su tiempo, y nunca traemos tablas grandes a memoria con `collect()`.

## Cómo volver a ejecutarlo

```bash
bash scripts/ejecutar_notebook.sh
```
