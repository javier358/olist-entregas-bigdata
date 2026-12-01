#!/bin/bash
# Demostración en clase: muestra conexiones y corre las pruebas, paso a paso.
#   bash scripts/demo.sh conexiones | proceso | mongo | pruebas | panel | consultas | acid-escribir | acid-verificar
REPO="$(cd "$(dirname "$0")/.." && pwd)"
source /opt/certus-bigdata/env.sh
V=/opt/certus-bigdata/venv-aa4/bin
titulo() { echo; echo "=================== $1 ==================="; }

case "${1:-conexiones}" in
  conexiones)
    titulo "1. Versiones instaladas"
    java -version 2>&1 | head -1; hadoop version | head -1; spark-submit --version 2>&1 | grep -m1 -o 'version [0-9.]*'
    echo "MongoDB $(mongod --version | head -1 | grep -o 'v[0-9][0-9.]*')"
    titulo "2. Procesos de Hadoop encendidos (jps)"
    jps | grep -E 'NameNode|DataNode|ResourceManager|NodeManager' | sort -k2
    titulo "3. HDFS: modo seguro y archivos de Olist"
    hdfs dfsadmin -safemode get
    hdfs dfs -ls -C /user/certus/olist/original
    titulo "4. YARN: nodos y recursos"
    yarn node -list 2>/dev/null | tail -2
    titulo "5. MongoDB: réplica y colecciones de olist_aa4"
    mongosh olist_aa4 --quiet --eval 'var MODO="estado"' --file "$REPO/scripts/consultas_demo.js"
    titulo "6. Python del proyecto"
    $V/python -c "import pyspark, pymongo, plotly; print('PySpark', pyspark.__version__, '| PyMongo', pymongo.version, '| Plotly', plotly.__version__)"
    ;;
  proceso)
    titulo "Proceso completo: extraer -> calidad -> transformar -> riesgo -> cargar"
    bash "$REPO/scripts/correr_y_resumir.sh"
    ;;
  mongo)
    titulo "Consultas en MongoDB"
    mongosh olist_aa4 --quiet --eval 'var MODO="consultas"' --file "$REPO/scripts/consultas_demo.js"
    ;;
  pruebas)
    titulo "Pruebas automáticas (lo mismo que GitHub Actions)"
    bash "$REPO/scripts/probar.sh"
    ;;
  panel)
    titulo "Panel de posventa desde MongoDB"
    $V/python "$REPO/dashboard/construir_panel.py"
    ;;
  consultas)
    titulo "Puntual: consultas en vivo a MongoDB (http://localhost:8050)"
    $V/python "$REPO/dashboard/construir_panel.py"
    $V/python "$REPO/dashboard/app_consultas.py"
    ;;
  acid-escribir)
    titulo "ACID: atomicidad, consistencia, aislamiento y escritura para durabilidad"
    $V/python "$REPO/scripts/prueba_acid.py" escribir
    ;;
  acid-verificar)
    titulo "ACID: durabilidad (después de reiniciar MongoDB)"
    $V/python "$REPO/scripts/prueba_acid.py" verificar
    ;;
  *) echo "Uso: bash scripts/demo.sh conexiones|proceso|mongo|pruebas|panel|consultas|acid-escribir|acid-verificar"; exit 2 ;;
esac
