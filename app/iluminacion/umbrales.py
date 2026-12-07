"""Histograma y métodos de umbralización implementados a partir de su definición.

Todos operan sobre un vector de intensidades enteras 0-255 (los píxeles de la ROI).
"""
import numpy as np


def histograma(valores: np.ndarray) -> np.ndarray:
    """h[k] = número de píxeles con intensidad k (k = 0..255)."""
    return np.bincount(np.clip(valores, 0, 255).astype(np.int64).ravel(), minlength=256).astype(np.float64)


def otsu(valores: np.ndarray) -> int:
    """Umbral de Otsu (1979): maximiza la varianza entre clases
    sigma_B^2(t) = [mu_T * w(t) - mu(t)]^2 / (w(t) [1 - w(t)])."""
    p = histograma(valores)
    p /= max(p.sum(), 1.0)
    k = np.arange(256)
    w = np.cumsum(p)                 # probabilidad acumulada de la clase 0
    mu = np.cumsum(p * k)            # media acumulada
    mu_t = mu[-1]
    den = w * (1.0 - w)
    with np.errstate(divide="ignore", invalid="ignore"):
        sb = np.where(den > 0, (mu_t * w - mu) ** 2 / den, 0.0)
    return int(np.argmax(sb))        # clase 0: intensidades <= t


def kapur(valores: np.ndarray) -> int:
    """Umbral de Kapur, Sahoo y Wong (1985): maximiza H_0(t) + H_1(t),
    la suma de las entropías de las distribuciones normalizadas de cada clase."""
    p = histograma(valores)
    p /= max(p.sum(), 1.0)
    w = np.cumsum(p)
    mejor_t, mejor_h = 0, -np.inf
    eps = 1e-12
    for t in range(255):
        w0, w1 = w[t], 1.0 - w[t]
        if w0 < eps or w1 < eps:
            continue
        p0 = p[: t + 1] / w0
        p1 = p[t + 1:] / w1
        h = -np.sum(p0[p0 > 0] * np.log(p0[p0 > 0])) - np.sum(p1[p1 > 0] * np.log(p1[p1 > 0]))
        if h > mejor_h:
            mejor_t, mejor_h = t, h
    return int(mejor_t)


def relativo(valores: np.ndarray, factor: float = 0.5) -> int:
    """Umbral proporcional a la mediana de la ROI: t = factor * mediana."""
    return int(factor * float(np.median(valores))) if valores.size else 0
