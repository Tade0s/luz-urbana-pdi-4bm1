# Auditoría de falsos positivos · Equipo 6 · Luz Urbana (pipeline v2)

Actividad «Bajo la lupa»: los dos casos donde el programa v2 se equivoca más, sin modificar el programa.

| Carpeta | Contenido |
|---|---|
| `ficha/` | **Ficha de Auditoría** (plantilla de la actividad). Secciones 1 y 2 llenas; la 3 es para el equipo auditor y la 4 y la 5 se llenan después de la réplica |
| `documento/` | Documento completo: fichas técnicas, diagnóstico, propuesta (con funciones de OpenCV y NumPy), promesa de entrega para la v3_Calibrada y reflexiones |
| `evidencias/` | Por caso: original, intermedia, histograma, máscara, error en rojo y salida segmentada; CSV de características y de celdas; `resultados_auditoria.json` con la huella SHA-256 del código auditado |
| `padlet/` | Lo que se publicó en Padlet |
| `codigo/` | `auditar.py` (corre el programa v2 tal cual) y `fichas_padlet.py` |

Casos: `Eq6_Img026_v2` = `dataset/imagenes/n026.jpg` (falso positivo) y `Eq6_Img014_v2` = `dataset/imagenes/n014.jpg` (falso negativo).

Para repetir la auditoría desde la raíz del repositorio (no escribe nada fuera de la carpeta de salida):

    python auditoria/codigo/auditar.py . auditoria/evidencias_repetidas

El registro de lo que aprendimos y cómo nos sentimos está en el Diario de trabajo (`bitacora/DIARIO_DE_TRABAJO_PDI_eq6.docx`), sección 13.

**Ficha editable para el equipo auditor** (Google Docs, cualquiera con el enlace puede escribir): https://docs.google.com/document/d/10yPgCjksFQOvj3JYFe8gpJ2fw5tfDdO5xT3pMU1MR38/edit
