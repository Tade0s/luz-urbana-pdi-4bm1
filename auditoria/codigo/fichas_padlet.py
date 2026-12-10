"""Arma las fichas técnicas (PNG) para Padlet a partir de las evidencias que genera auditar.py.
Uso: python fichas_padlet.py <carpeta_evidencias> <carpeta_padlet>"""
import json
import sys
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

EV = Path(sys.argv[1]); OUT = Path(sys.argv[2]); OUT.mkdir(parents=True, exist_ok=True)
R = json.loads((EV / "resultados_auditoria.json").read_text(encoding="utf-8"))
F, FB = "C:/Windows/Fonts/arial.ttf", "C:/Windows/Fonts/arialbd.ttf"
W, M = 1600, 70
NEGRO, GRIS, CLARO, ROJO = "#111111", "#6E6E6E", "#DDDDDD", "#D32F2F"


def f(t, b=False):
    return ImageFont.truetype(FB if b else F, t)


class Lienzo:
    def __init__(self):
        self.im = Image.new("RGB", (W, 4000), "white"); self.d = ImageDraw.Draw(self.im); self.y = M

    def texto(self, s, t=30, b=False, color=NEGRO, ancho=None, sep=10, x=M):
        ancho = ancho or (W - x - M)
        fuente = f(t, b)
        prom = fuente.getlength("abcdefghijklmnopqrstuvwxyz") / 26
        for linea in textwrap.wrap(s, int(ancho / prom)):
            self.d.text((x, self.y), linea, font=fuente, fill=color); self.y += t + sep
        self.y += 4

    def regla(self, grosor=2, color=CLARO, esp=24):
        self.d.line((M, self.y, W - M, self.y), fill=color, width=grosor); self.y += esp

    def par(self, etq, val, t=28):
        self.d.text((M, self.y), etq, font=f(t, True), fill=GRIS)
        y0 = self.y
        self.texto(val, t, x=M + 420, sep=6)
        self.y = max(self.y, y0 + t + 14)

    def imagenes(self, rutas, titulos, cols=2, ancho=None):
        cw = ancho or (W - 2 * M - (cols - 1) * 30) // cols
        for k in range(0, len(rutas), cols):
            hmax = 0
            for j, (ruta, tit) in enumerate(zip(rutas[k:k + cols], titulos[k:k + cols])):
                im = Image.open(ruta).convert("RGB"); im = im.resize((cw, int(im.height * cw / im.width)))
                x = M + j * (cw + 30)
                self.d.text((x, self.y), tit, font=f(24, True), fill=GRIS)
                self.im.paste(im, (x, self.y + 36))
                self.d.rectangle((x, self.y + 36, x + cw - 1, self.y + 36 + im.height - 1), outline=CLARO)
                hmax = max(hmax, im.height + 36)
            self.y += hmax + 26

    def guardar(self, ruta):
        self.d.text((M, self.y + 10), "Equipo 6 · Luz Urbana · PDI 4BM1 · Auditoría de falsos positivos", font=f(22), fill=GRIS)
        self.im.crop((0, 0, W, self.y + 60)).save(ruta, optimize=True)


TEXTOS = {
    "n026": {
        "titulo": "Ficha técnica 1 · Falso positivo",
        "tipo": "Falso positivo (marca oscuro un suelo que sí está iluminado)",
        "sintoma": "El programa confunde el asfalto mojado, que se ve casi negro entre los reflejos, con suelo sin alumbrado, "
                   "y además borra los reflejos de los charcos como si fueran lámparas. Marca 65.7 % del suelo como oscuro cuando "
                   "la referencia da cerca de 25 %: infla el área oscura en 40.7 puntos y sube la categoría de 2 (parcial) a 3 (deficiente).",
        "datos": [
            "7 de 12 celdas iluminadas quedaron como oscuras (E1, E2, E3, E5, F1, F5, F8): precisión 0.36, especificidad 0.42.",
            "Etapa 5: 52 de las 187 «fuentes de luz» están en el suelo (son reflejos) y se excluye 16.9 % del suelo.",
            "Etapa 6: sin los reflejos, la L de las celdas falsas baja de Y = 44.0 a L = 33.9; en 4 de las 7 la foto supera T = 45 pero L no.",
            "Etapa 7: las celdas falsas (L = 33.9) quedan igual de oscuras que las verdaderas (L = 33.7): con un umbral fijo no se separan.",
        ],
        "debio": "Solo la orilla izquierda oscura (celdas E4, F2, F3, F4), cerca de 25 % del suelo, categoría 2 «parcial».",
    },
    "n014": {
        "titulo": "Ficha técnica 2 · Falso negativo",
        "tipo": "Falso negativo (no detecta un suelo que se ve oscuro)",
        "sintoma": "La foto quedó expuesta clara: el paseo del primer plano, que es la parte oscura de la escena, queda con L ≈ 64, "
                   "arriba del umbral fijo T = 45. El programa marca 16.0 % del suelo como oscuro cuando la referencia da cerca de 79 %: "
                   "lo subestima en 62.6 puntos y baja la categoría de 3 (deficiente) a 2 (parcial).",
        "datos": [
            "11 de 11 celdas oscuras quedaron como iluminadas (E6–E8 y F1–F8): F1 = 0 y kappa = 0 en esta foto.",
            "Etapa 7: la L de esas celdas va de 44.8 a 83.1 (media 63.7); la del suelo iluminado es 95.2. Son 0.67 veces el nivel iluminado.",
            "Solo E8 toca el umbral (L = 44.8), pero solo 47.5 % de la celda pasa y la regla pide 50 %.",
            "No es ruido: la diferencia media entre Y y su mediana es 3.1 (en n026 es 8.2). El vector sale con 6 zonas sueltas en vez de una grande.",
        ],
        "debio": "Todo el primer plano del paseo (filas E y F) como una zona oscura grande, cerca de 79 % del suelo, categoría 3 «deficiente».",
    },
}


for nid, t in TEXTOS.items():
    c = R["casos"][nid]; base = c["archivo_base"]; ind = c["indicadores"]
    L = Lienzo()
    L.texto(t["titulo"], 54, True); L.y += 6
    L.texto(t["tipo"], 30, color=GRIS); L.regla(4, NEGRO, 30)
    L.par("Equipo", "Equipo 6 · Luz Urbana")
    L.par("Versión del pipeline", "v2 (programa final; parámetros sin cambios: mediana 5×5, σ = 4, T = 45)")
    L.par("Imagen", f"{base}.png  ←  dataset/imagenes/{nid}.jpg (fotos de prueba)")
    L.regla()
    L.imagenes([EV / f"{base}_1_Original.png", EV / f"{base}_2_Intermedia_Yfiltrada.png",
                EV / f"{base}_3_Mascara.png", EV / f"{base}_4_Error_en_rojo.png"],
               ["1. Original RGB", "2. Intermedia: Y con mediana 5×5 (amarillo = excluido)",
                "3. Máscara binaria (blanco = oscuro)", "4. Copia de la máscara con el error en rojo"])
    L.texto("Rojo relleno = falso positivo (píxeles marcados de más). Rayado rojo = falso negativo (zona oscura no detectada). "
            "Cada celda indica la referencia: D oscuro, I iluminado.", 22, color=GRIS)
    L.imagenes([EV / f"{base}_2b_Histograma_L.png"], ["Histograma de la iluminación aparente L, separado por la referencia"], cols=1, ancho=1000)
    L.regla()
    L.texto("Descripción del síntoma", 34, True); L.texto(t["sintoma"], 28)
    for x in t["datos"]:
        L.texto("•  " + x, 26, x=M + 10)
    L.y += 6
    L.texto("Vector de características (reporte del programa)", 30, True)
    L.texto(f"porcentaje_oscuro {ind['porcentaje_oscuro']} (referencia ≈ {c['pct_oscuro_referencia_aprox']})   ·   "
            f"categoría {ind['categoria']} (referencia {c['categoria_referencia']})   ·   zonas_oscuras {ind['zonas_oscuras']}   ·   "
            f"fuentes_luz {ind['fuentes_luz']}   ·   L_media {ind['L_media']}   ·   uniformidad {ind['uniformidad_aparente']}", 26)
    L.texto("Qué debió detectar", 30, True); L.texto(t["debio"], 28)
    L.guardar(OUT / f"{base}_Ficha.png")
    print("ok", base)
