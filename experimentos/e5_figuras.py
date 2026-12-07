"""Experimento 5. Figuras y demostraciones para el informe y la presentación.

Genera (experimentos/resultados/figuras/):
  f01_dataset.png          mosaico del dataset por categoría
  f02_etapas.png           etapas del pipeline en una foto de prueba
  f03_histogramas.png      histogramas con umbral fijo, Otsu y Kapur
  f04_metodos.png          comparación visual de métodos de umbralización
  f05_fourier.png          espectro, filtro gaussiano y equivalencia espacio-frecuencia
  f06_watershed.png        cuencas Watershed y máscara resultante
  f07_fuentes.png          fuentes de luz, top-hat y circularidad
  f08_exito_fallo.png      casos de acierto y de fallo contra la referencia por celdas
  f09_exposicion.png       misma escena con dos exposiciones (n035 / n036)
  f10_reflectancia.png     demostración: menos luz y pavimento más oscuro producen la misma imagen
  g01_umbral.png           F1 (desarrollo) vs umbral fijo, con Otsu y Kapur como referencia
  g02_metodos.png          F1 por método en desarrollo y prueba
  g03_robustez.png         IoU y F1 ante degradaciones
  g04_condiciones.png      F1 por condición (prueba)
  f00_diagrama.png         diagrama del pipeline
"""
import csv
import json

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

from comun import COLS, FILAS, DATASET, RESULTADOS, cargar_anotaciones, leer_imagen, mascara_celdas, particion  # noqa: E402
from iluminacion import pipeline, umbrales  # noqa: E402

OUT = RESULTADOS / "figuras"
OUT.mkdir(parents=True, exist_ok=True)
plt.rcParams.update({"font.family": "Arial", "font.size": 10, "axes.spines.top": False,
                     "axes.spines.right": False, "axes.edgecolor": "#666666", "axes.labelcolor": "#191919",
                     "xtick.color": "#444444", "ytick.color": "#444444", "figure.dpi": 150})
AZUL, GRIS, NARANJA, TEXTO = "#257de0", "#a8a8a8", "#f47230", "#191919"
anot = cargar_anotaciones()
part = particion()


def rgb(img):
    return cv2.cvtColor(img, cv2.COLOR_BGR2RGB)


def analizar_id(i, **kw):
    img = leer_imagen(DATASET / "imagenes" / f"{i}.jpg")
    return pipeline.analizar(img, roi=mascara_celdas(anot[i]["celdas"], img.shape), **kw)


def ejes_imagen(ax, im, titulo, cmap=None):
    ax.imshow(im, cmap=cmap)
    ax.set_title(titulo, fontsize=9, color=TEXTO)
    ax.axis("off")


def rejilla(img, celdas, pred=None):
    """Dibuja la referencia por celdas (borde) y, si se da, la predicción (relleno)."""
    out = img.copy()
    h, w = out.shape[:2]
    for r in range(FILAS):
        for c in range(COLS):
            e = celdas[r, c]
            if e == "X":
                continue
            y0, y1 = round(r * h / FILAS), round((r + 1) * h / FILAS)
            x0, x1 = round(c * w / COLS), round((c + 1) * w / COLS)
            col = (255, 0, 255) if e == "D" else (255, 220, 0)
            cv2.rectangle(out, (x0 + 3, y0 + 3), (x1 - 3, y1 - 3), col, 3)
    return out


# ------------------------------------------------------------------ f01 mosaico del dataset
def f01():
    filas = list(csv.DictReader(open(DATASET / "catalogo.csv", encoding="utf-8")))
    fig, axs = plt.subplots(4, 6, figsize=(12, 6.6))
    nombres = {1: "Iluminación aparente adecuada", 2: "Parcial", 3: "Deficiente", 4: "Muy oscura"}
    for k, cat in enumerate((1, 2, 3, 4)):
        ids = [f["id"] for f in filas if int(f["categoria_referencia"]) == cat][:: max(1, len([1 for f in filas if int(f["categoria_referencia"]) == cat]) // 6)][:6]
        for j in range(6):
            ax = axs[k, j]
            ax.axis("off")
            if j < len(ids):
                im = leer_imagen(DATASET / "imagenes" / f"{ids[j]}.jpg")
                im = cv2.resize(im, (320, 213), interpolation=cv2.INTER_AREA)
                ax.imshow(rgb(im))
                ax.set_title(ids[j], fontsize=8, color="#444444")
        axs[k, 0].text(-0.08, 0.5, nombres[cat], transform=axs[k, 0].transAxes, rotation=90,
                       va="center", ha="right", fontsize=9, color=TEXTO)
    fig.tight_layout()
    fig.savefig(OUT / "f01_dataset.png", bbox_inches="tight")
    plt.close(fig)


# ------------------------------------------------------------------ f02 etapas del pipeline
def f02(i="n002"):
    res = analizar_id(i)
    fig, axs = plt.subplots(2, 4, figsize=(13, 5.4))
    roi_vis = res.imagen.copy()
    roi_vis[~res.roi] = (roi_vis[~res.roi] * 0.3).astype(np.uint8)
    ejes_imagen(axs[0, 0], rgb(res.imagen), "1. Original (redimensionada)")
    ejes_imagen(axs[0, 1], rgb(roi_vis), "2. Zona de análisis (ROI)")
    ejes_imagen(axs[0, 2], res.y, "3. Luminancia Y", "gray")
    ejes_imagen(axs[0, 3], res.y_filtrada, "4. Mediana 5×5", "gray")
    fu = cv2.cvtColor(res.y, cv2.COLOR_GRAY2RGB)
    fu[res.exclusion] = (255, 200, 0)
    fu[res.fuentes] = (255, 255, 0)
    ejes_imagen(axs[1, 0], fu, f"5. Fuentes de luz ({len(res.lista_fuentes)}) y exclusión")
    ejes_imagen(axs[1, 1], rgb(pipeline.mapa_iluminacion(res)), "6. Iluminación aparente L (σ = 4)")
    ejes_imagen(axs[1, 2], res.mascara_umbral, f"7. Umbral L ≤ {res.umbral}", "gray")
    ejes_imagen(axs[1, 3], rgb(pipeline.superponer(res)), f"8. Morfología + componentes: {res.indicadores['porcentaje_oscuro']} %")
    fig.tight_layout()
    fig.savefig(OUT / "f02_etapas.png", bbox_inches="tight")
    plt.close(fig)
    return res


# ------------------------------------------------------------------ f03 histogramas
def f03(ids=("n006", "n002")):
    fig, axs = plt.subplots(1, 2, figsize=(11, 3.4))
    for ax, i in zip(axs, ids):
        res = analizar_id(i)
        v = np.round(res.iluminacion[res.etapas["valida"] & ~np.isnan(res.iluminacion)]).astype(int)
        h = umbrales.histograma(v)
        ax.bar(np.arange(256), h / h.sum() * 100, width=1.0, color=GRIS)
        for t, nom, col, ls in ((45, "Fijo T = 45", AZUL, "-"), (umbrales.otsu(v), "Otsu", NARANJA, "--"),
                                (umbrales.kapur(v), "Kapur", TEXTO, ":")):
            ax.axvline(t, color=col, ls=ls, lw=2, label=f"{nom} ({t})")
        ax.set_xlim(0, 255)
        ax.set_xlabel("Intensidad L (0-255)")
        ax.set_ylabel("% de píxeles de la ROI")
        ax.set_title(f"{i} · categoría de referencia {anot[i]['categoria']}", fontsize=10)
        ax.legend(frameon=False, fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT / "f03_histogramas.png", bbox_inches="tight")
    plt.close(fig)


# ------------------------------------------------------------------ f04 comparación de métodos
def f04(ids=("n006", "n024")):
    metodos = [("Final (T = 45)", {}), ("Otsu", {"metodo_umbral": "otsu"}), ("Kapur", {"metodo_umbral": "kapur"}),
               ("CLAHE + Otsu", {"preproceso": "clahe", "metodo_umbral": "otsu"})]
    fig, axs = plt.subplots(len(ids), 5, figsize=(14, 2.9 * len(ids)))
    for r, i in enumerate(ids):
        base = analizar_id(i)
        ejes_imagen(axs[r, 0], rgb(rejilla(base.imagen, anot[i]["celdas"])), f"{i}: referencia (magenta = oscura)")
        for c, (nom, kw) in enumerate(metodos, 1):
            res = analizar_id(i, **kw)
            ejes_imagen(axs[r, c], rgb(pipeline.superponer(res, numerar=False)), f"{nom} · T={res.umbral} · {res.indicadores['porcentaje_oscuro']} %")
    fig.tight_layout()
    fig.savefig(OUT / "f04_metodos.png", bbox_inches="tight")
    plt.close(fig)


# ------------------------------------------------------------------ f05 Fourier
def f05(i="n002"):
    res = analizar_id(i)
    y = res.y_filtrada.astype(np.float32)
    F = np.fft.fftshift(np.fft.fft2(y))
    espectro = np.log1p(np.abs(F))
    sigma = pipeline.PARAMETROS["sigma_iluminacion"]
    u = np.fft.fftshift(np.fft.fftfreq(y.shape[1]))[None, :]
    v = np.fft.fftshift(np.fft.fftfreq(y.shape[0]))[:, None]
    H = np.exp(-2 * (np.pi * sigma) ** 2 * (u ** 2 + v ** 2))
    g_frec = pipeline.filtro_gaussiano_fourier(y, sigma)
    g_esp = cv2.GaussianBlur(y, (0, 0), sigma, borderType=cv2.BORDER_REFLECT)
    dif = np.abs(g_frec - g_esp)
    fig, axs = plt.subplots(1, 4, figsize=(14, 3.3))
    ejes_imagen(axs[0], y, "Y filtrada (dominio espacial)", "gray")
    ejes_imagen(axs[1], espectro, "log(1 + |F(u,v)|), centrado", "magma")
    ejes_imagen(axs[2], H, f"Filtro gaussiano H(u,v), σ = {sigma:g} px", "gray")
    ejes_imagen(axs[3], g_frec, "IFFT(F·H): componente lenta", "gray")
    fig.tight_layout()
    fig.savefig(OUT / "f05_fourier.png", bbox_inches="tight")
    plt.close(fig)
    return {"max_dif_espacial_vs_frecuencia": float(dif[10:-10, 10:-10].max()),
            "media_dif": float(dif.mean())}


# ------------------------------------------------------------------ f06 Watershed
def f06(i="n061"):
    res = analizar_id(i)
    et, mw = pipeline.zonas_watershed(res)
    rng = np.random.default_rng(3)
    colores = rng.integers(40, 255, (et.max() + 2, 3)).astype(np.uint8)
    vis = colores[np.clip(et, 0, None)]
    vis[et <= 0] = 0
    fig, axs = plt.subplots(1, 3, figsize=(12, 3.4))
    ejes_imagen(axs[0], rgb(pipeline.mapa_iluminacion(res)), "Iluminación aparente L")
    ejes_imagen(axs[1], vis, f"Cuencas Watershed ({len(np.unique(et)) - 1})")
    sup = res.imagen.copy()
    sup[mw] = (sup[mw] * 0.45 + np.array([255, 0, 255]) * 0.55).astype(np.uint8)
    ejes_imagen(axs[2], rgb(sup), "Cuencas con L media ≤ T")
    fig.tight_layout()
    fig.savefig(OUT / "f06_watershed.png", bbox_inches="tight")
    plt.close(fig)


# ------------------------------------------------------------------ f07 fuentes de luz
def f07(i="n029"):
    res = analizar_id(i)
    fig, axs = plt.subplots(1, 3, figsize=(13, 3.4), gridspec_kw={"width_ratios": [1, 1, 0.8]})
    ejes_imagen(axs[0], res.etapas["tophat"], "Top-hat blanco (Y − apertura(Y))", "gray")
    vis = res.imagen.copy()
    for f in res.lista_fuentes:
        c = (0, 230, 255) if f["tipo"] == "puntual" else (255, 120, 0)
        cv2.circle(vis, (int(f["centro"][0]), int(f["centro"][1])), 7, c, 2)
    ejes_imagen(axs[1], rgb(vis), "Puntuales (amarillo) y extensas (azul)")
    circ = [f["circularidad"] for f in res.lista_fuentes]
    axs[2].hist(circ, bins=np.linspace(0, 1, 21), color=GRIS, edgecolor="white")
    axs[2].axvline(0.55, color=AZUL, lw=2, label="Corte 0.55")
    axs[2].set_xlabel("Circularidad 4πA / P²")
    axs[2].set_ylabel("Número de regiones brillantes")
    axs[2].legend(frameon=False)
    fig.tight_layout()
    fig.savefig(OUT / "f07_fuentes.png", bbox_inches="tight")
    plt.close(fig)


# ------------------------------------------------------------------ f08 aciertos y fallos
def f08():
    filas = list(csv.DictReader(open(RESULTADOS / "e3_por_imagen_prueba.csv", encoding="utf-8")))
    filas = [f for f in filas if int(f["celdas_D_ref"]) > 0 and int(f["celdas_eval"]) >= 8]
    filas.sort(key=lambda f: float(f["exactitud"]))
    fallos, aciertos = filas[:3], filas[-3:]
    fig, axs = plt.subplots(2, 3, figsize=(13, 6))
    for r, grupo, nombre in ((0, aciertos, "Acierto"), (1, fallos, "Fallo")):
        for c, f in enumerate(grupo):
            res = analizar_id(f["id"])
            vis = rejilla(pipeline.superponer(res, numerar=False, contorno_roi=False), anot[f["id"]]["celdas"])
            ejes_imagen(axs[r, c], rgb(vis), f"{nombre}: {f['id']} · exactitud {float(f['exactitud']):.2f} · FP {f['FP']} / FN {f['FN']}")
    fig.text(0.5, -0.01, "Relleno magenta: predicción oscura. Recuadro magenta: celda de referencia oscura; recuadro cian: celda de referencia iluminada.",
             ha="center", fontsize=9, color="#444444")
    fig.tight_layout()
    fig.savefig(OUT / "f08_exito_fallo.png", bbox_inches="tight")
    plt.close(fig)
    return [f["id"] for f in aciertos], [f["id"] for f in fallos]


# ------------------------------------------------------------------ f09 exposición
def f09():
    fig, axs = plt.subplots(1, 3, figsize=(13, 3.5))
    a, b = analizar_id("n035"), analizar_id("n036")
    img = leer_imagen(DATASET / "imagenes" / "n035.jpg")
    oscura = cv2.LUT(img, np.clip([0.6 * i for i in range(256)], 0, 255).astype(np.uint8))
    c = pipeline.analizar(oscura, roi=mascara_celdas(anot["n035"]["celdas"], img.shape))
    ejes_imagen(axs[0], rgb(pipeline.superponer(a, numerar=False)), f"n035 · {a.indicadores['porcentaje_oscuro']} % oscuro")
    ejes_imagen(axs[1], rgb(pipeline.superponer(b, numerar=False)), f"n036 (misma calle, otra toma) · {b.indicadores['porcentaje_oscuro']} %")
    ejes_imagen(axs[2], rgb(pipeline.superponer(c, numerar=False)), f"n035 con brillo ×0.6 · {c.indicadores['porcentaje_oscuro']} %")
    fig.tight_layout()
    fig.savefig(OUT / "f09_exposicion.png", bbox_inches="tight")
    plt.close(fig)
    return {"n035": a.indicadores["porcentaje_oscuro"], "n036": b.indicadores["porcentaje_oscuro"],
            "n035_x0.6": c.indicadores["porcentaje_oscuro"]}


# ------------------------------------------------------------------ f10 reflectancia vs iluminación
def f10():
    """Modelo de formación I = E · R (iluminación por reflectancia). Reducir E a la mitad en una
    franja o reducir R a la mitad en la misma franja produce exactamente la misma imagen."""
    h, w = 240, 360
    yy, xx = np.mgrid[0:h, 0:w]
    E = 220 * np.exp(-((xx - 180) ** 2 + (yy - 40) ** 2) / (2 * 160 ** 2))     # cono de luz de una luminaria
    R = 0.55 + 0.08 * np.random.default_rng(0).standard_normal((h, w))          # asfalto con textura
    franja = (xx > 220) & (xx < 300)
    E_menos = E.copy(); E_menos[franja] *= 0.5
    R_oscuro = R.copy(); R_oscuro[franja] *= 0.5
    I1 = np.clip(E_menos * R, 0, 255).astype(np.uint8)
    I2 = np.clip(E * R_oscuro, 0, 255).astype(np.uint8)
    fig, axs = plt.subplots(1, 3, figsize=(12, 3.0))
    ejes_imagen(axs[0], I1, "Caso A: la luz se reduce 50 % en la franja", "gray")
    ejes_imagen(axs[1], I2, "Caso B: el pavimento refleja 50 % menos", "gray")
    ejes_imagen(axs[2], np.abs(I1.astype(int) - I2.astype(int)), f"|A − B| (máximo = {np.abs(I1.astype(int) - I2.astype(int)).max()})", "gray")
    fig.tight_layout()
    fig.savefig(OUT / "f10_reflectancia.png", bbox_inches="tight")
    plt.close(fig)


# ------------------------------------------------------------------ gráficas
def leer(nombre):
    return list(csv.DictReader(open(RESULTADOS / nombre, encoding="utf-8")))


def g01():
    filas = [f for f in leer("e1_ajuste.csv") if f["bloque"] == "A_umbral"]
    fijos = [(int(f["variante"].split("=")[1]), float(f["F1"])) for f in filas if f["variante"].startswith("fijo")]
    otsu = next(float(f["F1"]) for f in filas if f["variante"] == "otsu")
    kapur = next(float(f["F1"]) for f in filas if f["variante"] == "kapur")
    fig, ax = plt.subplots(figsize=(7, 3.4))
    ax.plot([t for t, _ in fijos], [v for _, v in fijos], color=AZUL, lw=2, marker="o", ms=5, label="Umbral fijo T")
    ax.axhline(otsu, color=NARANJA, ls="--", lw=2, label=f"Otsu por imagen ({otsu:.2f})")
    ax.axhline(kapur, color=TEXTO, ls=":", lw=2, label=f"Kapur por imagen ({kapur:.2f})")
    tb, fb = max(fijos, key=lambda x: x[1])
    ax.annotate(f"T = {tb}: F1 = {fb:.3f}", (tb, fb), xytext=(tb + 8, fb + 0.03), fontsize=9,
                arrowprops={"arrowstyle": "-", "color": "#666666"})
    ax.set_xlabel("Umbral fijo T sobre L (0-255)")
    ax.set_ylabel("F1 por celdas (desarrollo)")
    ax.set_ylim(0, 1)
    ax.grid(axis="y", color="#e6e6e6")
    ax.legend(frameon=False, fontsize=8, loc="lower right")
    fig.tight_layout()
    fig.savefig(OUT / "g01_umbral.png", bbox_inches="tight")
    plt.close(fig)


def g02():
    filas = leer("e3_comparacion_metodos.csv")
    metodos = list(dict.fromkeys(f["metodo"] for f in filas))
    corto = {m: m.split(":")[0].replace(" (cuencas con L media <= T)", "").replace("sigma 0", "σ = 0") for m in metodos}
    corto[metodos[0]] = "Método final"
    prueba = {f["metodo"]: float(f["F1"]) for f in filas if f["conjunto"] == "prueba"}
    orden = sorted(metodos, key=lambda m: prueba[m])
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    y = np.arange(len(orden))
    cols = [AZUL if m == metodos[0] else GRIS for m in orden]
    ax.barh(y, [prueba[m] for m in orden], color=cols, height=0.6)
    for k, m in enumerate(orden):
        ax.text(prueba[m] + 0.01, k, f"{prueba[m]:.3f}", va="center", fontsize=8, color=TEXTO)
    ax.set_yticks(y, [corto[m] for m in orden], fontsize=9)
    ax.set_xlim(0, 1)
    ax.set_xlabel("F1 por celdas en el conjunto de prueba (52 imágenes)")
    ax.grid(axis="x", color="#e6e6e6")
    fig.tight_layout()
    fig.savefig(OUT / "g02_metodos.png", bbox_inches="tight")
    plt.close(fig)


def g03():
    filas = leer("e4_robustez.csv")[1:]
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    y = np.arange(len(filas))
    vals = [float(f["IoU_vs_original"]) for f in filas]
    cols = [NARANJA if ("brillo" in f["degradacion"] or "gamma" in f["degradacion"] or "contraste" in f["degradacion"]) else AZUL for f in filas]
    ax.barh(y, vals, color=cols, height=0.6)
    for k, v in enumerate(vals):
        ax.text(v + 0.01, k, f"{v:.2f}", va="center", fontsize=8, color=TEXTO)
    ax.set_yticks(y, [f["degradacion"].replace("sigma=", "σ = ").replace(" x", " ×") for f in filas], fontsize=8.5)
    ax.invert_yaxis()
    ax.set_xlim(0, 1.1)
    ax.set_xlabel("IoU entre la máscara original y la degradada (prueba)")
    ax.grid(axis="x", color="#e6e6e6")
    ax.text(0.02, -0.22, "Azul: ruido, compresión, desenfoque y resolución. Naranja: cambios de exposición y tono.",
            transform=ax.transAxes, fontsize=8, color="#444444")
    fig.tight_layout()
    fig.savefig(OUT / "g03_robustez.png", bbox_inches="tight")
    plt.close(fig)


def g04():
    filas = [f for f in leer("e3_por_condicion_prueba.csv") if int(f["celdas_D"]) >= 5]
    filas.sort(key=lambda f: float(f["F1"]))
    fig, ax = plt.subplots(figsize=(7.5, 3.8))
    y = np.arange(len(filas))
    ax.barh(y, [float(f["F1"]) for f in filas], color=AZUL, height=0.6)
    for k, f in enumerate(filas):
        ax.text(float(f["F1"]) + 0.01, k, f"{float(f['F1']):.2f}  ({f['imagenes']} img., {f['celdas_D']} celdas D)",
                va="center", fontsize=8, color=TEXTO)
    ax.set_yticks(y, [f["condicion"] for f in filas], fontsize=8.5)
    ax.set_xlim(0, 1.35)
    ax.set_xlabel("F1 por celdas (prueba); solo condiciones con ≥ 5 celdas oscuras de referencia")
    ax.grid(axis="x", color="#e6e6e6")
    fig.tight_layout()
    fig.savefig(OUT / "g04_condiciones.png", bbox_inches="tight")
    plt.close(fig)


def f00():
    """Diagrama del pipeline en dos filas (legible a ancho de página)."""
    pasos = [("1. Fotografía", "redimensionar a 960 px"), ("2. Luminancia Y", "operación punto a punto"),
             ("3. Mediana 5×5", "filtrado espacial"), ("4. Fuentes de luz", "top-hat + componentes\n+ circularidad"),
             ("5. Iluminación L", "paso bajo gaussiano\nen Fourier (σ = 4 px)"), ("6. Umbral", "L ≤ 45 dentro de la ROI"),
             ("7. Morfología", "apertura 5 + cierre 11"), ("8. Zonas oscuras", "componentes conexas\n+ indicadores")]
    fig, ax = plt.subplots(figsize=(10, 4.3))
    ax.axis("off")
    w, h, gap = 2.1, 1.0, 0.5
    pos = [(k * (w + gap), 2.0) for k in range(4)] + [(k * (w + gap), 0.0) for k in range(4)]
    for k, ((t, s), (x, y)) in enumerate(zip(pasos, pos)):
        fuente = k == 3
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.1",
                                    fc="#fff1e8" if fuente else "#eaf2fc", ec=NARANJA if fuente else AZUL, lw=1.6))
        ax.text(x + w / 2, y + 0.68, t, ha="center", va="center", fontsize=11.5, weight="bold", color=TEXTO)
        ax.text(x + w / 2, y + 0.32, s, ha="center", va="center", fontsize=9.5, color="#444444")
    flecha = {"arrowstyle": "->", "color": "#666666", "lw": 1.6}
    for k in (0, 1, 2, 4, 5, 6):
        x, y = pos[k]
        ax.annotate("", (x + w + gap - 0.03, y + h / 2), (x + w + 0.03, y + h / 2), arrowprops=flecha)
    # de la fila superior (fuentes de luz) a la inferior (iluminación L)
    x3, y3 = pos[3]; x4, y4 = pos[4]
    ax.plot([x3 + w / 2, x3 + w / 2], [y3 - 0.03, 1.5], color=NARANJA, lw=1.6)
    ax.plot([x3 + w / 2, x4 + w / 2], [1.5, 1.5], color=NARANJA, lw=1.6)
    ax.annotate("", (x4 + w / 2, y4 + h + 0.03), (x4 + w / 2, 1.5),
                arrowprops={"arrowstyle": "->", "color": NARANJA, "lw": 1.6})
    ax.text((x3 + x4 + w) / 2, 1.62, "Y filtrada + máscara de exclusión (luminarias, faros, reflejos)",
            ha="center", va="bottom", fontsize=9.5, color=NARANJA)
    ax.set_xlim(-0.1, 4 * (w + gap) - gap + 0.1)
    ax.set_ylim(-0.1, 3.1)
    fig.savefig(OUT / "f00_diagrama.png", bbox_inches="tight")
    plt.close(fig)


if __name__ == "__main__":
    datos = {}
    f00(); f01()
    r = f02(); datos["etapas_n002"] = r.indicadores
    f03(); f04()
    datos["fourier"] = f05()
    f06(); f07()
    datos["aciertos"], datos["fallos"] = f08()
    datos["exposicion"] = f09()
    f10(); g01(); g02(); g03(); g04()
    json.dump(datos, open(RESULTADOS / "e5_datos_figuras.json", "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    print(json.dumps(datos, indent=1, ensure_ascii=False))
