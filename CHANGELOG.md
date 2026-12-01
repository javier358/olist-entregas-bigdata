# Sin publicar (rama develop)

- Puntual: marca propia del producto (logo, colores y menú) en el panel de resumen.
- Consultas en vivo a MongoDB: página local con 8 consultas con filtros, gráfico y el texto de cada consulta;
  permite marcar clientes como llamados (escritura real en MongoDB).
- Documentación por tema de cada integrante en `docs/`.

# Versión 1.0.0 – Solución integral (AA4)

- Extracción de los 7 archivos de Olist desde HDFS con esquema declarado y modo FAILFAST.
- Control de calidad que detiene el proceso si hay claves repetidas o registros sin su pedido.
- Zonas plata y oro en Parquet; tabla de hechos con una fila por pedido y una carpeta por mes.
- Semáforo de posventa y modelo de riesgo de atraso con Spark MLlib (entrenado con 2016-2017, probado con 2018).
- Carga en MongoDB con transacción ACID, reglas de validación e índices; carga de pedidos repetible sin duplicar.
- Panel web interactivo (Plotly) generado desde MongoDB.
- Notebook con RDD, DataFrame, Spark SQL, MLlib, ACID y control de errores.
- Integración continua con GitHub Actions (flake8 + pytest) y publicación automática de versiones.
