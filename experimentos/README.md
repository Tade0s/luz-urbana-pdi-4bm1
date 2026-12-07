# Experimentos

Todos leen `dataset/catalogo.csv` (partición) y `dataset/anotaciones/celdas.txt` (referencia), e importan el mismo pipeline que usa la aplicación (`app/iluminacion`).

| Script | Conjunto | Pregunta | Salida |
|---|---|---|---|
| `e1_ajuste_desarrollo.py` | desarrollo (27) | ¿Qué umbral, escala del paso bajo, filtro, preproceso y morfología funcionan mejor? | `e1_ajuste.csv` |
| `e2_estabilidad_desarrollo.py` | desarrollo | Entre variantes empatadas en E1, ¿cuál da una máscara más estable ante ruido, JPEG y resolución? | `e2_estabilidad.csv` |
| `e3_evaluacion_prueba.py` | prueba (52) | Desempeño del método congelado frente a alternativas; desglose por condición e imagen; categoría por escena. | `e3_*.csv`, `e3_resumen.json` |
| `e4_robustez_prueba.py` | prueba | ¿Cuánto cambia el resultado con ruido, compresión, desenfoque, resolución y exposición? | `e4_robustez.csv` |
| `e5_figuras.py` | ambos | Figuras del informe y la presentación. | `resultados/figuras/` |

## Evaluación

* **Unidad:** celda de una rejilla 8 × 6. La ROI de evaluación es la unión de celdas `D` e `I` de la referencia.
* **Predicción por celda:** la celda es oscura si al menos el 50 % de sus píxeles válidos está en la máscara oscura.
* **Métricas** (clase positiva = oscura): precisión, sensibilidad, especificidad, F1, exactitud balanceada, kappa de Cohen e IoU por celdas.
* **Regla de selección**, declarada antes de abrir prueba: en E1, máximo F1 en desarrollo y, en empate (< 0.01), la opción más simple. Como la métrica por celdas no distingue variantes de filtrado, paso bajo y morfología, en E2 se eligió la variante de mayor F1 entre las que tienen IoU de estabilidad ≥ 0.98 (resultado: mediana 5, σ = 4, apertura 5 y cierre 11).

`comun.py` contiene la carga de datos, la partición, las métricas y la función `evaluar`.
