"""Genera presentacion/Presentacion_Luz_Urbana.pptx (16:9, editable e importable en Canva).

Las cifras y las gráficas se leen de experimentos/resultados para que coincidan con el informe.
Las notas del orador de cada diapositiva contienen el guion sugerido.
"""
import csv
import json
import shutil
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION, XL_MARKER_STYLE
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

RAIZ = Path(__file__).resolve().parents[1]
RES = RAIZ / "experimentos" / "resultados"
FIG = RES / "figuras"
REC_INF = RAIZ / "informe" / "recursos"
DST = RAIZ / "presentacion"
SALIDA = DST / "Presentacion_Luz_Urbana.pptx"

ASFALTO = RGBColor(0x1C, 0x1E, 0x23)
CALZADA = RGBColor(0x26, 0x29, 0x30)
BORDE = RGBColor(0x3A, 0x3E, 0x48)
TEXTO = RGBColor(0xEB, 0xE8, 0xE1)
TENUE = RGBColor(0xA4, 0xAA, 0xB2)
SODIO = RGBColor(0xF2, 0xA3, 0x3A)
MAGENTA = RGBColor(0xE0, 0x4F, 0xD0)
LED = RGBColor(0x7C, 0xC4, 0xFF)
GRIS = RGBColor(0x6B, 0x70, 0x78)
FUENTE = "Arial"

W, H = 13.333, 7.5


def leer(nombre):
    return list(csv.DictReader(open(RES / nombre, encoding="utf-8")))


class Deck:
    def __init__(self):
        self.p = Presentation()
        self.p.slide_width, self.p.slide_height = Inches(W), Inches(H)
        self.blank = self.p.slide_layouts[6]
        self.n = 0

    def slide(self, notas=""):
        s = self.p.slides.add_slide(self.blank)
        bg = s.background.fill
        bg.solid(); bg.fore_color.rgb = ASFALTO
        self.n += 1
        if self.n > 1:
            self.texto(s, f"{self.n}", W - 1.0, H - 0.5, 0.5, 0.3, 11, color=TENUE, alin=PP_ALIGN.RIGHT)
            self.texto(s, "Luz Urbana · PDI · ESCOM-IPN · 4BM1", 0.6, H - 0.5, 5, 0.3, 11, color=TENUE)
        if notas:
            s.notes_slide.notes_text_frame.text = notas
        return s

    def texto(self, s, contenido, x, y, w, h, tam=16, color=TEXTO, negrita=False, alin=PP_ALIGN.LEFT,
              ancla=MSO_ANCHOR.TOP, espacio=6, nombre=None):
        """contenido: str o lista de párrafos; cada párrafo str o lista de (texto, opciones)."""
        tb = s.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
        if nombre:
            tb.name = nombre
        tf = tb.text_frame
        tf.word_wrap = True
        tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
        tf.vertical_anchor = ancla
        parrafos = contenido if isinstance(contenido, list) else [contenido]
        for k, par in enumerate(parrafos):
            p = tf.paragraphs[0] if k == 0 else tf.add_paragraph()
            p.alignment = alin
            p.space_after = Pt(espacio)
            trozos = par if isinstance(par, list) else [(par, {})]
            for t, o in trozos:
                r = p.add_run()
                r.text = t
                f = r.font
                f.name = FUENTE
                f.size = Pt(o.get("tam", tam))
                f.bold = o.get("negrita", negrita)
                f.italic = o.get("cursiva", False)
                f.color.rgb = o.get("color", color)
        return tb

    def titulo(self, s, t, sub=None):
        lamp = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(0.6), Inches(0.62), Inches(0.22), Inches(0.22))
        lamp.fill.solid(); lamp.fill.fore_color.rgb = SODIO; lamp.line.fill.background()
        lamp.name = "luminaria"
        self.texto(s, t, 1.0, 0.45, 11.7, 0.6, 32, negrita=True, nombre="titulo")
        if sub:
            self.texto(s, sub, 1.0, 1.12, 11.7, 0.45, 16, color=TENUE, nombre="subtitulo")

    def imagen(self, s, ruta, x, y, w, h, alin="c"):
        """Coloca la imagen dentro de la caja (x, y, w, h) conservando la proporción."""
        iw, ih = Image.open(ruta).size
        esc = min(w / iw, h / ih)
        ww, hh = iw * esc, ih * esc
        xx = x + (w - ww) / 2 if alin == "c" else x
        yy = y + (h - hh) / 2
        return s.shapes.add_picture(str(ruta), Inches(xx), Inches(yy), Inches(ww), Inches(hh))

    def tarjeta(self, s, x, y, w, h, color=CALZADA):
        r = s.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
        r.adjustments[0] = 0.06
        r.fill.solid(); r.fill.fore_color.rgb = color
        r.line.fill.background()
        r.shadow.inherit = False
        return r

    def dato(self, s, valor, etiqueta, x, y, w, color=SODIO, tam=54):
        self.texto(s, valor, x, y, w, 0.95, tam, color=color, negrita=True)
        self.texto(s, etiqueta, x, y + 0.98, w, 0.9, 14, color=TENUE)

    def vinetas(self, s, items, x, y, w, h, tam=17):
        pars = []
        for it in items:
            if isinstance(it, tuple):
                pars.append([("●  ", {"color": SODIO, "tam": tam - 5}), (it[0], {"negrita": True}), (it[1], {})])
            else:
                pars.append([("●  ", {"color": SODIO, "tam": tam - 5}), (it, {})])
        return self.texto(s, pars, x, y, w, h, tam, espacio=10)


def estilo_grafica(ch, maximo=1.0, formato='0.00'):
    ch.font.name = FUENTE
    ch.font.size = Pt(12)
    ch.font.color.rgb = TEXTO
    ch.has_title = False
    va = ch.value_axis
    va.maximum_scale = maximo; va.minimum_scale = 0
    va.has_major_gridlines = True
    va.major_gridlines.format.line.color.rgb = BORDE
    va.format.line.fill.background()
    va.tick_labels.font.color.rgb = TENUE
    va.tick_labels.font.size = Pt(11)
    va.tick_labels.number_format = formato
    va.tick_labels.number_format_is_linked = False
    ca = ch.category_axis
    ca.format.line.color.rgb = BORDE
    ca.tick_labels.font.color.rgb = TEXTO
    ca.tick_labels.font.size = Pt(12)
    ca.has_major_gridlines = False


def barras(s, x, y, w, h, categorias, valores, colores, maximo=1.0):
    datos = CategoryChartData()
    datos.categories = categorias
    datos.add_series("F1", valores)
    gf = s.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(x), Inches(y), Inches(w), Inches(h), datos)
    ch = gf.chart
    estilo_grafica(ch, maximo)
    ch.has_legend = False
    pl = ch.plots[0]
    pl.gap_width = 45
    pl.has_data_labels = True
    dl = pl.data_labels
    dl.number_format = "0.00"; dl.number_format_is_linked = False
    dl.position = XL_LABEL_POSITION.OUTSIDE_END
    dl.font.size = Pt(12); dl.font.color.rgb = TEXTO
    ser = pl.series[0]
    for k, c in enumerate(colores):
        pt = ser.points[k]
        pt.format.fill.solid(); pt.format.fill.fore_color.rgb = c
    return ch


def construir():
    e3 = json.load(open(RES / "e3_resumen.json", encoding="utf-8"))
    fin = e3["prueba_final"]; dev = e3["desarrollo_final"]
    e1 = leer("e1_ajuste.csv")
    comp = leer("e3_comparacion_metodos.csv")
    rob = leer("e4_robustez.csv")
    cond = leer("e3_por_condicion_prueba.csv")
    expo = json.load(open(RES / "e5_datos_figuras.json", encoding="utf-8"))["exposicion"]
    f1p = {r["metodo"].split(" ")[0]: float(r["F1"]) for r in comp if r["conjunto"] == "prueba"}
    D = Deck()

    # 1 · Portada -------------------------------------------------------------------------
    s = D.slide("Presentación del equipo y del tema. Una frase: buscamos qué partes de una calle se VEN oscuras "
                "en una foto nocturna, usando solo técnicas clásicas de PDI.")
    D.imagen(s, RAIZ / "dataset" / "imagenes" / "n002.jpg", 6.9, 0, 6.433, 7.5)
    for k, logo in enumerate(("logo_ipn.png", "logo_escom.png")):
        D.imagen(s, REC_INF / logo, 0.6 + k * 1.0, 0.5, 0.85 if k else 0.5, 0.75)
    D.texto(s, "Luz Urbana", 0.6, 1.7, 6, 0.9, 48, color=SODIO, negrita=True)
    D.texto(s, "Regiones con iluminación aparentemente insuficiente en fotografías nocturnas de espacios públicos",
            0.6, 2.6, 6.0, 1.5, 20, negrita=True)
    D.texto(s, "Procesamiento Digital de Imágenes · ESCOM-IPN · Grupo 4BM1", 0.6, 4.3, 6, 0.4, 14, color=TENUE)
    D.texto(s, ["Ramírez Cabrera Alfredo · Controlador", "Reyes Nava José Pablo · Crítico",
                "Rizo López Bruno Alejandro · Portavoz", "Rodríguez Leocadio Miguel Ángel · Secretaría",
                "Sánchez Hérnandez Tadeo · Coordinador"], 0.6, 4.85, 6, 2.1, 14, espacio=4)
    D.texto(s, "Foto: DS Pugh, CC BY-SA 2.0, Wikimedia Commons", 9.4, 7.1, 3.8, 0.3, 10, color=TEXTO, alin=PP_ALIGN.RIGHT)

    # 2 · Problema -----------------------------------------------------------------------
    s = D.slide("Datos verificados del INEGI (ENSU, diciembre de 2025). No decimos que la inseguridad se deba solo "
                "al alumbrado: la revisión de Welsh y Farrington (2008) asocia mejor alumbrado con menos delito. "
                "Conectar con la meta 11.7 del ODS 11: espacios públicos seguros e inclusivos.")
    D.titulo(s, "El problema: calles que se ven oscuras", "Alumbrado, seguridad percibida y ODS 11")
    for k, (v, et) in enumerate((("64.9 %", "de la población urbana se sintió insegura en las calles (ENSU, dic. 2025)"),
                                 ("88.0 %", "percepción de inseguridad en Ecatepec de Morelos, entre las más altas del país"),
                                 ("11.7", "meta del ODS 11: espacios públicos seguros, inclusivos y accesibles para 2030"))):
        D.tarjeta(s, 0.6 + k * 4.1, 1.95, 3.8, 2.6)
        D.dato(s, v, et, 0.9 + k * 4.1, 2.2, 3.3)
    D.texto(s, [[("Pregunta del proyecto: ", {"negrita": True, "color": SODIO}),
                 ("con una fotografía nocturna y solo PDI clásico, ¿qué partes del suelo de uso público se ven oscuras, "
                  "cuánto ocupan y dónde están?", {})]], 0.6, 5.0, 12.1, 1.0, 20)
    D.texto(s, "Fuentes: INEGI (2026), ENSU 4.º trimestre 2025; Naciones Unidas, ODS 11; Welsh y Farrington (2008).",
            0.6, 6.45, 12, 0.3, 11, color=TENUE)

    # 3 · Alcance --------------------------------------------------------------------------
    s = D.slide("Mensaje central de honestidad científica. La cámara mide intensidad digital que depende de la luz, "
                "del material y de la exposición. La figura es sintética (hecha a propósito): poca luz y suelo oscuro "
                "producen la misma imagen. Por eso hablamos de iluminación APARENTE.")
    D.titulo(s, "«Se ve oscuro» ≠ «está mal iluminado»")
    D.imagen(s, FIG / "f10_reflectancia.png", 0.6, 1.5, 12.1, 3.0)
    D.texto(s, "Z = g( t · k · iluminación · reflectancia )", 0.6, 4.75, 6.2, 0.5, 22, color=SODIO, negrita=True)
    D.vinetas(s, [("Sí puede: ", "señalar zonas del suelo con baja intensidad en la foto, medir su área y ordenarlas."),
                  ("No puede: ", "medir lux, verificar normas de alumbrado ni saber si una luminaria funciona."),
                  ("Depende de: ", "exposición de la cámara, HDR, material del suelo, humedad, niebla.")],
              0.6, 5.35, 12.1, 1.5, 16)
    D.texto(s, "Imagen sintética de demostración, no es una fotografía.", 7.2, 4.85, 5.5, 0.3, 11, color=TENUE,
            alin=PP_ALIGN.RIGHT)

    # 4 · Dataset -------------------------------------------------------------------------
    s = D.slide("Fotos reales de Wikimedia Commons con licencias libres (CC0, CC BY, CC BY-SA). 487 candidatas, "
                "revisión visual, 79 elegidas por variedad de condiciones. Partición fija antes de ajustar nada.")
    D.titulo(s, "79 fotografías reales de más de 20 países", "Wikimedia Commons · licencias libres documentadas")
    D.imagen(s, FIG / "f01_dataset.png", 0.6, 1.65, 7.6, 4.6)
    D.tarjeta(s, 8.6, 1.65, 4.1, 4.6)
    D.texto(s, [[("487", {"tam": 30, "negrita": True, "color": SODIO}), ("  candidatas revisadas", {"color": TENUE})],
                [("79", {"tam": 30, "negrita": True, "color": SODIO}), ("  fotos seleccionadas", {"color": TENUE})],
                [("27", {"tam": 30, "negrita": True, "color": LED}), ("  desarrollo (ajustar)", {"color": TENUE})],
                [("52", {"tam": 30, "negrita": True, "color": LED}), ("  prueba (evaluar una vez)", {"color": TENUE})],
                [("Sodio, LED, faros, suelo mojado, niebla, nieve, ruido, vista elevada, crepúsculo.", {"tam": 14})]],
            8.9, 1.9, 3.6, 4.2, 16, espacio=8)
    D.texto(s, "Créditos de cada foto en dataset/catalogo.csv", 0.6, 6.4, 7.6, 0.3, 11, color=TENUE)

    # 5 · Anotación -----------------------------------------------------------------------
    s = D.slide("La referencia NO sale del algoritmo. Se anotó antes de ejecutarlo, por celdas. Advertir que la anotó "
                "un solo anotador (el asistente de IA que preparó esta versión) y que el equipo debe revisarla.")
    D.titulo(s, "Referencia anotada por celdas", "Rejilla 8 × 6 · antes de ejecutar el algoritmo")
    rec = Image.open(FIG / "f08_exito_fallo.png")
    ww, hh = rec.size
    rec.crop((int(ww * 0.34), 0, int(ww * 0.66), int(hh * 0.48))).save(DST / "recursos" / "ejemplo_celdas.png")
    D.imagen(s, DST / "recursos" / "ejemplo_celdas.png", 0.6, 1.7, 6.2, 4.4)
    D.vinetas(s, [("D  ", "suelo de uso público que se ve oscuro"),
                  ("I  ", "suelo que se ve iluminado"),
                  ("X  ", "no evaluable: cielo, fachadas, autos, pasto"),
                  "Una celda se predice oscura si ≥ 50 % de sus píxeles lo son.",
                  "Métricas: precisión, sensibilidad, F1 y kappa de Cohen.",
                  "359 celdas D y 809 celdas I en total."], 7.2, 1.9, 5.5, 3.8, 17)
    D.texto(s, "Recuadro magenta: celda D de referencia · cian: celda I · relleno magenta: predicción oscura.",
            0.6, 6.25, 12, 0.3, 11, color=TENUE)

    # 6 · Técnicas del curso ----------------------------------------------------------------
    s = D.slide("Todas las técnicas del curso se probaron. Las que entraron al método final están en ámbar; "
                "las demás se compararon experimentalmente y quedaron en el laboratorio de la aplicación.")
    D.titulo(s, "Técnicas del curso: cuáles entraron y por qué", "Ámbar: método final · gris: evaluadas y descartadas")
    tecnicas = [("Punto a punto", "luminancia Y", True), ("Lógicas", "ROI ∧ ¬fuentes", True),
                ("Filtro de mediana", "ruido y JPEG", True), ("Top-hat blanco", "luminarias y reflejos", True),
                ("Componentes conexas", "zonas y fuentes", True), ("Circularidad 4πA/P²", "fuente puntual", True),
                ("Fourier", "paso bajo gaussiano", True), ("Apertura y cierre", "limpieza", True),
                ("Umbral fijo", "L ≤ 45", True), ("Otsu", f"F1 en prueba {f1p['Otsu']:.2f}", False), ("Kapur", f"F1 en prueba {f1p['Kapur']:.2f}", False),
                ("Ecualización / CLAHE", "borra la diferencia", False), ("Gamma", "aclara sombras", False),
                ("Watershed", f"F1 en prueba {f1p['Watershed']:.2f}", False), ("Black-hat", "solo laboratorio", False), ("Histogramas", "análisis", False)]
    for k, (t, sub, usa) in enumerate(tecnicas):
        fila, col = divmod(k, 4)
        x, y = 0.6 + col * 3.07, 1.75 + fila * 1.15
        D.tarjeta(s, x, y, 2.87, 0.98, CALZADA)
        punto = s.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x + 0.2), Inches(y + 0.22), Inches(0.18), Inches(0.18))
        punto.fill.solid(); punto.fill.fore_color.rgb = SODIO if usa else GRIS; punto.line.fill.background()
        D.texto(s, [[(t, {"negrita": True, "color": TEXTO if usa else TENUE})], [(sub, {"tam": 13, "color": TENUE})]],
                x + 0.5, y + 0.14, 2.3, 0.8, 15, espacio=2)

    # 7 · Pipeline -------------------------------------------------------------------------
    s = D.slide("Recorrer el diagrama de izquierda a derecha y de arriba abajo. Lo importante: las fuentes de luz se "
                "excluyen antes de estimar la iluminación, y el umbral es absoluto, no adaptativo.")
    D.titulo(s, "Pipeline final", "Ocho etapas, todas clásicas")
    D.imagen(s, FIG / "f00_diagrama.png", 1.2, 1.7, 10.9, 4.7)

    # 8 · Etapas -------------------------------------------------------------------------
    s = D.slide("Ejemplo real: calle con una sola luminaria. Mostrar cómo cada etapa cambia la imagen hasta la "
                "zona oscura (81.8 % del suelo válido).")
    D.titulo(s, "Paso a paso en una fotografía real", "n002 · calle con una sola luminaria")
    D.imagen(s, FIG / "f02_etapas.png", 0.6, 1.6, 12.1, 4.7)

    # 9 · Fuentes y Fourier ---------------------------------------------------------------
    s = D.slide("Top-hat: aísla picos claros más pequeños que el disco. Circularidad: distingue luminarias puntuales "
                "de fachadas. Fourier: el paso bajo se calcula como producto en frecuencia; comprobamos que coincide "
                "con la convolución espacial (diferencia máxima 0.011 niveles).")
    D.titulo(s, "Fuentes de luz y paso bajo en Fourier")
    D.imagen(s, FIG / "f07_fuentes.png", 0.6, 1.3, 12.1, 2.6)
    D.imagen(s, FIG / "f05_fourier.png", 0.6, 4.05, 12.1, 2.2)

    # 10 · Por qué umbral fijo ----------------------------------------------------------------
    fijos = [r for r in e1 if r["bloque"] == "A_umbral" and r["variante"].startswith("fijo")]
    otsu = next(float(r["F1"]) for r in e1 if r["variante"] == "otsu")
    kapur = next(float(r["F1"]) for r in e1 if r["variante"] == "kapur")
    mejor = max(fijos, key=lambda r: float(r["F1"]))
    s = D.slide(f"Ajuste solo con desarrollo. El umbral fijo T = {mejor['variante'].split('=')[1]} da el mayor F1. "
                "Otsu y Kapur eligen un umbral distinto para cada foto: en una calle bien iluminada marcan como "
                "oscura la parte menos clara, aunque no lo sea.")
    D.titulo(s, "¿Por qué un umbral fijo y no Otsu o Kapur?", "Ajuste con las 27 fotos de desarrollo")
    datos = CategoryChartData()
    datos.categories = [r["variante"].split("=")[1] for r in fijos]
    datos.add_series("Umbral fijo T", [float(r["F1"]) for r in fijos])
    datos.add_series(f"Otsu ({otsu:.2f})", [otsu] * len(fijos))
    datos.add_series(f"Kapur ({kapur:.2f})", [kapur] * len(fijos))
    gf = s.shapes.add_chart(XL_CHART_TYPE.LINE_MARKERS, Inches(0.6), Inches(1.6), Inches(6.4), Inches(4.6), datos)
    ch = gf.chart
    estilo_grafica(ch)
    ch.has_legend = True; ch.legend.position = XL_LEGEND_POSITION.BOTTOM; ch.legend.include_in_layout = False
    ch.legend.font.color.rgb = TEXTO; ch.legend.font.size = Pt(12)
    for ser, col, ancho in zip(ch.plots[0].series, (SODIO, LED, MAGENTA), (3, 2, 2)):
        ser.format.line.color.rgb = col; ser.format.line.width = Pt(ancho); ser.smooth = False
        ser.marker.format.fill.solid(); ser.marker.format.fill.fore_color.rgb = col
        ser.marker.format.line.color.rgb = col
        if ser.name != "Umbral fijo T":
            ser.marker.style = XL_MARKER_STYLE.NONE
    ch.category_axis.has_title = True
    ch.category_axis.axis_title.text_frame.text = "Umbral fijo T sobre L"
    ch.category_axis.axis_title.text_frame.paragraphs[0].runs[0].font.color.rgb = TENUE
    ch.category_axis.axis_title.text_frame.paragraphs[0].runs[0].font.size = Pt(12)
    D.imagen(s, FIG / "f03_histogramas.png", 7.3, 1.75, 5.4, 2.6)
    D.texto(s, [[("Otsu y Kapur ", {"negrita": True, "color": SODIO}),
                 ("siempre parten el histograma en dos, aunque toda la calle esté iluminada.", {})],
                [("Ecualización, CLAHE y gamma ", {"negrita": True, "color": SODIO}),
                 ("aclaran las sombras y borran justo la diferencia que queremos medir.", {})]],
            7.3, 4.55, 5.4, 1.8, 16, espacio=10)

    # 11 · Resultados en prueba -----------------------------------------------------------------
    s = D.slide(f"Evaluación en las 52 fotos de prueba que nunca se usaron para ajustar. F1 {fin['F1']:.2f} y kappa "
                f"{fin['kappa']:.2f} (concordancia sustancial). En desarrollo fue {dev['F1']:.2f}: sobreajuste moderado, "
                "lo reportamos. El orden de los métodos se mantuvo.")
    D.titulo(s, "Resultados en 52 fotos nunca vistas", "Detección de celdas oscuras · conjunto de prueba")
    D.tarjeta(s, 0.6, 1.65, 3.6, 4.6)
    D.dato(s, f"{fin['F1']:.2f}", "F1 del método final", 0.9, 1.85, 3.1)
    D.dato(s, f"{fin['kappa']:.2f}", "kappa de Cohen", 0.9, 3.25, 3.1, color=LED, tam=44)
    D.texto(s, [f"Precisión {fin['precision']:.2f}", f"Sensibilidad {fin['sensibilidad']:.2f}",
                f"F1 en desarrollo {dev['F1']:.2f}"], 0.9, 4.75, 3.1, 1.3, 15, color=TENUE, espacio=4)
    nombres = {"Final: mediana + paso bajo (sigma 4) + T=45 + morfología": "Método final",
               "Sin paso bajo (sigma 0), T=45": "Sin paso bajo", "Watershed (cuencas con L media <= T)": "Watershed",
               "Relativo 0.7 x mediana": "Relativo 0.7 × mediana"}
    pr = [r for r in comp if r["conjunto"] == "prueba"]
    pr.sort(key=lambda r: float(r["F1"]))
    barras(s, 4.5, 1.55, 8.2, 4.8, [nombres.get(r["metodo"], r["metodo"]) for r in pr], [float(r["F1"]) for r in pr],
           [SODIO if r["metodo"].startswith("Final") else GRIS for r in pr])

    # 12 · Éxitos y fallos ----------------------------------------------------------------
    s = D.slide("Arriba, aciertos. Abajo, los tres peores casos; todos son falsos negativos: ruido de cámara, "
                "reflector lejano y niebla elevan la intensidad digital del suelo aunque a la vista se vea oscuro.")
    D.titulo(s, "Casos de éxito y de fallo")
    D.imagen(s, FIG / "f08_exito_fallo.png", 0.6, 1.25, 8.4, 5.1)
    peores = sorted(cond, key=lambda r: float(r["F1"]))[:4]
    D.tarjeta(s, 9.3, 1.35, 3.4, 4.9)
    D.texto(s, [[("Condiciones más difíciles", {"negrita": True})]] +
            [[(f"{float(r['F1']):.2f}  ", {"negrita": True, "color": MAGENTA}), (r["condicion"], {"tam": 14})] for r in peores] +
            [[("F1 en prueba por condición", {"tam": 12, "color": TENUE})]],
            9.55, 1.6, 3.0, 4.5, 16, espacio=12)

    # 13 · Robustez y exposición -----------------------------------------------------------
    s = D.slide("Ruido, JPEG y resolución casi no cambian la máscara. La exposición sí: es la limitación principal. "
                f"Dos fotos de la misma acera dan {expo['n035']:.0f} % y {expo['n036']:.0f} % de suelo oscuro.")
    D.titulo(s, "Robusto al ruido, sensible a la exposición", "IoU entre la máscara original y la degradada (prueba)")
    filas = rob[1:]
    etiquetas = [r["degradacion"].replace("sigma=", "σ = ").replace(" x", " ×").split(" (")[0] for r in filas]
    ch = barras(s, 0.6, 1.55, 6.4, 4.9, etiquetas[::-1], [float(r["IoU_vs_original"]) for r in filas][::-1],
                [SODIO if any(k in r["degradacion"] for k in ("brillo", "gamma", "contraste")) else LED for r in filas][::-1])
    ch.category_axis.tick_labels.font.size = Pt(11)
    D.imagen(s, FIG / "f09_exposicion.png", 7.3, 1.75, 5.4, 2.0)
    D.texto(s, [[("La misma acera: ", {"negrita": True, "color": SODIO}),
                 (f"{expo['n035']:.0f} % oscuro con una exposición, {expo['n036']:.0f} % con otra.", {})],
                [("Brillo × 0.7 ", {"negrita": True, "color": SODIO}),
                 (f"sube la fracción oscura {float(rob[7]['cambio_fraccion_pp']):+.1f} puntos.", {})],
                [("Para comparar calles: ", {"negrita": True}), ("misma cámara, exposición fija, sin HDR.", {})]],
            7.3, 4.0, 5.4, 2.4, 16, espacio=10)

    # 14 · Demostración ---------------------------------------------------------------------
    s = D.slide("Demostración en vivo con LuzUrbana.exe: abrir un ejemplo, trazar el polígono del suelo, analizar, "
                "arrastrar el divisor. Luego enseñar Etapas, Histograma y Laboratorio PDI.")
    D.titulo(s, "Demostración: Luz Urbana para Windows", "Un solo .exe · no requiere Python")
    D.imagen(s, REC_INF / "gui_poligono.png", 0.6, 1.55, 7.9, 4.95)
    D.vinetas(s, ["Abrir fotografía o ejemplo", "Trazar el polígono del suelo", "Analizar y arrastrar el divisor",
                  "Exportar imágenes y reporte JSON",
                  ("Pestañas académicas: ", "etapas, histograma, laboratorio PDI, método y límites")],
              8.85, 1.8, 3.9, 4.5, 16)

    # 15 · Limitaciones ---------------------------------------------------------------------
    s = D.slide("Decir las limitaciones sin rodeos; son parte del resultado.")
    D.titulo(s, "Limitaciones")
    lims = [("Intensidad digital, no lux", "no verifica normas ni luminarias"),
            ("Exposición de la cámara", "cambia mucho el resultado"),
            ("Reflectancia", "asfalto oscuro ≈ poca luz"),
            ("Un solo anotador", "la referencia debe revisarla el equipo"),
            ("79 fotos, 3 muy oscuras", "intervalos amplios por condición"),
            ("Niebla, reflejos, sombras", "las condiciones con más errores")]
    for k, (t, sub) in enumerate(lims):
        fila, col = divmod(k, 3)
        x, y = 0.6 + col * 4.1, 1.6 + fila * 2.35
        D.tarjeta(s, x, y, 3.8, 2.05)
        D.texto(s, [[(t, {"negrita": True, "tam": 20})], [(sub, {"color": TENUE})]], x + 0.3, y + 0.35, 3.25, 1.5, 16,
                espacio=8)

    # 16 · Conclusiones y aplicación ---------------------------------------------------------
    s = D.slide("Cerrar con la conclusión y la aplicación práctica: priorizar inspecciones, siempre confirmando con "
                "luxómetro. Ecatepec es un ejemplo de municipio que podría usarlo; el método es general.")
    D.titulo(s, "Conclusiones y aplicación", "Una herramienta para decidir dónde medir, no un sustituto de la medición")
    D.tarjeta(s, 0.6, 1.65, 5.9, 4.7)
    D.texto(s, [[("Lo que aprendimos", {"negrita": True, "color": SODIO, "tam": 20})],
                "Un umbral absoluto sobre la iluminación suavizada supera a Otsu, Kapur, CLAHE y Watershed.",
                "Mediana, Fourier y morfología no suben la exactitud, pero hacen la máscara estable.",
                "La foto dice qué se ve oscuro, no cuántos lux hay."], 0.9, 1.9, 5.3, 4.3, 16, espacio=12)
    D.tarjeta(s, 6.8, 1.65, 5.9, 4.7)
    D.texto(s, [[("En municipios como Ecatepec", {"negrita": True, "color": SODIO, "tam": 20})],
                "Fotografiar cada calle con la misma cámara y exposición fija.",
                "Analizar con polígono y ordenar calles por fracción oscura.",
                "Confirmar con luxómetro antes de invertir.",
                "Repetir después de la intervención para comparar."], 7.1, 1.9, 5.3, 4.3, 16, espacio=12)

    # 17 · Cierre ---------------------------------------------------------------------------
    s = D.slide("Agradecer y abrir preguntas. El informe, el código, el dataset y el ejecutable están en el repositorio.")
    D.texto(s, "Gracias", 0.6, 2.3, 12.1, 1.2, 60, color=SODIO, negrita=True, alin=PP_ALIGN.CENTER)
    D.texto(s, "Preguntas y comentarios", 0.6, 3.5, 12.1, 0.6, 24, alin=PP_ALIGN.CENTER)
    D.texto(s, "Informe, código, dataset documentado, experimentos y ejecutable en el repositorio del proyecto.",
            0.6, 4.4, 12.1, 0.5, 16, color=TENUE, alin=PP_ALIGN.CENTER)
    return D


def main():
    (DST / "recursos").mkdir(parents=True, exist_ok=True)
    D = construir()
    D.p.save(SALIDA)
    # capturas y logotipos para rearmar la presentación en Canva (las figuras están en experimentos/resultados/figuras)
    for f in ("gui_resultado.png", "gui_poligono.png", "gui_etapas.png", "gui_lab_umbral.png", "logo_ipn.png", "logo_escom.png"):
        shutil.copy2(REC_INF / f, DST / "recursos" / f)
    print("Guardado", SALIDA, "diapositivas:", D.n)


if __name__ == "__main__":
    main()
