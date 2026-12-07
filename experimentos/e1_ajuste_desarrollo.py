"""Experimento 1. Comparación de técnicas y ajuste de parámetros SOLO con el conjunto de desarrollo.

Cada bloque cambia una decisión del pipeline manteniendo las demás en su valor base.
Criterio de selección: F1 de la clase "oscura" por celdas; en empate (< 0.01) se prefiere
la opción más simple. Salida: experimentos/resultados/e1_ajuste.csv
"""
from comun import RESULTADOS, cargar_anotaciones, cargar_imagenes, evaluar, guardar_csv, particion

anot = cargar_anotaciones()
part = particion()
dev = sorted(i for i, p in part.items() if p == "desarrollo")
imgs = cargar_imagenes(dev)
print(f"Desarrollo: {len(dev)} imágenes")

BASE = {}
bloques = []
# A. Método de umbralización sobre L
for t in range(20, 95, 5):
    bloques.append(("A_umbral", f"fijo T={t}", {"metodo_umbral": "fijo", "umbral_fijo": t}))
for m in ("otsu", "kapur"):
    bloques.append(("A_umbral", m, {"metodo_umbral": m}))
for f in (0.3, 0.5, 0.7, 0.9):
    bloques.append(("A_umbral", f"relativo {f}·mediana", {"metodo_umbral": "relativo", "factor_relativo": f}))
# B. Escala del paso bajo (iluminación aparente)
for s in (0, 4, 8, 12, 20, 32):
    bloques.append(("B_sigma", f"sigma={s}", {"sigma_iluminacion": s}))
# C. Filtro de ruido
for modo, k in (("ninguno", 1), ("mediana", 3), ("mediana", 5), ("mediana", 7), ("gaussiano", 5), ("bilateral", 7)):
    bloques.append(("C_filtro", f"{modo} {k}", {"filtro": modo, "mediana": k}))
# D. Transformación de intensidad previa
for modo in ("ninguno", "ecualizacion", "clahe", "gamma"):
    bloques.append(("D_preproceso", modo, {"preproceso": modo}))
# E. Exclusión de fuentes de luz
for v in (True, False):
    bloques.append(("E_fuentes", f"excluir={v}", {"excluir_fuentes": v}))
# F. Morfología
for ap, ci in ((1, 1), (5, 1), (1, 11), (5, 11), (9, 21)):
    bloques.append(("F_morfologia", f"apertura {ap} / cierre {ci}", {"apertura": ap, "cierre": ci}))
# G. Combinaciones de preproceso + Otsu (métodos "adaptativos" clásicos)
for pre in ("ecualizacion", "clahe"):
    bloques.append(("G_combinado", f"{pre} + otsu", {"preproceso": pre, "metodo_umbral": "otsu"}))

# H. Ajuste conjunto umbral x escala del paso bajo
for s in (0, 4, 12):
    for t in range(35, 65, 5):
        bloques.append(("H_conjunto", f"sigma={s}, T={t}", {"sigma_iluminacion": s, "umbral_fijo": t}))

filas = []
for bloque, nombre, params in bloques:
    m, _ = evaluar(dev, anot, imgs, **{**BASE, **params})
    filas.append({"bloque": bloque, "variante": nombre, **m})
    print(f"{bloque:13s} {nombre:28s} F1={m['F1']:.3f} kappa={m['kappa']:.3f} P={m['precision']:.3f} S={m['sensibilidad']:.3f}")
guardar_csv(RESULTADOS / "e1_ajuste.csv", filas)
