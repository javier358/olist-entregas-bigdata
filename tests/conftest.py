import sys
from pathlib import Path

import pytest
from pyspark.sql import SparkSession

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))


@pytest.fixture(scope="session")
def spark():
    """Spark local y pequeño: las pruebas no necesitan el clúster ni MongoDB."""
    sesion = (SparkSession.builder.master("local[1]").appName("pruebas-olist")
              .config("spark.sql.shuffle.partitions", "1").config("spark.ui.enabled", "false").getOrCreate())
    sesion.sparkContext.setLogLevel("ERROR")
    yield sesion
    sesion.stop()
