#!/bin/bash
# Ejecuta la solución completa en el laboratorio (Spark sobre YARN + MongoDB).
#   bash scripts/ejecutar.sh
set -euo pipefail
source /opt/certus-bigdata/env.sh
REPO="$(cd "$(dirname "$0")/.." && pwd)"
VENV=/opt/certus-bigdata/venv-aa4
export PYSPARK_PYTHON="$VENV/bin/python"          # ejecutores con las mismas librerías
export PYSPARK_DRIVER_PYTHON="$VENV/bin/python"
export PYTHONPATH="$REPO/src:${PYTHONPATH:-}"
# Al encender el equipo HDFS empieza en "modo seguro" (solo lectura): se espera a que termine.
hdfs dfsadmin -safemode wait
spark-submit \
  --conf spark.pyspark.python="$VENV/bin/python" \
  --conf spark.executorEnv.PYTHONPATH="$REPO/src" \
  "$REPO/src/olist_pipeline/main.py"
