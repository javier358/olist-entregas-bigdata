#!/bin/bash
# Corre la solución, guarda el log completo y muestra solo lo importante (para pruebas y demos).
REPO="$(cd "$(dirname "$0")/.." && pwd)"
LOG=/opt/certus-bigdata/results/aa4-run.log
bash "$REPO/scripts/ejecutar.sh" > "$LOG" 2>&1
CODIGO=$?
grep -E 'INFO (Fin|Modelo|PROCESO)|ERROR [^S]|Error:|Calidad' "$LOG" | tail -15
echo "CODIGO_DE_SALIDA=$CODIGO"
exit $CODIGO
