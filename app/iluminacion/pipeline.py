"""Pipeline final: regiones aparentemente oscuras en fotografías nocturnas de espacios públicos.

Etapas (cada una se guarda en Resultado.etapas para la interfaz y el informe):
  1. Normalización de resolución (lado mayor = 960 px).
  2. Luminancia Y = 0.299 R + 0.587 G + 0.114 B (operación punto a punto).
  3. Filtro de mediana 5x5 (ruido impulsivo, de compresión y de sensor).
  4. Fuentes de luz y destellos: saturación + top-hat blanco -> componentes conexas,
     descriptores (área, circularidad) y máscara de exclusión dilatada.
  5. Iluminación aparente L: paso bajo gaussiano en el dominio de Fourier, normalizado
     por la máscara válida (ROI sin fuentes de luz). Separa la variación lenta (luz)
     de la textura fina (reflectancia: marcas viales, juntas, grava).
  6. Umbralización de L dentro de la ROI (umbral absoluto elegido con el conjunto de ajuste).
  7. Morfología: apertura + cierre con elemento estructurante elíptico, y eliminación de
     componentes pequeñas.
  8. Componentes conexas: zonas oscuras con área, intensidad media y posición.
  9. Indicadores de la escena y categoría aparente.

El resultado describe intensidades digitales de la fotografía. No mide iluminancia (lux).
"""
from __future__ import annotations

from dataclasses import dataclass, field

import cv2
import numpy as np

from . import umbrales

# Parámetros congelados tras el ajuste con el conjunto de desarrollo (ver experimentos/).
PARAMETROS = {
    "lado_max": 960,
    "preproceso": "ninguno",     # ninguno | ecualizacion | clahe | gamma (solo para experimentos)
    "filtro": "mediana",         # mediana | gaussiano | bilateral | ninguno
    "mediana": 5,
    "excluir_fuentes": True,
    "umbral_saturacion": 240,
    "tophat_radio": 15,
    "tophat_umbral": 60,
    "dilatacion_fuentes": 9,
    "sigma_iluminacion": 4.0,    # desviación estándar del paso bajo (px, imagen de 960 px)
    "metodo_umbral": "fijo",
    "umbral_fijo": 45,
    "factor_relativo": 0.5,
    "apertura": 5,
    "cierre": 11,
    "area_min_roi": 0.003,       # fracción mínima de la ROI para conservar una zona oscura
    "horizonte": 0.45,           # ROI por omisión: filas por debajo de esta fracción de altura
    # cortes de la fracción oscura para la categoría aparente (ajustados en desarrollo)
    "cortes_categoria": (0.15, 0.30, 0.95),
    # --- ajustes de la v3_Calibrada (auditoría «Bajo la lupa»); con estos valores se comporta como la v2
    "version": "v3_Calibrada",
    "reflejos_suelo": "excluir",       # excluir (v2) | evidencia: las fuentes dentro del suelo son reflejos y cuentan como luz
    "normalizar_exposicion": False,    # P1: L_n = L * clip(R / L_ref, g_min, g_max), L_ref = percentil de L
    "nivel_referencia": 95.0,          # R
    "percentil_referencia": 90,
    "ganancia_min": 0.6,
    "ganancia_max": 1.0,
    "umbral_hibrido": False,           # oscuro si L <= T, o si T < L <= T_alto y L <= alfa * E (E = dilatación de L)
    "umbral_alto": 70,
    "alfa_relativo": 0.6,
    "envolvente": 61,                  # diámetro (px) del elemento estructurante de la envolvente E
    "regla_mojado": False,             # la vecindad de un reflejo no se marca oscura por la banda relativa
    "vecindad_reflejo": 31,
}

# Versiones del método. analizar(img, **VERSIONES["v2"]) reproduce la v2 exactamente.
VERSIONES = {
    "v2": {"version": "v2", "reflejos_suelo": "excluir", "normalizar_exposicion": False,
           "umbral_hibrido": False, "regla_mojado": False, "cortes_categoria": (0.15, 0.30, 0.95)},
    # Calibración E6 (solo desarrollo, 56 combinaciones): ningún ajuste mejoró el F1 de la v2 (0.845)
    # en 0.01 o más, así que la v3_Calibrada conserva los parámetros de la v2 con los ajustes desactivados.
    "v3_Calibrada": {"version": "v3_Calibrada", "reflejos_suelo": "excluir", "normalizar_exposicion": False,
                     "umbral_hibrido": False, "regla_mojado": False, "cortes_categoria": (0.15, 0.30, 0.95)},
}

CATEGORIAS = {
    1: "Iluminación aparente adecuada",
    2: "Iluminación aparente parcial",
    3: "Iluminación aparente deficiente",
    4: "Escena muy oscura",
}


@dataclass
class Resultado:
    imagen: np.ndarray                      # BGR redimensionada
    roi: np.ndarray                         # bool
    y: np.ndarray                           # luminancia uint8
    y_filtrada: np.ndarray                  # uint8
    fuentes: np.ndarray                     # bool, máscara de fuentes de luz (sin dilatar)
    exclusion: np.ndarray                   # bool, fuentes dilatadas
    iluminacion: np.ndarray                 # float32, L (0-255), NaN fuera de la zona válida
    umbral: int
    mascara_umbral: np.ndarray              # bool, antes de morfología
    mascara_oscura: np.ndarray              # bool, final
    zonas: list = field(default_factory=list)
    lista_fuentes: list = field(default_factory=list)
    indicadores: dict = field(default_factory=dict)
    etapas: dict = field(default_factory=dict)
    parametros: dict = field(default_factory=dict)


# ----------------------------------------------------------------------------- utilidades
def redimensionar(img: np.ndarray, lado_max: int) -> np.ndarray:
    h, w = img.shape[:2]
    s = lado_max / max(h, w)
    if abs(s - 1.0) < 1e-3:
        return img.copy()
    interp = cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC
    return cv2.resize(img, (round(w * s), round(h * s)), interpolation=interp)


def luminancia(img_bgr: np.ndarray) -> np.ndarray:
    """Y (Rec. 601) como combinación lineal punto a punto de los canales."""
    b, g, r = [c.astype(np.float32) for c in cv2.split(img_bgr)]
    return np.clip(0.299 * r + 0.587 * g + 0.114 * b + 0.5, 0, 255).astype(np.uint8)


def roi_horizonte(forma, horizonte: float) -> np.ndarray:
    h, w = forma[:2]
    roi = np.zeros((h, w), bool)
    roi[int(round(horizonte * h)):, :] = True
    return roi


def roi_poligono(forma, puntos_norm) -> np.ndarray:
    """Polígono en coordenadas normalizadas (0-1, origen arriba a la izquierda)."""
    h, w = forma[:2]
    pts = np.array([[round(x * (w - 1)), round(y * (h - 1))] for x, y in puntos_norm], np.int32)
    m = np.zeros((h, w), np.uint8)
    cv2.fillPoly(m, [pts], 1)
    return m.astype(bool)


def elipse(d: int) -> np.ndarray:
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (d, d))


# ----------------------------------------------------------------------- etapas del pipeline
def detectar_fuentes(y: np.ndarray, p: dict):
    """Fuentes de luz y destellos: píxeles casi saturados o picos locales (top-hat blanco)."""
    r = p["tophat_radio"]
    tophat = cv2.morphologyEx(y, cv2.MORPH_TOPHAT, elipse(2 * r + 1))
    candidatos = (y >= p["umbral_saturacion"]) | ((tophat >= p["tophat_umbral"]) & (y >= 180))
    candidatos = cv2.morphologyEx(candidatos.astype(np.uint8), cv2.MORPH_OPEN, elipse(3))
    n, etiquetas, stats, centros = cv2.connectedComponentsWithStats(candidatos, connectivity=8)
    mascara = np.zeros_like(candidatos, bool)
    lista = []
    for i in range(1, n):
        area = int(stats[i, cv2.CC_STAT_AREA])
        if area < 6:
            continue
        comp = (etiquetas == i)
        mascara |= comp
        contornos, _ = cv2.findContours(comp.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        per = max(cv2.arcLength(contornos[0], True), 1.0)
        circ = float(min(1.0, 4 * np.pi * area / per ** 2))
        lista.append({
            "area_px": area, "perimetro_px": round(per, 1), "circularidad": round(circ, 3),
            "centro": (round(float(centros[i][0]), 1), round(float(centros[i][1]), 1)),
            "tipo": "puntual" if circ >= 0.55 and area <= 0.01 * y.size else "extensa",
        })
    exclusion = cv2.dilate(mascara.astype(np.uint8), elipse(2 * p["dilatacion_fuentes"] + 1)).astype(bool)
    return mascara, exclusion, lista, tophat


def filtro_gaussiano_fourier(f: np.ndarray, sigma: float) -> np.ndarray:
    """Convolución con gaussiana de desviación sigma (px) realizada en frecuencia:
    G = IFFT( FFT(f) * H ),  H(u,v) = exp(-2 pi^2 sigma^2 (u^2 + v^2)),  u,v en ciclos/píxel.
    Se rellena por reflexión para evitar el efecto de la periodicidad de la DFT."""
    pad = int(np.ceil(3 * sigma))
    g = cv2.copyMakeBorder(f.astype(np.float32), pad, pad, pad, pad, cv2.BORDER_REFLECT)
    u = np.fft.fftfreq(g.shape[1])[None, :]
    v = np.fft.fftfreq(g.shape[0])[:, None]
    H = np.exp(-2.0 * (np.pi * sigma) ** 2 * (u ** 2 + v ** 2))
    out = np.real(np.fft.ifft2(np.fft.fft2(g) * H))
    return out[pad:-pad, pad:-pad].astype(np.float32)


def iluminacion_aparente(y_f: np.ndarray, valida: np.ndarray, sigma: float) -> np.ndarray:
    """Promedio gaussiano normalizado (convolución normalizada):
    L = G*(Y . W) / G*(W), con W = 1 en la zona válida. Así el cielo, las fachadas
    excluidas o los destellos no contaminan la estimación sobre el suelo."""
    w = valida.astype(np.float32)
    num = filtro_gaussiano_fourier(y_f.astype(np.float32) * w, sigma)
    den = filtro_gaussiano_fourier(w, sigma)
    L = np.full(y_f.shape, np.nan, np.float32)
    ok = valida & (den > 1e-3)
    L[ok] = num[ok] / den[ok]
    return L


def preprocesar(y: np.ndarray, modo: str) -> np.ndarray:
    """Transformaciones de intensidad evaluadas como alternativas (no forman parte del método final)."""
    if modo == "ninguno":
        return y
    if modo == "ecualizacion":
        return cv2.equalizeHist(y)
    if modo == "clahe":
        return cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8)).apply(y)
    if modo == "gamma":
        return realce_gamma(y, 0.5)
    raise ValueError(modo)


def filtrar(y: np.ndarray, modo: str, k: int) -> np.ndarray:
    if modo == "mediana" and k > 1:
        return cv2.medianBlur(y, k)
    if modo == "gaussiano" and k > 1:
        return cv2.GaussianBlur(y, (k, k), 0)
    if modo == "bilateral":
        return cv2.bilateralFilter(y, k, 40, 5)
    return y.copy()


def calcular_umbral(valores: np.ndarray, p: dict) -> int:
    m = p["metodo_umbral"]
    if valores.size == 0:
        return 0
    if m == "fijo":
        return int(p["umbral_fijo"])
    if m == "otsu":
        return umbrales.otsu(valores)
    if m == "kapur":
        return umbrales.kapur(valores)
    if m == "relativo":
        return umbrales.relativo(valores, p["factor_relativo"])
    raise ValueError(m)


def limpiar_mascara(m: np.ndarray, roi: np.ndarray, p: dict) -> np.ndarray:
    m8 = m.astype(np.uint8)
    if p["apertura"] > 1:
        m8 = cv2.morphologyEx(m8, cv2.MORPH_OPEN, elipse(p["apertura"]))
    if p["cierre"] > 1:
        m8 = cv2.morphologyEx(m8, cv2.MORPH_CLOSE, elipse(p["cierre"]))
    m8 &= roi.astype(np.uint8)
    area_min = p["area_min_roi"] * max(int(roi.sum()), 1)
    n, et, st, _ = cv2.connectedComponentsWithStats(m8, connectivity=8)
    keep = np.zeros(n, bool)
    keep[1:] = st[1:, cv2.CC_STAT_AREA] >= area_min
    return keep[et]


def describir_zonas(mask: np.ndarray, L: np.ndarray, roi_px: int):
    n, et, st, cen = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=8)
    zonas = []
    for i in range(1, n):
        comp = et == i
        a = int(st[i, cv2.CC_STAT_AREA])
        zonas.append({
            "area_px": a,
            "porcentaje_roi": round(100.0 * a / max(roi_px, 1), 2),
            "L_media": round(float(np.nanmean(L[comp])), 1),
            "centro": (round(float(cen[i][0]), 1), round(float(cen[i][1]), 1)),
            "caja": tuple(int(v) for v in st[i, :4]),
        })
    zonas.sort(key=lambda z: -z["area_px"])
    for k, z in enumerate(zonas, 1):
        z["id"] = k
    return zonas


def categoria(fraccion: float, cortes) -> int:
    return 1 + int(np.searchsorted(np.asarray(cortes), fraccion, side="right"))


# ------------------------------------------------------------ ajustes de la v3_Calibrada
def separar_reflejos(fuentes: np.ndarray, lista: list, roi: np.ndarray, p: dict):
    """P2. Una fuente cuyo centro cae dentro de la zona de suelo es un reflejo (charco, asfalto
    mojado), no una lámpara: se conserva como evidencia de luz en vez de excluirse.
    Devuelve (fuentes_fuera, reflejos, lista_fuera)."""
    n, et = cv2.connectedComponents(fuentes.astype(np.uint8), connectivity=8)
    reflejos = np.zeros_like(fuentes, bool)
    for i in range(1, n):
        comp = et == i
        ys, xs = np.nonzero(comp)
        if roi[int(round(ys.mean())), int(round(xs.mean()))]:
            reflejos |= comp
    lista_fuera = [f for f in lista if not roi[int(round(f["centro"][1])), int(round(f["centro"][0]))]]
    return fuentes & ~reflejos, reflejos, lista_fuera


def normalizar_exposicion(L: np.ndarray, valida: np.ndarray, p: dict):
    """P1. Transformación lineal de intensidad con un percentil del histograma de L:
    L_n = g · L,  g = clip(R / L_ref, g_min, g_max),  L_ref = percentil p de L en la zona válida.
    El límite de g evita aclarar una escena que está oscura de verdad."""
    v = L[valida & ~np.isnan(L)]
    if v.size == 0:
        return L, 1.0
    l_ref = float(np.percentile(v, p["percentil_referencia"]))
    g = float(np.clip(p["nivel_referencia"] / max(l_ref, 1.0), p["ganancia_min"], p["ganancia_max"]))
    return (L * g).astype(np.float32), g


def segmentar(L: np.ndarray, valida: np.ndarray, reflejos: np.ndarray, t: int, p: dict) -> np.ndarray:
    """Máscara antes de la morfología. v2: L <= T. v3 (umbral híbrido): además, en la banda
    T < L <= T_alto, un píxel es oscuro si L <= alfa · E, con E la envolvente local de iluminación
    (dilatación en escala de grises de L: máximo en un disco). Con la regla de suelo mojado, la
    vecindad de un reflejo no se marca por la banda relativa."""
    ok = valida & ~np.isnan(L)
    L0 = np.nan_to_num(L, nan=0.0)
    m = ok & (L0 <= t)
    if p["umbral_hibrido"]:
        E = cv2.dilate(L0, elipse(p["envolvente"]))
        banda = ok & (L0 > t) & (L0 <= p["umbral_alto"])
        rel = banda & (L0 <= p["alfa_relativo"] * E)
        if p["regla_mojado"] and reflejos.any():
            cerca = cv2.dilate(reflejos.astype(np.uint8), elipse(p["vecindad_reflejo"])).astype(bool)
            rel &= ~cerca
        m |= rel
    return m


# --------------------------------------------------------------------------- función principal
def analizar(img_bgr: np.ndarray, roi: np.ndarray | None = None, poligono=None, **cambios) -> Resultado:
    """Ejecuta el pipeline completo. `roi` (bool, del tamaño de img) o `poligono` (normalizado)
    definen la zona de análisis; si no se indica, se usa el suelo bajo la línea de horizonte."""
    p = {**PARAMETROS, **cambios}
    escala_roi = roi is not None
    img = redimensionar(img_bgr, p["lado_max"])
    if escala_roi:
        roi = cv2.resize(roi.astype(np.uint8), (img.shape[1], img.shape[0]),
                         interpolation=cv2.INTER_NEAREST).astype(bool)
    elif poligono:
        roi = roi_poligono(img.shape, poligono)
    else:
        roi = roi_horizonte(img.shape, p["horizonte"])

    y = luminancia(img)
    y_pre = preprocesar(y, p["preproceso"])
    y_f = filtrar(y_pre, p["filtro"], p["mediana"])
    fuentes, exclusion, lista_fuentes, tophat = detectar_fuentes(filtrar(y, p["filtro"], p["mediana"]), p)
    reflejos = np.zeros_like(fuentes)
    if p["reflejos_suelo"] == "evidencia":
        fuera, reflejos, lista_fuentes = separar_reflejos(fuentes, lista_fuentes, roi, p)
        exclusion = cv2.dilate(fuera.astype(np.uint8), elipse(2 * p["dilatacion_fuentes"] + 1)).astype(bool)
    if not p["excluir_fuentes"]:
        exclusion = np.zeros_like(exclusion)
    valida = roi & ~exclusion
    if p["sigma_iluminacion"] > 0:
        L = iluminacion_aparente(y_f, valida, p["sigma_iluminacion"])
    else:
        L = np.where(valida, y_f.astype(np.float32), np.nan).astype(np.float32)
    ganancia = 1.0
    if p["normalizar_exposicion"]:
        L, ganancia = normalizar_exposicion(L, valida, p)
    vals = np.round(L[valida & ~np.isnan(L)]).astype(np.int32)
    t = calcular_umbral(vals, p)
    m_umbral = segmentar(L, valida, reflejos, t, p)
    m_final = limpiar_mascara(m_umbral, valida, p)

    roi_px = int(valida.sum())
    frac = float(m_final.sum()) / max(roi_px, 1)
    media = float(np.mean(vals)) if vals.size else 0.0
    ind = {
        "pixeles_roi_validos": roi_px,
        "fraccion_oscura": round(frac, 4),
        "porcentaje_oscuro": round(100 * frac, 1),
        "umbral": int(t),
        "L_media": round(media, 1),
        "L_p10": round(float(np.percentile(vals, 10)), 1) if vals.size else 0.0,
        "uniformidad_aparente": round(float(np.percentile(vals, 10)) / media, 3) if media > 0 else 0.0,
        "fuentes_luz": len(lista_fuentes),
        "fuentes_puntuales": sum(f["tipo"] == "puntual" for f in lista_fuentes),
        "fraccion_saturada": round(float((y >= 250).mean()), 4),
        "fraccion_reflejos_suelo": round(float(reflejos[roi].mean()) if roi.any() else 0.0, 4),
        "ganancia_exposicion": round(ganancia, 3),
        "version": p["version"],
    }
    ind["categoria"] = categoria(frac, p["cortes_categoria"])
    ind["categoria_texto"] = CATEGORIAS[ind["categoria"]]
    zonas = describir_zonas(m_final, L, roi_px)
    ind["zonas_oscuras"] = len(zonas)

    res = Resultado(img, roi, y, y_f, fuentes, exclusion, L, int(t), m_umbral, m_final,
                    zonas, lista_fuentes, ind, parametros=p)
    res.etapas = {"tophat": tophat, "valida": valida, "reflejos": reflejos}
    return res


# ------------------------------------------------------------- técnica comparativa: Watershed
def zonas_watershed(res: Resultado, percentil_claro: float = 85.0):
    """Divide la zona válida en "cuencas" de iluminación con la transformada Watershed.
    Marcadores: núcleos claros (L >= percentil) y núcleos oscuros (máscara final erosionada).
    El relieve es la magnitud del gradiente (Sobel) de L. Cada cuenca se clasifica como
    oscura si su L media es <= umbral. Devuelve (etiquetas, máscara_oscura_watershed)."""
    valida = res.etapas["valida"] & ~np.isnan(res.iluminacion)
    L = np.nan_to_num(res.iluminacion, nan=0.0).astype(np.float32)
    if valida.sum() < 50:
        return np.zeros(L.shape, np.int32), np.zeros(L.shape, bool)
    gx = cv2.Sobel(L, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(L, cv2.CV_32F, 0, 1, ksize=3)
    grad = cv2.normalize(cv2.magnitude(gx, gy), None, 0, 255, cv2.NORM_MINMAX).astype(np.uint8)
    t_claro = np.percentile(L[valida], percentil_claro)
    claros = (valida & (L >= t_claro)).astype(np.uint8)
    oscuros = cv2.erode(res.mascara_oscura.astype(np.uint8), elipse(15))
    marcadores = np.zeros(L.shape, np.int32)
    n1, e1 = cv2.connectedComponents(claros)
    marcadores[e1 > 0] = e1[e1 > 0]
    n2, e2 = cv2.connectedComponents(oscuros)
    marcadores[e2 > 0] = e2[e2 > 0] + n1
    marcadores[~valida] = n1 + n2 + 1            # fondo (fuera de la ROI)
    etiquetas = cv2.watershed(cv2.cvtColor(grad, cv2.COLOR_GRAY2BGR), marcadores.copy())
    oscura = np.zeros(L.shape, bool)
    for k in np.unique(etiquetas):
        if k <= 0 or k == n1 + n2 + 1:
            continue
        reg = (etiquetas == k) & valida
        if reg.any() and L[reg].mean() <= res.umbral:
            oscura |= reg
    etiquetas[~valida] = 0
    return etiquetas, oscura


# ------------------------------------------------------------------------- visualización
def superponer(res: Resultado, alfa: float = 0.55, contorno_roi: bool = True, numerar: bool = True) -> np.ndarray:
    """Imagen original con las zonas oscuras en magenta y las fuentes de luz en amarillo."""
    out = res.imagen.copy()
    col = np.zeros_like(out)
    col[:] = (255, 0, 255)
    m = res.mascara_oscura
    out[m] = (out[m] * (1 - alfa) + col[m] * alfa).astype(np.uint8)
    cs, _ = cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(out, cs, -1, (255, 0, 255), 2)
    if contorno_roi:
        cr, _ = cv2.findContours(res.roi.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        cv2.drawContours(out, cr, -1, (255, 220, 0), 2)
    cf, _ = cv2.findContours(res.fuentes.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    cv2.drawContours(out, cf, -1, (0, 230, 255), 2)
    if numerar:
        for z in res.zonas[:9]:
            x, yy = int(z["centro"][0]), int(z["centro"][1])
            cv2.putText(out, str(z["id"]), (x - 7, yy + 7), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 0), 4)
            cv2.putText(out, str(z["id"]), (x - 7, yy + 7), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 255, 255), 2)
    return out


def mapa_iluminacion(res: Resultado) -> np.ndarray:
    """L en pseudocolor (mapa de color) con lo que queda fuera de la zona válida en gris oscuro."""
    L = np.nan_to_num(res.iluminacion, nan=0.0)
    c = cv2.applyColorMap(np.clip(L, 0, 255).astype(np.uint8), cv2.COLORMAP_INFERNO)
    c[np.isnan(res.iluminacion)] = (40, 40, 40)
    return c


def realce_gamma(img: np.ndarray, gamma: float = 0.5) -> np.ndarray:
    """s = 255 (r/255)^gamma; gamma < 1 aclara los tonos oscuros (solo para visualizar)."""
    lut = np.array([255 * (i / 255) ** gamma for i in range(256)], np.uint8)
    return cv2.LUT(img, lut)
