# Luz Urbana: regiones aparentemente oscuras en espacios públicos

Proyecto final de Procesamiento Digital de Imágenes · ESCOM-IPN · Grupo 4BM1 · 2026.
Relación con el ODS 11 (ciudades y comunidades sostenibles): alumbrado y seguridad percibida en espacios públicos.

El programa toma una fotografía nocturna de una calle, banqueta, sendero o estacionamiento y marca las partes del suelo que **se ven oscuras**. Usa solo técnicas clásicas de PDI: no usa aprendizaje automático, redes neuronales ni modelos preentrenados. Mide intensidad digital de la foto, **no lux**, y no verifica normas de alumbrado.

## Estructura

| Carpeta | Contenido |
|---|---|
| `app/` | Código de la aplicación. `iluminacion/` es el núcleo de PDI (pipeline, umbrales); `interfaz.py` es la GUI; `ejemplos/` y `recursos/` se empaquetan en el .exe. |
| `ejecutable/` | `LuzUrbana.exe` para Windows (no requiere Python). |
| `dataset/` | 79 fotografías de Wikimedia Commons, `catalogo.csv` (autor, licencia, enlace, partición, SHA-256), anotaciones y su protocolo (`DATASET.md`, `ANOTACION.md`). |
| `experimentos/` | Cinco scripts reproducibles (E1–E5) y sus resultados (`resultados/`, `resultados/figuras/`). |
| `pruebas/` | Pruebas unitarias del software (no son validación experimental). |
| `herramientas/` | Scripts que se usaron una vez para descargar candidatas, armar el conjunto y generar hojas de anotación. |
| `informe/` | Informe en Word y PDF, e **Informe técnico final** (`Informe_Tecnico_Final_PDI.docx`, con la estructura de la profesora y la v3_Calibrada); sus figuras en `informe/figuras_informe_final/`, generadas con `herramientas/evidencias_informe_final.py` y `herramientas/diagrama_pipeline.py`. |
| `presentacion/` | Presentación editable (PPTX, importable en Canva) y guion. |
| `bitacora/` | **Diario de trabajo** (actividades, qué hizo cada integrante, reflexiones, cómo se sintió cada integrante según su rol en cada actividad y los prompts que se le fueron dando a Claude) y **Bitácora del proyecto** (flujo de trabajo, prompts, pruebas, fallos y correcciones, del video a GitHub), ambos en Word; registro en Markdown. |
| `documentos/` | **Documentación técnica** (pipeline, módulos, parámetros, experimentos, resultados y el prompt final por fases, listo para copiar), el prompt por fases y «El porqué de todo» (justificación, guion de demostración y preguntas frecuentes). |
| `historieta/` | «El último foco de Ecatepec», con recuadros técnicos alineados con las 8 etapas del programa. |

## Usar el ejecutable

1. Abre `ejecutable/LuzUrbana.exe` (la primera vez tarda unos segundos en descomprimirse; Windows SmartScreen puede pedir «Ejecutar de todos modos» porque el archivo no está firmado).
2. «Abrir fotografía» o «Ejemplos».
3. Elige la zona de análisis: **Horizonte** (todo lo que queda bajo una línea), **Polígono** (rodea el suelo con clics y pulsa «Cerrar contorno») o **Imagen completa**.
4. «Analizar». Arrastra el divisor ámbar para comparar original y resultado.
5. Las pestañas *Etapas del pipeline*, *Histograma* y *Laboratorio PDI* muestran cada técnica por separado. «Exportar resultados» guarda imágenes PNG y un reporte JSON.

También se puede abrir una foto directamente: `LuzUrbana.exe ruta\a\foto.jpg`.

## Ejecutar desde el código

Requiere Python 3.12.

```
pip install -r requirements.txt
python app/interfaz.py
```

## Reproducir los experimentos

```
cd experimentos
python e1_ajuste_desarrollo.py       # ajuste de parámetros, solo desarrollo
python e2_estabilidad_desarrollo.py  # estabilidad de la máscara, solo desarrollo
python e3_evaluacion_prueba.py       # evaluación final en prueba (método congelado)
python e4_robustez_prueba.py         # degradaciones controladas en prueba
python e5_figuras.py                 # figuras del informe
python -m unittest discover -s ../pruebas
```

En Windows, si la consola falla al imprimir acentos, ejecuta antes `set PYTHONIOENCODING=utf-8`.

## Resultado principal

Con 52 fotografías de prueba que no se usaron para ajustar, comparando contra una referencia anotada por celdas: **F1 = 0.73**, kappa de Cohen = 0.62, precisión = 0.78, sensibilidad = 0.68. En desarrollo el F1 fue 0.85; la diferencia indica sobreajuste moderado. Otsu (0.56), Kapur (0.55), CLAHE + Otsu (0.51) y Watershed (0.70) quedaron por debajo del umbral fijo. El resultado cambia mucho con la exposición de la cámara (brillo ×0.7 → +17.5 puntos porcentuales de fracción oscura). Detalles y límites en el informe.

**Advertencia:** la referencia la hizo un solo anotador (el asistente de IA que preparó esta versión) y el equipo debe revisarla antes de tomar las cifras como definitivas (ver `dataset/ANOTACION.md`).

## Versiones

| Versión | Fecha | Qué es | Dónde está |
|---|---|---|---|
| v1 | 5 dic. 2026 | Primera versión, hecha con Codex. Se auditó y se reemplazó, pero no se borró. | Su bitácora está en `bitacora/BITACORA_version_anterior.md`; el código se guardó aparte, en `_version_anterior_codex/` (no se sube al repositorio). |
| v2 | 5 y 6 dic. 2026 | Programa final reconstruido por fases: 8 etapas y umbral fijo T = 45. F1 = 0.73 y kappa = 0.62 con las 52 fotos de prueba. Etiqueta `v2` en GitHub. | `app/` y `ejecutable/LuzUrbana.exe` |
| **v3_Calibrada (actual)** | 14 dic. 2026 | Ajustes de la auditoría «Bajo la lupa» en el código (reflejos del suelo como luz, normalización de exposición y umbral híbrido), cada uno con su parámetro y su prueba unitaria. La calibración E6, solo con desarrollo, no mostró mejora sobre la v2 (F1 0.845; el mejor ajuste dio 0.844), así que quedan desactivados y la v3_Calibrada usa los parámetros de la v2. | Etiqueta `v3_Calibrada`, `experimentos/e6_calibracion_v3.py`, `auditoria/evidencias_v3/`, `ejecutable/LuzUrbana.exe` |

Los archivos de evidencia usan la nomenclatura `Eq6_Img<número>_v<versión>`, por ejemplo `Eq6_Img026_v2`. La huella SHA-256 del código de la v2 está en `auditoria/evidencias/resultados_auditoria.json`: si el código cambia, la huella cambia.

## Documentos en Google Docs

Los mismos documentos de `bitacora/` y `auditoria/ficha/`, en línea y editables con el enlace.

| Documento | Enlace |
|---|---|
| Diario de trabajo | https://docs.google.com/document/d/1cxOp1CuadSxdR0TevuwqU4ptbhL7M17CRURk1z87Iyw/edit |
| Bitácora del proyecto | https://docs.google.com/document/d/1QA2Ct38ThMutclAHM4iDCXe3DiYwxBwnudZlZV64i34/edit |
| Documentación técnica | https://docs.google.com/document/d/1zkgs-jkaWQjRGfANRHkLUH28vjPqXg4BPpNHiuQDqRc/edit |
| Ficha de auditoría | https://docs.google.com/document/d/10yPgCjksFQOvj3JYFe8gpJ2fw5tfDdO5xT3pMU1MR38/edit |

## Reconstruir el ejecutable

Desde `app/`, con rutas absolutas en `--add-data`:

```
python -m PyInstaller --noconfirm --onefile --windowed --name LuzUrbana --icon recursos/icono.ico --add-data "<ruta>/app/ejemplos;ejemplos" --add-data "<ruta>/app/recursos;recursos" --collect-data customtkinter --exclude-module scipy --distpath ../ejecutable interfaz.py
```
