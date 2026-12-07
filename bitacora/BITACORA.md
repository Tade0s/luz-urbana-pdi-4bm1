# Bitácora del proyecto

La bitácora de la versión anterior (generada con Codex) se conserva sin cambios en `BITACORA_version_anterior.md`.

## Sesiones de trabajo de esta versión

Actividades realizadas con el asistente de IA (Claude) el 5 y 6 de diciembre de 2026. Cada fila tiene evidencia en el repositorio.

| Fecha | Actividad verificada | Evidencia |
|---|---|---|
| 5 dic. 2026 | Auditoría de la versión anterior: código, conjunto de datos, experimentos, informe y presentación. La versión anterior se movió completa a `_version_anterior_codex/` (no se borró). | `_version_anterior_codex/` |
| 5 dic. 2026 | Búsqueda de 487 fotografías candidatas en Wikimedia Commons (solo licencias libres) y revisión visual en hojas de contactos; selección de 80 y eliminación de un duplicado. | `herramientas/buscar_candidatos.py`, `herramientas/hoja_contactos.py`, `dataset/catalogo.csv` |
| 5 dic. 2026 | Anotación de referencia por celdas (8 × 6) antes de ejecutar el algoritmo; partición desarrollo/prueba con semilla 2026. | `dataset/anotaciones/celdas.txt`, `dataset/ANOTACION.md` |
| 5 dic. 2026 | Implementación del pipeline (luminancia, mediana, top-hat, componentes conexas, circularidad, paso bajo en Fourier, umbral, morfología) y de Otsu, Kapur y Watershed para comparación. | `app/iluminacion/` |
| 5 dic. 2026 | Experimentos de ajuste y estabilidad con el conjunto de desarrollo; selección del método con una regla declarada antes de usar prueba. | `experimentos/e1_*.py`, `e2_*.py`, `resultados/e1_ajuste.csv`, `e2_estabilidad.csv` |
| 5-6 dic. 2026 | Evaluación única en prueba, robustez ante degradaciones y figuras. Corrección de la detección de fuentes de luz (se calcula sobre la imagen filtrada) tras observar inestabilidad con ruido sal y pimienta. | `experimentos/e3_*.py`, `e4_*.py`, `e5_*.py`, `resultados/` |
| 6 dic. 2026 | Interfaz gráfica, ejecutable de Windows y su prueba (apertura de una foto, análisis, modo polígono). Se detectó y corrigió que el ejecutable no incluía matplotlib y que la ventana no cabía en pantallas de 1080 px. | `app/interfaz.py`, `ejecutable/LuzUrbana.exe` |
| 6 dic. 2026 | Ocho pruebas unitarias del software. | `pruebas/test_pipeline.py` |
| 6 dic. 2026 | Reejecución completa de E1–E5 con el método congelado para que todas las cifras salgan del mismo código; informe (Word y PDF) y presentación generados desde los resultados. | `herramientas/generar_informe.py`, `herramientas/generar_presentacion.py`, `informe/`, `presentacion/` |
| 7 dic. 2026 | Corrección de la historieta: los recuadros técnicos ahora coinciden con las 8 etapas del programa (antes describían CIELAB, distancia L2, Watershed y GLCM). | `historieta/El_ultimo_foco_de_Ecatepec.pdf` |
| 7 dic. 2026 | Documentos de apoyo: el prompt por fases con el diagrama del pipeline y «El porqué de todo» (justificación, guion de demostración y preguntas frecuentes). | `documentos/` |
| 7 dic. 2026 | Diario de trabajo con planeación, funciones de cada rol y participación en el programa final; repositorio privado en GitHub. | `bitacora/DIARIO_DE_TRABAJO_PDI_eq6.docx` |
| 7 dic. 2026 | Registro separado en tres documentos sin repetir información: Diario de trabajo (en infinitivo, con reflexión individual), Bitácora del proyecto (prompts, pruebas y fallos) y Documentación técnica. Repositorio público. | `bitacora/*.docx`, `documentos/DOCUMENTACION_TECNICA_Luz_Urbana.docx` |

## Pendiente para el equipo

* Revisar la referencia de anotación (ver `dataset/ANOTACION.md` y el Anexo C del informe) y, si hay cambios, volver a ejecutar `experimentos/e3_evaluacion_prueba.py`.
* Trasladar la presentación a Canva (o Genially) si la profesora exige que se presente desde esa plataforma.
* Completar la tabla siguiente, la coevaluación, la autoevaluación y la heteroevaluación con información real.

## Registro del equipo para aula y laboratorio

Completar con actividades efectivamente realizadas por cada integrante y con las fechas reales.

| Fecha y sesión | Integrante y rol | Tarea realizada y decisión | Evidencia |
|---|---|---|---|
| | | | |
| | | | |
| | | | |

Después de una sesión, agrega una reflexión breve. Describe qué entendiste, qué observación cambió tu decisión, cómo la comprobaste y qué duda queda para la próxima sesión. Distingue tu experiencia personal de las evidencias que generó el programa.
