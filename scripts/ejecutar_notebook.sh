#!/bin/bash
# Ejecuta el notebook de principio a fin y guarda los resultados dentro del mismo archivo.
#   bash scripts/ejecutar_notebook.sh
set -euo pipefail
source /opt/certus-bigdata/env.sh
REPO="$(cd "$(dirname "$0")/.." && pwd)"
hdfs dfsadmin -safemode wait >/dev/null
cd "$REPO/notebooks"
/opt/certus-bigdata/venv-aa4/bin/jupyter nbconvert --to notebook --execute --inplace \
  --ExecutePreprocessor.kernel_name=aa4 --ExecutePreprocessor.timeout=900 Grupo2_AA4_solucion.ipynb
echo NOTEBOOK_OK
