# Modelo de datos y ACID

Parte de José · diapositivas 6 y 7 de la exposición.

![Modelo entidad-relación](modelo_er.png)

## El centro es el pedido

El modelo sale de lo que necesitan Rosa y Diego, por eso todo gira alrededor del pedido.

- Un cliente tiene muchos pedidos.
- Un pedido tiene muchos artículos y muchos pagos.
- Un pedido puede tener una reseña (es opcional).

## Tipos de datos

| Tipo | Ejemplos |
|---|---|
| Texto | códigos de pedido, cliente y vendedor; estado |
| Fecha y hora | compra, entrega estimada y entrega real |
| Decimal | precio, flete y monto pagado |
| Entero | días de atraso, número de cuotas, calificación |
| Booleano | si llegó a tiempo |

## Tipo de archivo en cada etapa

| Etapa | Formato | Por qué |
|---|---|---|
| Origen | CSV | Así lo publica Olist |
| HDFS (plata y oro) | Parquet comprimido | Guarda por columnas: ocupa menos y Spark lee solo lo que necesita |
| MongoDB | Documento BSON | Un pedido es un documento con sus artículos y pagos adentro, como una boleta |

## ACID: lo probamos

MongoDB corre como réplica (`rs0`), que es lo que permite transacciones con varios documentos.

| Propiedad | Qué probamos | Resultado |
|---|---|---|
| Atomicidad | Una transacción con un dato imposible (127 % a tiempo) | No se guardó nada |
| Consistencia | Una calificación de 7 y un indicador repetido | MongoDB los rechazó (`$jsonSchema` e índice único) |
| Aislamiento | Leer desde afuera mientras la transacción está abierta | No se ve nada hasta confirmar |
| Durabilidad | Reiniciar MongoDB después de confirmar | El dato seguía ahí |

```bash
python scripts/prueba_acid.py escribir
sudo systemctl restart mongod
python scripts/prueba_acid.py verificar
```
