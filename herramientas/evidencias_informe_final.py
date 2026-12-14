"""Evidencias reales para el informe técnico final: corre el pipeline del repositorio (sin modificarlo)
sobre fotografías del conjunto y guarda las entradas y salidas de cada etapa, tablas de descriptores
y los paneles de fallos. Uso: python evidencias.py <repo> <salida>"""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

REPO, OUT = Path(sys.argv[1]), Path(sys.argv[2])
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(REPO / "app"))
sys.path.insert(0, str(REPO / "experimentos"))
from iluminacion import pipeline  # noqa: E402
import comun  # noqa: E402

plt.rcParams.update({"font.family": "Arial", "font.size": 12, "axes.titlesize": 13})
anot = comun.cargar_anotaciones()
datos = {}


def rgb(im):
    return cv2.cvtColor(im, cv2.COLOR_BGR2RGB) if im.ndim == 3 else im


def panel(nombre, imgs, titulos, ancho=6.6, alto=None, cmaps=None):
    n = len(imgs)
    h0, w0 = imgs[0].shape[:2]
    alto = alto or ancho / n * h0 / w0 + 0.45
    fig, axs = plt.subplots(1, n, figsize=(ancho * 2, alto * 2), dpi=110)
    axs = np.atleast_1d(axs)
    for k, (ax, im, tt) in enumerate(zip(axs, imgs, titulos)):
        cm = (cmaps[k] if cmaps else None) or ("gray" if im.ndim == 2 else None)
        ax.imshow(rgb(im) if im.ndim == 3 else im, cmap=cm, vmin=0 if im.ndim == 2 else None,
                  vmax=255 if (im.ndim == 2 and im.dtype == np.uint8) else None)
        ax.set_title(tt, fontsize=15)
        ax.axis("off")
    plt.tight_layout(pad=0.6)
    plt.savefig(OUT / nombre, facecolor="white", bbox_inches="tight", pad_inches=0.04)
    plt.close(fig)


# ===================================================================== recorrido completo (n002)
NID = "n002"
img0 = comun.leer_imagen(REPO / "dataset" / "imagenes" / f"{NID}.jpg")
res = pipeline.analizar(img0)                       # misma llamada que la interfaz con ROI por horizonte
p = res.parametros
datos["recorrido"] = {"id": NID, "tam_original": list(img0.shape[:2]), "tam_procesado": list(res.imagen.shape[:2]),
                      "indicadores": res.indicadores, "zonas": res.zonas, "fuentes": res.lista_fuentes}

# etapa 1-2: tamaño y zona de análisis
roi_vis = res.imagen.copy()
roi_vis[~res.roi] = (roi_vis[~res.roi] * 0.3).astype(np.uint8)
cs, _ = cv2.findContours(res.roi.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
cv2.drawContours(roi_vis, cs, -1, (0, 220, 255), 3)
panel("e12_tamano_roi.png", [img0, res.imagen, roi_vis],
      [f"Entrada: {img0.shape[1]} × {img0.shape[0]} px", f"Etapa 1: {res.imagen.shape[1]} × {res.imagen.shape[0]} px",
       "Etapa 2: zona de análisis (horizonte 0.45)"])
# etapa 3: luminancia
panel("e3_luminancia.png", [res.imagen, res.y], ["Entrada: imagen BGR", "Salida: luminancia Y (uint8)"], ancho=5.6)
# etapa 4: mediana, recorte ampliado para que se vea el efecto
h, w = res.y.shape
y0, x0, ch, cw = int(0.62 * h), int(0.30 * w), 120, 180
rec = lambda a: cv2.resize(a[y0:y0 + ch, x0:x0 + cw], (cw * 3, ch * 3), interpolation=cv2.INTER_NEAREST)
dif = cv2.absdiff(res.y, res.y_filtrada)
datos["mediana"] = {"dif_media": round(float(dif[res.roi].mean()), 2), "dif_p99": float(np.percentile(dif[res.roi], 99)),
                    "recorte": [x0, y0, cw, ch]}
panel("e4_mediana.png", [rec(res.y), rec(res.y_filtrada), rec(np.clip(dif * 8, 0, 255).astype(np.uint8))],
      ["Entrada: Y (recorte ×3)", "Salida: mediana 5 × 5", "|Y − mediana| × 8"])
# etapa 5: fuentes
th = res.etapas["tophat"]
fu = res.imagen.copy()
fu[res.exclusion] = (fu[res.exclusion] * 0.5 + np.array([0, 200, 255]) * 0.5).astype(np.uint8)
cf, _ = cv2.findContours(res.fuentes.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
cv2.drawContours(fu, cf, -1, (0, 0, 255), 2)
panel("e5_fuentes.png", [res.y_filtrada, np.clip(th * 2, 0, 255).astype(np.uint8), fu],
      ["Entrada: Y filtrada", "Top-hat blanco (elipse 31 px, ×2)", "Fuentes (rojo) y exclusión dilatada"])
# etapa 6: iluminación aparente y Fourier
yf = res.y_filtrada.astype(np.float32)
F = np.fft.fftshift(np.fft.fft2(yf))
espectro = np.log1p(np.abs(F))
espectro = (255 * espectro / espectro.max()).astype(np.uint8)
u = np.fft.fftshift(np.fft.fftfreq(yf.shape[1]))[None, :]
v = np.fft.fftshift(np.fft.fftfreq(yf.shape[0]))[:, None]
Hm = (255 * np.exp(-2 * (np.pi * p["sigma_iluminacion"]) ** 2 * (u ** 2 + v ** 2))).astype(np.uint8)
L = res.iluminacion
Lv = np.nan_to_num(L, nan=0).clip(0, 255).astype(np.uint8)
gauss = cv2.GaussianBlur(yf, (0, 0), p["sigma_iluminacion"], borderType=cv2.BORDER_REFLECT)
four = pipeline.filtro_gaussiano_fourier(yf, p["sigma_iluminacion"])
datos["fourier"] = {"dif_max_fourier_vs_gauss": round(float(np.abs(four - gauss).max()), 4)}
W = res.etapas["valida"].astype(np.uint8) * 255
panel("e6_fourier.png", [espectro, Hm, W],
      ["log(1 + |F{Y filtrada}|)", "H(u,v), σ = 4 px", "W: zona válida (ROI sin fuentes)"])
panel("e6_iluminacion.png", [res.y_filtrada, pipeline.mapa_iluminacion(res)],
      ["Entrada: Y filtrada", "Salida: L (fuera de W en gris)"], ancho=5.6)
# etapa 7: umbral
panel("e7_umbral.png", [pipeline.mapa_iluminacion(res), (res.mascara_umbral * 255).astype(np.uint8)],
      ["Entrada: L", f"Salida: L ≤ {res.umbral} (antes de morfología)"], ancho=5.6)
# etapa 8: morfología y zonas
panel("e8_morfologia.png", [(res.mascara_umbral * 255).astype(np.uint8), (res.mascara_oscura * 255).astype(np.uint8),
                            pipeline.superponer(res)],
      ["Entrada: máscara del umbral", "Apertura 5, cierre 11, área ≥ 0.3 %", "Salida: zonas numeradas"])
n_antes = cv2.connectedComponents(res.mascara_umbral.astype(np.uint8))[0] - 1
datos["morfologia"] = {"componentes_antes": int(n_antes), "zonas_despues": len(res.zonas),
                       "px_antes": int(res.mascara_umbral.sum()), "px_despues": int(res.mascara_oscura.sum())}
# histograma de L con el umbral
vals = np.round(L[res.etapas["valida"] & ~np.isnan(L)]).astype(int)
fig, ax = plt.subplots(figsize=(7.5, 3.0), dpi=130)
ax.hist(vals, bins=np.arange(0, 257, 4), color="#7a7a7a")
ax.axvline(res.umbral, color="#b0006a", lw=2, label=f"T = {res.umbral}")
from iluminacion import umbrales  # noqa: E402
to, tk = umbrales.otsu(vals), umbrales.kapur(vals)
ax.axvline(to, color="#1f4e79", ls="--", lw=1.5, label=f"Otsu = {to}")
ax.axvline(tk, color="#c55a11", ls=":", lw=1.8, label=f"Kapur = {tk}")
ax.set_xlabel("L (nivel de gris)"); ax.set_ylabel("píxeles"); ax.legend(frameon=False)
ax.spines[["top", "right"]].set_visible(False)
plt.tight_layout(); plt.savefig(OUT / "e7_histograma.png", facecolor="white", bbox_inches="tight"); plt.close(fig)
datos["umbrales_n002"] = {"otsu": to, "kapur": tk}

# ============================================================= fuentes en una escena con más luces
NF = "n029"
imf = comun.leer_imagen(REPO / "dataset" / "imagenes" / f"{NF}.jpg")
rf = pipeline.analizar(imf)
fv = rf.imagen.copy()
for k, f in enumerate(rf.lista_fuentes):
    pass
cf, _ = cv2.findContours(rf.fuentes.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
cv2.drawContours(fv, cf, -1, (0, 0, 255), 2)
top = sorted(rf.lista_fuentes, key=lambda f: -f["area_px"])[:6]
for k, f in enumerate(top, 1):
    x, y = int(f["centro"][0]), int(f["centro"][1])
    cv2.putText(fv, str(k), (x + 8, y - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 0), 5)
    cv2.putText(fv, str(k), (x + 8, y - 8), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (255, 255, 255), 2)
panel("e5_fuentes_n029.png", [rf.imagen, np.clip(rf.etapas["tophat"] * 2, 0, 255).astype(np.uint8), fv],
      [f"Entrada ({NF})", "Top-hat blanco (×2)", "Componentes etiquetadas"])
datos["fuentes_n029"] = {"total": len(rf.lista_fuentes), "puntuales": rf.indicadores["fuentes_puntuales"], "top": top}

# ============================================================= cambio en v2: fuentes sobre Y vs Y filtrada
rng = np.random.default_rng(11)
def sal_pimienta(im):
    o = im.copy(); m = rng.random(im.shape[:2]); o[m < 0.01] = 0; o[m > 0.99] = 255; return o
ys = pipeline.luminancia(pipeline.redimensionar(sal_pimienta(imf), 960))
pp = {**pipeline.PARAMETROS}
m_sin, _, l_sin, _ = pipeline.detectar_fuentes(ys, pp)                         # forma inicial: sobre Y
m_con, _, l_con, _ = pipeline.detectar_fuentes(pipeline.filtrar(ys, "mediana", 5), pp)   # forma final: sobre Y filtrada
datos["cambio_fuentes"] = {"sobre_Y": len(l_sin), "sobre_Y_filtrada": len(l_con), "original_sin_ruido": len(rf.lista_fuentes)}
def marca(m):
    o = cv2.cvtColor(ys, cv2.COLOR_GRAY2BGR); c, _ = cv2.findContours(m.astype(np.uint8), cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    cv2.drawContours(o, c, -1, (0, 0, 255), 2); return o
panel("d1_fuentes_ruido.png", [marca(m_sin), marca(m_con)],
      [f"Detección sobre Y: {len(l_sin)} fuentes", f"Detección sobre Y filtrada: {len(l_con)} fuentes"], ancho=6.0)

# ============================================================= casos de la auditoría
def celdas_vis(base, celdas, pred=None):
    o = base.copy(); hh, ww = o.shape[:2]; capa = o.copy()
    k = 0
    for r in range(comun.FILAS):
        for c in range(comun.COLS):
            y1, y2 = round(r * hh / comun.FILAS), round((r + 1) * hh / comun.FILAS)
            x1, x2 = round(c * ww / comun.COLS), round((c + 1) * ww / comun.COLS)
            e = celdas[r, c]
            if pred is None:
                col = {"D": (255, 0, 255), "I": (80, 200, 80)}.get(e)
            else:
                if e not in ("D", "I"):
                    col = None
                else:
                    rf_, pf = e == "D", pred[k]; k += 1
                    col = (255, 0, 255) if rf_ and pf else (0, 0, 255) if pf and not rf_ else (255, 160, 0) if rf_ and not pf else None
            if col:
                cv2.rectangle(capa, (x1, y1), (x2, y2), col, -1)
            cv2.rectangle(o, (x1, y1), (x2, y2), (230, 230, 230), 1)
    return cv2.addWeighted(capa, 0.45, o, 0.55, 0)


for nid, tipo in (("n026", "falso positivo"), ("n014", "falso negativo")):
    im = comun.leer_imagen(REPO / "dataset" / "imagenes" / f"{nid}.jpg")
    a = anot[nid]
    roi = comun.mascara_celdas(a["celdas"], im.shape)
    r = pipeline.analizar(im, roi=roi)
    celdas_roi = comun.mascara_celdas(a["celdas"], r.imagen.shape)
    ref, pred = comun.prediccion_celdas(r.mascara_oscura, r.etapas["valida"] | (celdas_roi & ~r.roi), a["celdas"])
    m = comun.metricas(ref, pred)
    panel(f"f_{nid}.png", [r.imagen, pipeline.superponer(r, numerar=False), celdas_vis(r.imagen, a["celdas"]),
                           celdas_vis(r.imagen, a["celdas"], pred)],
          ["Entrada", "Salida del programa", "Esperado (referencia D/I)", "Celdas: VP, FP (rojo), FN (azul)"], ancho=7.4)
    Lr = r.iluminacion
    datos[nid] = {"metricas": {k: m[k] for k in ("TP", "FP", "FN", "TN", "F1", "kappa")}, "ind": r.indicadores,
                  "ref_pct_D": round(100 * (a["celdas"] == "D").sum() / max(((a["celdas"] == "D") | (a["celdas"] == "I")).sum(), 1), 1),
                  "categoria_ref": a["categoria"], "L_media_valida": round(float(np.nanmean(Lr[r.etapas["valida"]])), 1),
                  "excluido_pct_roi": round(100 * float((r.exclusion & r.roi).sum()) / max(int(r.roi.sum()), 1), 1)}
    # comparación v2 contra el ajuste de la v3 que ataca ese fallo (diagnóstico, ajustes apagados en la v3)
    aj = {"n026": ({"reflejos_suelo": "evidencia"}, "P2: reflejos como luz"),
          "n014": ({"normalizar_exposicion": True, "nivel_referencia": 75.0, "ganancia_min": 0.5, "ganancia_max": 1.0},
                   "P1: normalización (R = 75)")}[nid]
    r3 = pipeline.analizar(im, roi=roi, **aj[0])
    ref3, pred3 = comun.prediccion_celdas(r3.mascara_oscura, r3.etapas["valida"] | (celdas_roi & ~r3.roi), a["celdas"])
    m3 = comun.metricas(ref3, pred3)
    panel(f"d2_{nid}.png", [pipeline.superponer(r, numerar=False), pipeline.superponer(r3, numerar=False)],
          [f"v2 / v3_Calibrada: {r.indicadores['porcentaje_oscuro']} % oscuro, FP {m['FP']}, FN {m['FN']}",
           f"{aj[1]}: {r3.indicadores['porcentaje_oscuro']} % oscuro, FP {m3['FP']}, FN {m3['FN']}"], ancho=6.4)
    datos[nid]["ajuste"] = {"nombre": aj[1], "metricas": {k: m3[k] for k in ("TP", "FP", "FN", "TN")},
                            "porcentaje_oscuro": r3.indicadores["porcentaje_oscuro"], "fuentes_luz": r3.indicadores["fuentes_luz"],
                            "ganancia": r3.indicadores["ganancia_exposicion"]}


# ============================================================= ejemplo de morfología con efecto visible
mejor = None
for nid in sorted(anot):
    imm = comun.leer_imagen(REPO / "dataset" / "imagenes" / f"{nid}.jpg")
    if imm is None:
        continue
    rr = pipeline.analizar(imm)
    a0 = cv2.connectedComponents(rr.mascara_umbral.astype(np.uint8))[0] - 1
    if mejor is None or a0 - len(rr.zonas) > mejor[0]:
        mejor = (a0 - len(rr.zonas), nid, a0, len(rr.zonas), int(rr.mascara_umbral.sum()), int(rr.mascara_oscura.sum()))
datos["morfologia_mejor"] = mejor
nid = mejor[1]
rr = pipeline.analizar(comun.leer_imagen(REPO / "dataset" / "imagenes" / f"{nid}.jpg"))
panel("e8_morfologia_b.png", [(rr.mascara_umbral * 255).astype(np.uint8), (rr.mascara_oscura * 255).astype(np.uint8), pipeline.superponer(rr)],
      [f"{nid}: L ≤ T, {mejor[2]} componentes", f"Tras morfología: {mejor[3]} zonas", "Salida: zonas numeradas"])
datos["morfologia_b_zonas"] = rr.zonas[:6]
datos["morfologia_b_ind"] = rr.indicadores

# ============================================================= conjunto de datos
cat = list(csv.DictReader(open(REPO / "dataset" / "catalogo.csv", encoding="utf-8")))
etq = Counter(t for r in cat for t in r["etiquetas"].split())
datos["dataset"] = {"n": len(cat), "licencias": Counter(r["licencia"] for r in cat),
                    "particion": Counter(r["particion"] for r in cat),
                    "categorias": Counter((r["particion"], r["categoria_referencia"]) for r in cat).most_common(),
                    "anchos": [min(int(r["ancho"]) for r in cat), max(int(r["ancho"]) for r in cat)],
                    "altos": [min(int(r["alto"]) for r in cat), max(int(r["alto"]) for r in cat)],
                    "autores": len({r["autor"] for r in cat}), "etiquetas": etq.most_common(30),
                    "celdas": {k: int(sum((a["celdas"] == k).sum() for a in anot.values())) for k in "DIX"}}
creditos = {r["id"]: (r["autor"], r["licencia"], r["titulo_commons"]) for r in cat}
datos["creditos"] = {k: creditos[k] for k in ("n002", "n029", "n026", "n014", mejor[1])}
json.dump(datos, open(OUT / "datos.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
print(json.dumps({k: datos[k] for k in ("mediana", "fourier", "morfologia", "cambio_fuentes", "umbrales_n002")}, ensure_ascii=False))
print(json.dumps(datos["recorrido"]["indicadores"], ensure_ascii=False))
print("zonas", datos["recorrido"]["zonas"][:6]); print("fuentes", len(datos["recorrido"]["fuentes"]), datos["recorrido"]["fuentes"][:6])
for k in ("n026", "n014"): print(k, json.dumps(datos[k], ensure_ascii=False, default=str))
print(json.dumps(datos["dataset"], ensure_ascii=False, default=str)[:1500])
print(datos["fuentes_n029"]["total"], datos["fuentes_n029"]["puntuales"]); print("MORF", mejor, datos["morfologia_b_zonas"]); print(datos["creditos"])
