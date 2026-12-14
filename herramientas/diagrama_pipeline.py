"""Diagrama del pipeline tal como lo ejecuta pipeline.analizar() (app/iluminacion/pipeline.py)."""
import sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

plt.rcParams["font.family"] = "Arial"
C = {"prep": ("#EEF3F8", "#3E5C76"), "luz": ("#F7F1E8", "#9A6534"), "seg": ("#F1EEF4", "#6B5179"),
     "res": ("#EEF4EE", "#4E6E4E"), "io": ("#2B2B2B", "#2B2B2B"), "v3": ("#FFFFFF", "#8C8C8C")}
cajas = [  # (etiqueta, título, detalle, líneas, tipo)
    ("ENTRADA", "Foto nocturna", "JPG o PNG\n+ zona de análisis", "", "io"),
    ("ETAPA 1", "Resolución", "lado mayor = 960 px\ncv2.resize (INTER_AREA)", "redimensionar · 104–110", "prep"),
    ("ETAPA 2", "Zona de análisis", "horizonte 0.45, polígono\no celdas (ROI)", "analizar · 322–328", "prep"),
    ("ETAPA 3", "Luminancia Y", "Y = 0.299R + 0.587G\n+ 0.114B", "luminancia · 113–116", "prep"),
    ("ETAPA 4", "Mediana 5 × 5", "quita ruido impulsivo\ny de compresión", "filtrar · 206–213", "prep"),
    ("ETAPA 5", "Fuentes de luz", "saturación + top-hat;\ncomponentes; dilatación", "detectar_fuentes · 140–164", "luz"),
    ("ETAPA 6", "Iluminación L", "paso bajo gaussiano en\nFourier, σ = 4, sobre W", "iluminacion_aparente · 180–190", "luz"),
    ("ETAPA 7", "Umbral", "oscuro si L ≤ T\nT = 45 (fijo)", "segmentar · 296–312", "seg"),
    ("ETAPA 8", "Morfología y zonas", "apertura 5, cierre 11,\náreas < 0.3 % fuera", "limpiar_mascara · 231–242", "seg"),
    ("ETAPA 9", "Descriptores", "área, % ROI, L media,\ncentro; % oscuro y categoría", "describir_zonas · 245–261", "res"),
    ("SALIDA", "Resultado", "máscara magenta,\nzonas numeradas, JSON", "superponer · 417–436", "io"),
]
W, H, GX, GY = 4.0, 2.45, 0.75, 1.35
pos = []
for i in range(len(cajas)):
    fila, col = divmod(i, 4)
    if fila == 1:
        col = 3 - col
    pos.append((col * (W + GX), -fila * (H + GY)))
fig, ax = plt.subplots(figsize=(20.5, 12.8), dpi=100)
for (x, y), (et, tit, det, lin, tipo) in zip(pos, cajas):
    fondo, borde = C[tipo]
    txt = "white" if tipo == "io" else borde
    ax.add_patch(FancyBboxPatch((x, y), W, H, boxstyle="round,pad=0,rounding_size=0.16", fc=fondo, ec=borde, lw=2.6))
    ax.text(x + 0.2, y + H - 0.3, et, fontsize=13, weight="bold", color=txt, va="center")
    ax.text(x + W / 2, y + H * 0.63, tit, fontsize=19, weight="bold", color=txt, ha="center", va="center")
    ax.text(x + W / 2, y + H * 0.33, det, fontsize=13.5, color=txt, ha="center", va="center", linespacing=1.2)
    if lin:
        ax.text(x + W / 2, y + 0.2, lin, fontsize=11.5, color=txt, ha="center", va="center", family="Consolas", alpha=0.85)
for i in range(len(cajas) - 1):
    (x0, y0), (x1, y1) = pos[i], pos[i + 1]
    if y0 == y1:
        a, b = ((x0 + W, y0 + H / 2), (x1, y1 + H / 2)) if x1 > x0 else ((x0, y0 + H / 2), (x1 + W, y1 + H / 2))
    else:
        a, b = (x0 + W / 2, y0), (x1 + W / 2, y1 + H)
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=24, lw=2.6, color="#3A3A3A", shrinkA=2, shrinkB=2))
# rama de exclusión: fuentes -> W
(xf, yf), (xl, yl) = pos[5], pos[6]
ax.text((xf + xl + W) / 2, yf - 0.32, "W = ROI sin fuentes dilatadas (línea 340)", fontsize=12.5, color="#9A6534", ha="center", style="italic")
# ajustes v3 desactivados
x3, y3 = pos[10][0] + W + GX, pos[10][1]
ax.add_patch(FancyBboxPatch((x3, y3), W, H, boxstyle="round,pad=0,rounding_size=0.16", fc="white", ec="#8C8C8C", lw=2, ls="--"))
ax.text(x3 + 0.2, y3 + H - 0.3, "v3_Calibrada", fontsize=13, weight="bold", color="#6E6E6E", va="center")
ax.text(x3 + W / 2, y3 + H * 0.45,
        "Ajustes en el código,\ndesactivados tras E6:\nP2 reflejos (269–281)\nP1 exposición (284–293)\numbral híbrido (304–311)",
        fontsize=12.5, color="#555555", ha="center", va="center", linespacing=1.25)
ley = [("prep", "Preparación"), ("luz", "Luz y fuentes"), ("seg", "Segmentación"), ("res", "Descripción")]
for k, (cat, txt) in enumerate(ley):
    lx = k * 4.3
    ax.add_patch(FancyBboxPatch((lx, H + 0.5), 0.46, 0.4, boxstyle="square,pad=0", fc=C[cat][0], ec=C[cat][1], lw=2))
    ax.text(lx + 0.65, H + 0.7, txt, fontsize=15, va="center")
ax.text(0, -2 * (H + GY) - 0.45, "Debajo de cada etapa: función de app/iluminacion/pipeline.py y sus líneas. Orden de ejecución: analizar(), líneas 316–379.", fontsize=13, va="center", color="#6E6E6E")
ax.set_xlim(-0.2, 4 * W + 3 * GX + 0.2)
ax.set_ylim(-2 * (H + GY) - 0.8, H + 1.1)
ax.set_aspect("equal")
ax.axis("off")
plt.savefig(sys.argv[1] if len(sys.argv) > 1 else "diagrama_pipeline.png", bbox_inches="tight", facecolor="white")
print("ok")
