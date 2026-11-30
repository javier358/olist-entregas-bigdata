#!/bin/bash
# Corre en el laboratorio lo mismo que corre GitHub Actions: revisión de estilo y pruebas.
#   bash scripts/probar.sh
set -e
REPO="$(cd "$(dirname "$0")/.." && pwd)"
source /opt/certus-bigdata/env.sh
V=/opt/certus-bigdata/venv-aa4/bin
cd "$REPO"
export PYSPARK_PYTHON=$V/python PYSPARK_DRIVER_PYTHON=$V/python
echo "== flake8 (estilo) =="
$V/flake8 src tests scripts dashboard && echo "sin observaciones"
echo "== pytest (pruebas) =="
$V/pytest -q
