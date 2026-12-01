# Arquitectura, proceso ETL y ciclo de vida

Parte de Josue · diapositivas 8 a 10 de la exposición.

![Arquitectura](arquitectura.png)

## Arquitectura (idea Lambda)

- **Capa batch:** HDFS guarda los datos en tres zonas (bronce, plata y oro) y Spark hace los cálculos.
- **Capa de servicio:** MongoDB guarda los resultados listos y el panel los muestra.
- **Capa de velocidad:** queda como mejora futura (Kafka + Spark Streaming), porque los datos de Olist son
  históricos y no llegan pedidos nuevos.
- Debajo de todo: YARN reparte los recursos y GitHub guarda el código.

## Un comando, cinco etapas

```bash
bash scripts/ejecutar.sh
```

| # | Etapa | Archivo |
|---|---|---|
| 1 | Extraer los 7 CSV desde HDFS | `src/olist_pipeline/extraer.py` |
| 2 | Revisar la calidad | `calidad.py` |
| 3 | Armar la tabla de hechos (una fila por pedido) | `transformar.py` |
| 4 | Modelo de riesgo y alertas | `riesgo.py` |
| 5 | Cargar en MongoDB | `cargar.py` |

En total tarda unos 92 segundos con los 99 441 pedidos.

## Qué pasa cuando algo falla

| Código | Significado |
|---|---|
| 0 | Todo bien |
| 2 | Falló la calidad (por ejemplo, claves repetidas): se detiene y no carga nada |
| 3 | MongoDB no responde |
| 1 | Otro error inesperado |

Lo probamos apagando MongoDB a propósito: el proceso terminó con código 3 y la última ejecución buena quedó intacta.

## Ciclo de vida del dataset

![Ciclo de vida](ciclo_vida.png)

1. **Generación:** cada compra en la tienda crea los registros.
2. **Captura:** se copian a HDFS sin cambiarlos.
3. **Almacenamiento:** zonas bronce, plata y oro.
4. **Limpieza y calidad:** se revisan antes de seguir.
5. **Análisis:** indicadores, consultas y el modelo.
6. **Publicación:** MongoDB y el panel.
7. **Uso y archivo:** Rosa y Diego deciden; los originales quedan guardados para volver a procesar.

Cada paso depende del anterior: si la limpieza falla, nada de lo siguiente se publica. Coincide con CRISP-DM:
negocio (AA1), datos (pasos 2 a 4), modelado y evaluación (5) y despliegue (6 y 7).
