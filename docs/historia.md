# La historia del proyecto

Parte de James · diapositivas 1 a 3 de la exposición.

Contamos la solución como una historia porque los datos solo sirven si alguien decide algo con ellos.

## Los personajes

| Personaje | Quién es | Su problema |
|---|---|---|
| Rosa | Jefa de logística | No sabe en qué estados y en qué meses fallan las entregas. |
| Diego | Atención al cliente | Se entera del atraso cuando el cliente ya dejó una reseña de 1 estrella. |
| Equipo de datos | Nosotros | Tenemos 7 archivos sueltos con 99 441 pedidos que nadie puede usar. |

## El problema

Los datos existen, pero están separados. Mirando cada archivo por su lado no se ve que la ruta São Paulo → Río de
Janeiro se atrasa más que otras, ni que con 8 días de atraso la calificación promedio cae a 1,7 estrellas (a tiempo
es 4,3).

## Cómo llegamos hasta aquí

| Entrega | Qué hicimos |
|---|---|
| AA1 – Entender | Definimos el problema, elegimos las tecnologías y propusimos un modelo de riesgo de atraso. |
| AA2 – Instalar | Montamos Hadoop (HDFS y YARN), Spark y MongoDB. |
| AA3 – Diseñar | Diseñamos el modelo de datos, la arquitectura y probamos la viabilidad. |
| AA4 – Construir | Juntamos todo en un solo proceso, con ACID, GitHub, el modelo prometido y un panel. |

## El final

- Rosa ve el porcentaje a tiempo por estado y por mes en el panel.
- Diego recibe la lista de clientes que ya esperaron 8 días o más y los pedidos en camino con riesgo alto.
- Nosotros corremos todo con un comando, con el código versionado y probado en GitHub.
