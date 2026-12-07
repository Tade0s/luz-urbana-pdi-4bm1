"""Experimento 2 (desarrollo). Estabilidad de la máscara a nivel de píxel.

La métrica por celdas de E1 no distingue máscaras fragmentadas de máscaras coherentes
(una celda solo pregunta si la mayoría de sus píxeles es oscura). Este experimento
compara variantes del filtrado, del paso bajo y de la morfología con dos criterios:
  * IoU entre la máscara de la imagen original y la de la imagen degradada
    (ruido gaussiano, ruido sal y pimienta, JPEG q=25, resolución 1/2);
  * número medio de zonas oscuras por imagen (fragmentación).
Salida: experimentos/resultados/e2_estabilidad.csv
"""
import cv2
import numpy as np

from comun import RESULTADOS, cargar_anotaciones, cargar_imagenes, guardar_csv, mascara_celdas, particion
from iluminacion import pipeline

rng = np.random.default_rng(7)


def degradar(img, tipo):
    if tipo == "gauss8":
        return np.clip(img + rng.normal(0, 8, img.shape), 0, 255).astype(np.uint8)
    if tipo == "salpimienta2":
        out = img.copy(); m = rng.random(img.shape[:2])
        out[m < 0.01] = 0; out[m > 0.99] = 255
        return out
    if tipo == "jpeg25":
        return cv2.imdecode(cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 25])[1], cv2.IMREAD_COLOR)
    if tipo == "mitad":
        return cv2.resize(img, (img.shape[1] // 2, img.shape[0] // 2), interpolation=cv2.INTER_AREA)
    raise ValueError(tipo)


def iou(a, b):
    u = (a | b).sum()
    return float((a & b).sum() / u) if u else 1.0


anot = cargar_anotaciones()
dev = sorted(i for i, p in particion().items() if p == "desarrollo")
imgs = cargar_imagenes(dev)
variantes = {
    "sin filtro, sigma 0, sin morfología": {"filtro": "ninguno", "sigma_iluminacion": 0, "apertura": 1, "cierre": 1},
    "mediana 5, sigma 0, sin morfología": {"sigma_iluminacion": 0, "apertura": 1, "cierre": 1},
    "mediana 5, sigma 0, morfología": {"sigma_iluminacion": 0},
    "mediana 5, sigma 4, morfología": {"sigma_iluminacion": 4},
    "mediana 5, sigma 8, morfología": {"sigma_iluminacion": 8},
    "mediana 5, sigma 12, morfología": {"sigma_iluminacion": 12},
    "mediana 5, sigma 12, sin morfología": {"sigma_iluminacion": 12, "apertura": 1, "cierre": 1},
    "mediana 5, sigma 12, morfología, sin exclusión": {"sigma_iluminacion": 12, "excluir_fuentes": False},
}
tipos = ("gauss8", "salpimienta2", "jpeg25", "mitad")
filas = []
for nombre, params in variantes.items():
    ious = {t: [] for t in tipos}; nzonas = []
    for i in dev:
        roi = mascara_celdas(anot[i]["celdas"], imgs[i].shape)
        base = pipeline.analizar(imgs[i], roi=roi, **params)
        nzonas.append(len(base.zonas))
        for t in tipos:
            d = degradar(imgs[i], t)
            r = pipeline.analizar(d, roi=roi, **params)
            m = r.mascara_oscura
            if m.shape != base.mascara_oscura.shape:
                m = cv2.resize(m.astype(np.uint8), base.mascara_oscura.shape[::-1], interpolation=cv2.INTER_NEAREST).astype(bool)
            ious[t].append(iou(base.mascara_oscura, m))
    fila = {"variante": nombre, **{f"IoU_{t}": float(np.mean(v)) for t, v in ious.items()},
            "IoU_medio": float(np.mean([np.mean(v) for v in ious.values()])),
            "zonas_por_imagen": float(np.mean(nzonas))}
    filas.append(fila)
    print({k: (round(v, 3) if isinstance(v, float) else v) for k, v in fila.items()})
guardar_csv(RESULTADOS / "e2_estabilidad.csv", filas)
