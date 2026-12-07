"""Experimento 3. Evaluación del método congelado en el conjunto de PRUEBA (no usado para ajustar).

1. Cortes de categoría: se recalculan solo con desarrollo y se verifica que coincidan con
   los congelados en pipeline.PARAMETROS.
2. Comparación de métodos por celdas (prueba): método final contra alternativas clásicas.
3. ROI anotada contra ROI automática por línea de horizonte.
4. Desglose por condición (etiquetas del catálogo) y por imagen (casos de éxito y fallo).
5. Categoría aparente por imagen: matriz de confusión y correlación de Spearman.
Salidas en experimentos/resultados/.
"""
import itertools
import json

import numpy as np
from scipy.stats import spearmanr

from comun import (RESULTADOS, cargar_anotaciones, cargar_imagenes, evaluar, guardar_csv,
                   mascara_celdas, metricas, particion, prediccion_celdas)
from iluminacion import pipeline

anot = cargar_anotaciones()
part = particion()
dev = sorted(i for i, p in part.items() if p == "desarrollo")
test = sorted(i for i, p in part.items() if p == "prueba")
imgs = cargar_imagenes(dev + test)
resumen = {"n_desarrollo": len(dev), "n_prueba": len(test)}

# 1. Cortes de categoría (solo desarrollo)
def fraccion(ids, **kw):
    out = {}
    for i in ids:
        r = pipeline.analizar(imgs[i], roi=mascara_celdas(anot[i]["celdas"], imgs[i].shape), **kw)
        out[i] = r.indicadores["fraccion_oscura"]
    return out

fr_dev = fraccion(dev)
mejor = None
for c in itertools.combinations(np.round(np.arange(0.05, 1.0, 0.05), 2), 3):
    pred = [pipeline.categoria(fr_dev[i], c) for i in dev]
    acc = np.mean([p == anot[i]["categoria"] for p, i in zip(pred, dev)])
    mae = np.mean([abs(p - anot[i]["categoria"]) for p, i in zip(pred, dev)])
    clave = (acc, -mae, -sum(c))
    if mejor is None or clave > mejor[0]:
        mejor = (clave, tuple(float(x) for x in c))
resumen["cortes_desarrollo"] = mejor[1]
assert tuple(pipeline.PARAMETROS["cortes_categoria"]) == mejor[1], (mejor, pipeline.PARAMETROS["cortes_categoria"])

# 2. Comparación de métodos en prueba (y en desarrollo como referencia de generalización)
METODOS = {
    "Final: mediana + paso bajo (sigma 4) + T=45 + morfología": {},
    "Sin paso bajo (sigma 0), T=45": {"sigma_iluminacion": 0},
    "Otsu sobre L": {"metodo_umbral": "otsu"},
    "Kapur sobre L": {"metodo_umbral": "kapur"},
    "Relativo 0.7 x mediana": {"metodo_umbral": "relativo", "factor_relativo": 0.7},
    "Ecualización + Otsu": {"preproceso": "ecualizacion", "metodo_umbral": "otsu"},
    "CLAHE + Otsu": {"preproceso": "clahe", "metodo_umbral": "otsu"},
    "CLAHE + T=45": {"preproceso": "clahe"},
}
filas, por_img_final = [], None
for nombre, kw in METODOS.items():
    for conj, ids in (("desarrollo", dev), ("prueba", test)):
        m, pi = evaluar(ids, anot, imgs, **kw)
        filas.append({"metodo": nombre, "conjunto": conj, **m})
        if conj == "prueba" and not kw:
            por_img_final = pi
        print(f"{conj:10s} {nombre:55s} F1={m['F1']:.3f} kappa={m['kappa']:.3f}")

# Watershed como clasificador de cuencas (misma ROI y umbral)
for conj, ids in (("desarrollo", dev), ("prueba", test)):
    R, P = [], []
    for i in ids:
        res = pipeline.analizar(imgs[i], roi=mascara_celdas(anot[i]["celdas"], imgs[i].shape))
        _, mw = pipeline.zonas_watershed(res)
        r, p = prediccion_celdas(mw, res.etapas["valida"], anot[i]["celdas"])
        R.append(r); P.append(p)
    m = metricas(np.concatenate(R), np.concatenate(P))
    filas.append({"metodo": "Watershed (cuencas con L media <= T)", "conjunto": conj, **m})
    print(f"{conj:10s} {'Watershed':55s} F1={m['F1']:.3f} kappa={m['kappa']:.3f}")
guardar_csv(RESULTADOS / "e3_comparacion_metodos.csv", filas)

# 3. ROI automática (horizonte) contra ROI anotada
m_h, _ = evaluar(test, anot, imgs, roi_modo="horizonte")
resumen["prueba_roi_horizonte"] = m_h

# 4. Por imagen y por condición
filas_img = []
for i in test:
    d = por_img_final[i]
    m = metricas(d["ref"], d["pred"])
    ind = d["res"].indicadores
    filas_img.append({"id": i, "categoria_ref": anot[i]["categoria"], "categoria_pred": ind["categoria"],
                      "fraccion_oscura": ind["fraccion_oscura"], "L_media": ind["L_media"],
                      "celdas_eval": len(d["ref"]), "celdas_D_ref": int(d["ref"].sum()),
                      "TP": m["TP"], "FP": m["FP"], "FN": m["FN"], "TN": m["TN"],
                      "exactitud": (m["TP"] + m["TN"]) / max(len(d["ref"]), 1),
                      "etiquetas": " ".join(anot[i]["etiquetas"])})
guardar_csv(RESULTADOS / "e3_por_imagen_prueba.csv", filas_img)

GRUPOS = {
    "Pavimento mojado / reflejos": {"mojado", "reflejos", "encharcamiento"},
    "Niebla": {"niebla"},
    "Faros de vehículos": {"faros", "faros_propios"},
    "Nieve": {"nieve"},
    "Crepúsculo (luz natural residual)": {"crepusculo"},
    "Vegetación / sombras": {"vegetacion", "sombras"},
    "Luz de sodio (cálida)": {"sodio"},
    "Luz LED (blanca)": {"led"},
    "Vista elevada / perspectiva baja": {"vista_elevada", "perspectiva_baja"},
    "Ruido / desenfoque": {"ruido", "desenfoque", "desenfoque_movimiento"},
    "Callejón / calle estrecha": {"callejon"},
    "Avenida": {"avenida", "carretera", "carretera_urbana"},
    "Residencial": {"residencial"},
}
filas_g = []
for g, tags in GRUPOS.items():
    ids = [i for i in test if tags & set(anot[i]["etiquetas"])]
    if not ids:
        continue
    m = metricas(np.concatenate([por_img_final[i]["ref"] for i in ids]),
                 np.concatenate([por_img_final[i]["pred"] for i in ids]))
    filas_g.append({"condicion": g, "imagenes": len(ids), "celdas": m["TP"] + m["FP"] + m["FN"] + m["TN"],
                    "celdas_D": m["TP"] + m["FN"], **{k: m[k] for k in ("precision", "sensibilidad", "F1", "kappa")},
                    "exactitud": (m["TP"] + m["TN"]) / max(m["TP"] + m["FP"] + m["FN"] + m["TN"], 1)})
guardar_csv(RESULTADOS / "e3_por_condicion_prueba.csv", filas_g)

# 5. Categoría aparente
ref = np.array([f["categoria_ref"] for f in filas_img]); pred = np.array([f["categoria_pred"] for f in filas_img])
conf = np.zeros((4, 4), int)
for r, p in zip(ref, pred):
    conf[r - 1, p - 1] += 1
rho, pval = spearmanr([f["fraccion_oscura"] for f in filas_img], ref)
resumen.update({
    "prueba_final": next(f for f in filas if f["conjunto"] == "prueba" and f["metodo"].startswith("Final")),
    "desarrollo_final": next(f for f in filas if f["conjunto"] == "desarrollo" and f["metodo"].startswith("Final")),
    "categoria_exactitud": float((ref == pred).mean()),
    "categoria_a_una_distancia": float((np.abs(ref - pred) <= 1).mean()),
    "categoria_confusion_filas_ref_cols_pred": conf.tolist(),
    "spearman_fraccion_vs_categoria": {"rho": float(rho), "p": float(pval)},
})
json.dump(resumen, open(RESULTADOS / "e3_resumen.json", "w", encoding="utf-8"), indent=2, ensure_ascii=False)
print(json.dumps({k: v for k, v in resumen.items() if "final" not in k}, indent=1, ensure_ascii=False))
