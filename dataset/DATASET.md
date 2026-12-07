# Conjunto de datos: fotografías nocturnas de espacios públicos

79 fotografías reales de calles, banquetas, callejones, senderos, plazas, pasos inferiores y estacionamientos de noche, en ciudades de al menos 20 países (Turquía, Reino Unido, Ucrania, Canadá, Rumania, China, Rusia, Italia, Portugal, Alemania, Estados Unidos, Corea del Sur, Suecia, México, Venezuela, Colombia, Brasil, República Checa, India, Hungría, Finlandia, Polonia, Francia, entre otros, según el título y la descripción de cada archivo en Commons).

## Procedencia y licencias

* **Fuente única:** Wikimedia Commons, consultada mediante su API pública (`herramientas/buscar_candidatos.py`) con 27 búsquedas temáticas (por ejemplo, *street at night*, *alley at night*, *parking lot night*, *underpass night*, *calle de noche*).
* **Filtro de licencia automático:** solo se aceptaron CC0, dominio público, CC BY y CC BY-SA. Se descargaron miniaturas de hasta 1280 px.
* **No se usaron** boletines gubernamentales, imágenes generadas por IA, conjuntos con licencias restrictivas (Dark Zurich, BDD100K) ni fotografías tomadas por el equipo.
* Cada imagen conserva en `catalogo.csv`: título en Commons, autor, licencia, URL de la licencia, página de la obra, URL de descarga, tamaño y huella SHA-256.

| Licencia | Imágenes |
|---|---|
| CC BY-SA 4.0 | 32 |
| CC BY-SA 2.0 | 15 |
| CC BY 2.0 | 11 |
| CC BY-SA 3.0 (incluye 1 «3.0 AT») | 8 |
| CC0 | 7 |
| CC BY 3.0 | 4 |
| CC BY 4.0 | 1 |
| Dominio público | 1 |

Las licencias CC BY y CC BY-SA exigen atribución: al reutilizar una imagen, cite autor, título, licencia y enlace tal como aparecen en `catalogo.csv`.

## Selección

1. Se descargaron 487 candidatas (algunas búsquedas devolvieron error HTTP 429 y se omitieron).
2. Se revisaron visualmente en hojas de contactos (`herramientas/hoja_contactos.py`). Se descartaron fotos diurnas, interiores, duplicadas, con marcas de agua dominantes, sin suelo público visible o artísticas (luces de colores, larga exposición extrema).
3. Se eligieron 80 buscando variedad de condiciones: luz de sodio y LED, faros, suelo mojado, niebla, nieve, crepúsculo, ruido de sensor, vista elevada, vegetación, una sola luminaria y escenas muy oscuras.
4. Se eliminó `n041` porque era una copia en escala de grises de `n040`. Quedan 79.
5. `n035` y `n036` son la misma acera con distinta exposición; se mantuvieron juntas para ilustrar la dependencia de la exposición y se asignaron a la misma partición.

## Composición

| Categoría de referencia | Desarrollo | Prueba | Total |
|---|---|---|---|
| 1 adecuada | 14 | 28 | 42 |
| 2 parcial | 7 | 15 | 22 |
| 3 deficiente | 5 | 7 | 12 |
| 4 muy oscura | 1 | 2 | 3 |
| **Total** | **27** | **52** | **79** |

Condiciones más frecuentes (etiquetas de `catalogo.csv`, una imagen puede tener varias): avenida 15, luz de sodio 13, calle 13, vehículos 13, faros 11, residencial 11, LED 9, banqueta 9, suelo mojado 9, vegetación 8, crepúsculo 8, callejón 7, sendero 7, estacionamiento 7.

El conjunto **no está balanceado** por categoría: predominan las escenas con iluminación aparente adecuada porque son las más comunes en Commons. Las categorías 3 y 4 tienen pocas imágenes, así que sus resultados son poco precisos.

## Partición

La partición desarrollo/prueba se hizo una sola vez, estratificada por categoría, con semilla 2026 (`experimentos/comun.py::crear_particion`) y quedó escrita en `catalogo.csv`. Todos los parámetros se eligieron mirando solo desarrollo. El conjunto de prueba se usó al final, una vez.

## Anotaciones

Ver `ANOTACION.md`. Resumen: rejilla de 8 × 6 celdas por imagen con etiquetas `D` (suelo oscuro), `I` (suelo iluminado) y `X` (no evaluable). Las hizo un solo anotador (el asistente de IA que preparó esta versión) **antes** de ejecutar el algoritmo; el equipo debe revisarlas.

## Contexto de aplicación

El método es general. Un municipio como Ecatepec de Morelos (Estado de México) podría aplicarlo para priorizar visitas de inspección con fotos propias tomadas con exposición fija, pero este conjunto no contiene fotos de Ecatepec.
