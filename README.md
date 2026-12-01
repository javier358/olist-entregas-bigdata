# Entregas a tiempo y posventa con Big Data

[![CI](https://github.com/javier358/olist-entregas-bigdata/actions/workflows/ci.yml/badge.svg?branch=develop)](https://github.com/javier358/olist-entregas-bigdata/actions/workflows/ci.yml)

**Grupo 2 – CERTUS** · Diseño de Soluciones de Big Data · Evidencia 4 (AA4)

Una tienda en línea promete una fecha de entrega. Cuando el pedido llega tarde, el cliente pone menos estrellas.
Esta solución usa **Apache Spark** y **MongoDB** para medir la puntualidad, encontrar dónde fallan las entregas y
avisar a atención al cliente qué pedidos tienen riesgo de atrasarse, con los datos públicos de
[Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) (99 441 pedidos de 2016 a 2018).

![Arquitectura](docs/arquitectura.png)

## Qué hace

| Etapa | Qué pasa | Dónde está |
|---|---|---|
| 1. Extraer | Lee los 7 CSV desde HDFS con un esquema declarado | `src/olist_pipeline/extraer.py` |
| 2. Calidad | Revisa claves repetidas y registros sin su pedido; si hay errores, se detiene | `calidad.py` |
| 3. Transformar | Tablas limpias (plata) y una fila por pedido (oro), en Parquet | `transformar.py` |
| 4. Riesgo | Modelo de Spark MLlib que estima el riesgo de atraso y semáforo de posventa | `riesgo.py` |
| 5. Cargar | MongoDB con transacción ACID, reglas de validación e índices | `cargar.py` |
| 6. Ver | **Puntual**: panel de resumen y consultas en vivo a MongoDB; notebook con RDD, DataFrame y SQL | `dashboard/`, `notebooks/` |

![Panel de posventa](docs/panel_posventa.png)

## Cómo ejecutarlo (laboratorio con Hadoop, Spark y MongoDB)

```bash
bash scripts/ejecutar.sh                       # proceso completo (unos 2 minutos)
python dashboard/construir_panel.py            # genera dashboard/panel_posventa.html
bash scripts/demo.sh consultas                 # consultas en vivo en http://localhost:8050
bash scripts/ejecutar_notebook.sh              # vuelve a ejecutar el notebook
python scripts/prueba_acid.py escribir         # prueba de las propiedades ACID
bash scripts/probar.sh                         # lo mismo que corre GitHub Actions
```

Códigos de salida de `ejecutar.sh`: `0` todo bien · `1` error inesperado · `2` falló la calidad de los datos
(no se cargó nada) · `3` MongoDB no respondió.

Los datos de Olist no se suben al repositorio: se descargan de Kaggle y se copian a HDFS en
`/user/certus/olist/original`.

## Modelo de datos

- **Tipos de archivo:** CSV (origen) → Parquet comprimido en HDFS (plata y oro) → documentos BSON en MongoDB.
- **Relaciones:** un cliente tiene muchos pedidos; un pedido tiene muchos artículos y pagos, y puede tener reseña.

![Modelo entidad-relación](docs/modelo_er.png)

**Propiedades ACID en MongoDB** (probadas con `scripts/prueba_acid.py`):
atomicidad (transacción: todo o nada), consistencia (reglas `$jsonSchema` e índices únicos),
aislamiento (nadie ve cambios a medias, `readConcern: snapshot`) y durabilidad (`writeConcern: majority`
con diario; los datos siguen ahí después de reiniciar MongoDB).

## Cómo trabajamos (ramas y DevOps)

- `main`: versión estable y entregada (etiquetas `v1.0.0`, ...).
- `develop`: donde se juntan las tareas terminadas.
- `feature/...`: una rama por tarea. Se une a `develop` con un pull request.
- **GitHub Actions** revisa el estilo (`flake8`) y corre las pruebas (`pytest` con Spark) en cada push y pull request.
- Al crear una etiqueta `v*`, otro flujo vuelve a probar, empaqueta el código y publica una Release.

![Ciclo de vida del dataset](docs/ciclo_vida.png)

## Documentación por tema

Cada integrante documentó su parte de la exposición en su propia rama:

| Tema | Integrante | Documento |
|---|---|---|
| Historia, personajes y recorrido AA1-AA4 | James | [docs/historia.md](docs/historia.md) |
| Framework, librerías y notebook | Jesus | [docs/librerias_y_notebook.md](docs/librerias_y_notebook.md) |
| Modelo de datos y ACID | José | [docs/modelo_de_datos.md](docs/modelo_de_datos.md) |
| Arquitectura, ETL y ciclo de vida | Josue | [docs/arquitectura_y_etl.md](docs/arquitectura_y_etl.md) |
| Innovación, panel y GitHub | Junior | [docs/innovacion_y_panel.md](docs/innovacion_y_panel.md) |
| Demostración, consultas en vivo y cierre | Javier | [docs/demo.md](docs/demo.md) |
