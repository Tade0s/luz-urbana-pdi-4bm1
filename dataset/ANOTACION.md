# Protocolo de anotación de referencia

La referencia se anotó **antes** de ejecutar el algoritmo sobre cada imagen y no se corrigió después de ver sus resultados. No se derivó de ninguna máscara producida por el programa.

## Unidad de anotación

Cada fotografía se divide en una rejilla regular de **8 columnas × 6 filas** (filas A–F de arriba hacia abajo). Las hojas de rejilla se generan con `herramientas/rejilla_anotacion.py`. A cada celda se le asigna una de tres etiquetas:

| Etiqueta | Significado |
|---|---|
| `D` | La celda contiene principalmente **suelo de uso público** (calle, banqueta, sendero, plaza, estacionamiento) que **se ve oscuro**: no se distinguen bien la textura, los bordes o los obstáculos del pavimento. |
| `I` | La celda contiene principalmente suelo de uso público que **se ve iluminado**: la superficie y sus detalles se distinguen. |
| `X` | No evaluable: cielo, fachadas, vehículos, vegetación, pasto, agua, personas, o suelo visible en menos del 50 % de la celda. |

Reglas:

1. Solo se evalúa suelo transitable. Pasto, jardineras y muros no son suelo de referencia aunque estén oscuros.
2. Una celda se anota `D` o `I` solo si al menos la mitad de su área es suelo transitable.
3. Un reflejo brillante sobre suelo mojado no convierte una celda en `I`: se juzga el aspecto del suelo alrededor del reflejo.
4. Los faros de vehículos cuentan como luz presente en la foto (la referencia describe lo que **se ve**, no la causa).
5. La categoría de la escena (1 adecuada, 2 parcial, 3 deficiente, 4 muy oscura) se asigna mirando el conjunto del suelo evaluable.

## Qué representa y qué no

La referencia describe la **apariencia** del suelo en la fotografía tal como fue tomada (exposición, procesamiento y compresión incluidos). No es una medición de iluminancia ni una verificación de normas de alumbrado.

## Limitaciones declaradas

* Las 79 imágenes fueron anotadas por un solo anotador: el asistente de IA que preparó esta versión del proyecto, mediante inspección visual de cada hoja de rejilla. **No hay acuerdo entre anotadores.**
* Antes de usar las cifras como definitivas, el equipo debe revisar `anotaciones/celdas.txt` (al menos una muestra de imágenes de prueba), registrar los cambios y volver a ejecutar `experimentos/e3_evaluacion_prueba.py`. Si dos integrantes anotan la misma muestra de forma independiente, se puede calcular el kappa entre ellos con `experimentos/comun.py::metricas`.

## Formato del archivo

`anotaciones/celdas.txt`, una línea por imagen:

```
id categoria filaA filaB filaC filaD filaE filaF | etiquetas de condición
n002 3 XXXXXXXX XXXXXXXX XXXXXXXX XXXXXXXX XXDDIIDX XXDDDDDD | calle luminaria_unica
```

Totales: 359 celdas `D`, 809 celdas `I`; el resto `X`.
