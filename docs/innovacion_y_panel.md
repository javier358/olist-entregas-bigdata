# Innovación, panel y GitHub

Parte de Junior · diapositivas 11 a 13 de la exposición.

## La alerta de posventa

En la AA1 prometimos un modelo que avise qué pedidos se pueden atrasar. Lo hicimos con Spark MLlib
(`src/olist_pipeline/riesgo.py`).

- Aprende solo con datos que se conocen al momento de comprar: plazo prometido, flete, peso y el historial del
  vendedor y de la ruta.
- Aprendió con pedidos de 2016 y 2017 y lo probamos con 2018, que no vio antes.

| | Pedidos que se atrasan |
|---|---|
| Elegidos al azar (2018) | 9,4 % |
| El 10 % que el modelo marca como más riesgoso | 18,3 % |

Encuentra el doble de atrasos que el azar. No adivina todo (AUC 0,618), pero sirve para decidir a quién mirar primero.

Con eso Diego recibe dos listas:

- **2 862 clientes** que ya esperaron 8 días o más: llamarlos hoy.
- **Pedidos en camino con riesgo alto:** vigilarlos antes de que se atrasen.

## El panel

![Panel de posventa](panel_posventa.png)

Se genera desde MongoDB y se abre sin internet:

```bash
python dashboard/construir_panel.py
```

- **Rosa:** % a tiempo por estado (los que bajan del 90 % salen en amarillo, como Río de Janeiro con 86,5 %) y por
  mes, con las caídas de noviembre de 2017 y de febrero y marzo de 2018.
- **Diego:** cuántos clientes llamar en cada estado y la lista de pedidos con más riesgo.

## GitHub y DevOps

- Ramas: `main` (versión entregada), `develop` (lo terminado) y una rama por tarea o por integrante.
- Nada entra a `develop` sin un pull request.
- GitHub Actions revisa el estilo (`flake8`) y corre las 11 pruebas (`pytest` con Spark) en cada cambio.
- El primer pull request falló en rojo y se corrigió antes de unirlo.
- Al crear la etiqueta `v1.0.0`, GitHub probó, empaquetó y publicó la versión solo.
