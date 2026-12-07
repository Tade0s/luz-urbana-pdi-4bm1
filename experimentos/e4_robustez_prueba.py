"""Experimento 4. Robustez del método final ante degradaciones controladas (conjunto de prueba).

Cada degradación se aplica a la fotografía real y se mide:
  * F1 por celdas contra la referencia (¿sigue acertando?);
  * IoU entre la máscara original y la degradada (¿cambia el resultado?);
  * cambio medio de la fracción oscura (puntos porcentuales).
Los cambios de brillo/gamma simulan otra exposición de la cámara: el resultado DEBE cambiar,
porque el método mide intensidad digital, no iluminancia. Se reporta para cuantificarlo.
"""
import cv2
import numpy as np

from comun import (RESULTADOS, cargar_anotaciones, cargar_imagenes, guardar_csv, mascara_celdas,
                   metricas, particion, prediccion_celdas)
from iluminacion import pipeline

rng = np.random.default_rng(11)


def lut(img, f):
    return cv2.LUT(img, np.clip([f(i) for i in range(256)], 0, 255).astype(np.uint8))


DEGRADACIONES = {
    "original": lambda im: im,
    "ruido gaussiano sigma=10": lambda im: np.clip(im + rng.normal(0, 10, im.shape), 0, 255).astype(np.uint8),
    "sal y pimienta 2 %": None,
    "JPEG calidad 20": lambda im: cv2.imdecode(cv2.imencode(".jpg", im, [cv2.IMWRITE_JPEG_QUALITY, 20])[1], 1),
    "desenfoque gaussiano sigma=2": lambda im: cv2.GaussianBlur(im, (0, 0), 2),
    "resolución 1/2": lambda im: cv2.resize(im, (im.shape[1] // 2, im.shape[0] // 2), interpolation=cv2.INTER_AREA),
    "resolución 1/4": lambda im: cv2.resize(im, (im.shape[1] // 4, im.shape[0] // 4), interpolation=cv2.INTER_AREA),
    "brillo x0.7 (menos exposición)": lambda im: lut(im, lambda i: 0.7 * i),
    "brillo x1.4 (más exposición)": lambda im: lut(im, lambda i: 1.4 * i),
    "gamma 0.8 (aclara sombras)": lambda im: lut(im, lambda i: 255 * (i / 255) ** 0.8),
    "gamma 1.25 (oscurece sombras)": lambda im: lut(im, lambda i: 255 * (i / 255) ** 1.25),
    "contraste x0.8": lambda im: lut(im, lambda i: 128 + 0.8 * (i - 128)),
}


def sal_pimienta(im):
    out = im.copy(); m = rng.random(im.shape[:2])
    out[m < 0.01] = 0; out[m > 0.99] = 255
    return out


DEGRADACIONES["sal y pimienta 2 %"] = sal_pimienta

anot = cargar_anotaciones()
test = sorted(i for i, p in particion().items() if p == "prueba")
imgs = cargar_imagenes(test)
base = {i: pipeline.analizar(imgs[i], roi=mascara_celdas(anot[i]["celdas"], imgs[i].shape)) for i in test}
filas = []
for nombre, f in DEGRADACIONES.items():
    R, P, ious, dfr = [], [], [], []
    for i in test:
        roi = mascara_celdas(anot[i]["celdas"], imgs[i].shape)
        res = pipeline.analizar(f(imgs[i]), roi=roi)
        m = res.mascara_oscura
        b = base[i].mascara_oscura
        if m.shape != b.shape:
            m = cv2.resize(m.astype(np.uint8), b.shape[::-1], interpolation=cv2.INTER_NEAREST).astype(bool)
            valida = base[i].etapas["valida"]
        else:
            valida = res.etapas["valida"]
        r, p = prediccion_celdas(m, valida, anot[i]["celdas"])
        R.append(r); P.append(p)
        u = (m | b).sum()
        ious.append((m & b).sum() / u if u else 1.0)
        dfr.append(100 * (res.indicadores["fraccion_oscura"] - base[i].indicadores["fraccion_oscura"]))
    me = metricas(np.concatenate(R), np.concatenate(P))
    filas.append({"degradacion": nombre, "F1": me["F1"], "kappa": me["kappa"], "precision": me["precision"],
                  "sensibilidad": me["sensibilidad"], "IoU_vs_original": float(np.mean(ious)),
                  "cambio_fraccion_pp": float(np.mean(dfr))})
    print(f"{nombre:32s} F1={me['F1']:.3f} IoU={np.mean(ious):.3f} dfrac={np.mean(dfr):+.1f} pp")
guardar_csv(RESULTADOS / "e4_robustez.csv", filas)
