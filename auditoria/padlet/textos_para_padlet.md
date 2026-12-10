# Textos para copiar en Padlet

## Publicación 1 · Ficha técnica 1 · Falso positivo
Adjuntar: `Eq6_Img026_v2_Ficha.png` (y `Eq6_Img026_v2_Segmentada.png` si se quiere la salida del programa)

**Equipo 6 · Luz Urbana · Pipeline v2 · Eq6_Img026_v2.png**
Tipo de error: falso positivo.
Síntoma: el programa confunde el asfalto mojado, que se ve casi negro entre los reflejos, con suelo sin alumbrado, y borra los reflejos de los charcos como si fueran lámparas. Marca 65.7 % del suelo como oscuro cuando la referencia da cerca de 25 %: infla el área oscura en 40.7 puntos y sube la categoría de 2 a 3.
Etapa: 5 (52 reflejos en el suelo tratados como fuentes de luz) → 6 → 7 (umbral fijo T = 45).

## Publicación 2 · Ficha técnica 2 · Falso negativo
Adjuntar: `Eq6_Img014_v2_Ficha.png` (y `Eq6_Img014_v2_Segmentada.png`)

**Equipo 6 · Luz Urbana · Pipeline v2 · Eq6_Img014_v2.png**
Tipo de error: falso negativo.
Síntoma: la foto quedó expuesta clara y el paseo del primer plano, que es la parte oscura de la escena, queda con L ≈ 64, arriba del umbral fijo T = 45. El programa marca 16.0 % del suelo como oscuro cuando la referencia da cerca de 79 %: lo subestima en 62.6 puntos y baja la categoría de 3 a 2.
Etapa: 7 (umbral absoluto). No es ruido: la diferencia media entre Y y su mediana es solo 3.1.

## Publicación 3 · Diagnóstico, propuesta y promesa
Adjuntar: `Auditoria_Falsos_Positivos_Eq6_v2.pdf`

Los dos errores salen de la misma decisión: el programa decide «oscuro» comparando contra un número fijo (45), sin ver el contexto de la escena.
Propuesta para la v3_Calibrada:
1. Normalización de exposición por escena, con factor acotado.
2. Reflejos en el suelo como evidencia de luz e indicador de suelo mojado.
3. Umbral híbrido: absoluto más relativo local.
Lo comprobaremos con el mismo protocolo de la v2: ajustar solo con las fotos de desarrollo y evaluar una sola vez con las 52 de prueba.

## Publicación 4 · Ficha de Auditoría (plantilla para el equipo auditor)
Adjuntar: `Ficha_Auditoria_Eq6_v2.pdf`.
Ficha editable (cualquiera con el enlace puede escribir): https://docs.google.com/document/d/10yPgCjksFQOvj3JYFe8gpJ2fw5tfDdO5xT3pMU1MR38/edit

**Equipo 6 · Luz Urbana · Ficha de Auditoría**
Aquí está la plantilla de la actividad con nuestros dos casos (Eq6_Img026_v2 y Eq6_Img014_v2). Llenamos las secciones 1 y 2. La sección 3 (dictamen técnico) es para el equipo auditor: pueden escribir directo en el documento de Google Docs. Las secciones 4 y 5 las completamos nosotros después de la réplica.
Imágenes en tamaño original, CSV y script: https://github.com/Tade0s/luz-urbana-pdi-4bm1/tree/main/auditoria
