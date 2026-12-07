"""Genera informe/Informe_PDI_Luz_Urbana.docx a partir de los resultados de experimentos/.

Las tablas se leen de los CSV/JSON de resultados para que coincidan con los experimentos.
Las ecuaciones se escriben en notación lineal (UnicodeMath) con el estilo «Ecuacion»;
herramientas/convertir_informe.ps1 las convierte en ecuaciones de Word, actualiza el índice
y exporta el PDF.
"""
import csv
import re
import json
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Emu, Inches, Pt, RGBColor

RAIZ = Path(__file__).resolve().parents[1]
RES = RAIZ / "experimentos" / "resultados"
FIG = RES / "figuras"
REC = RAIZ / "informe" / "recursos"
SALIDA = RAIZ / "informe" / "Informe_PDI_Luz_Urbana.docx"

FUENTE = "Arial"
ANCHO = 6.7  # pulgadas útiles (carta con márgenes de 0.8")


# ----------------------------------------------------------------------------- utilidades
def leer_csv(nombre):
    return list(csv.DictReader(open(RES / nombre, encoding="utf-8")))


def f3(x):
    return f"{float(x):.3f}"


def campo(parrafo, instr, texto=""):
    """Inserta un campo de Word (PAGE, TOC...)."""
    r = parrafo.add_run()
    a = OxmlElement("w:fldChar"); a.set(qn("w:fldCharType"), "begin"); r._r.append(a)
    r = parrafo.add_run()
    t = OxmlElement("w:instrText"); t.set(qn("xml:space"), "preserve"); t.text = instr; r._r.append(t)
    r = parrafo.add_run()
    b = OxmlElement("w:fldChar"); b.set(qn("w:fldCharType"), "separate"); r._r.append(b)
    parrafo.add_run(texto)
    r = parrafo.add_run()
    c = OxmlElement("w:fldChar"); c.set(qn("w:fldCharType"), "end"); r._r.append(c)


def sombrear(celda, color):
    tcPr = celda._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear"); shd.set(qn("w:color"), "auto"); shd.set(qn("w:fill"), color)
    tcPr.append(shd)


def bordes_tabla(tabla, color="BFBFBF"):
    tblPr = tabla._tbl.tblPr
    b = OxmlElement("w:tblBorders")
    for lado in ("top", "left", "bottom", "right", "insideH", "insideV"):
        e = OxmlElement(f"w:{lado}")
        e.set(qn("w:val"), "single"); e.set(qn("w:sz"), "4"); e.set(qn("w:space"), "0"); e.set(qn("w:color"), color)
        b.append(e)
    tblPr.append(b)


def repetir_encabezado(fila):
    trPr = fila._tr.get_or_add_trPr()
    e = OxmlElement("w:tblHeader"); e.set(qn("w:val"), "true"); trPr.append(e)


def no_dividir(fila):
    trPr = fila._tr.get_or_add_trPr()
    trPr.append(OxmlElement("w:cantSplit"))


class Informe:
    def __init__(self):
        self.d = Document()
        self.nfig = 0
        self.ntab = 0
        self.neq = 0
        self._estilos()
        s = self.d.sections[0]
        s.page_width, s.page_height = Emu(7772400), Emu(10058400)
        s.left_margin = s.right_margin = Emu(731520)
        s.top_margin, s.bottom_margin = Emu(704215), Emu(621665)

    # -- estilos
    def _estilos(self):
        st = self.d.styles
        n = st["Normal"]
        n.font.name = FUENTE; n.font.size = Pt(12)
        n.element.rPr.rFonts.set(qn("w:eastAsia"), FUENTE)
        n.paragraph_format.space_after = Pt(6)
        n.paragraph_format.line_spacing = 1.15
        for nivel, tam, antes in ((1, 15, 18), (2, 13, 12), (3, 12, 10)):
            h = st[f"Heading {nivel}"]
            h.font.name = FUENTE; h.font.size = Pt(tam); h.font.bold = True
            h.font.color.rgb = RGBColor(0x1F, 0x2A, 0x44)
            rf = h.element.rPr.rFonts
            for k in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
                rf.set(qn(k), FUENTE)
            for k in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
                if rf.get(qn(k)) is not None:
                    del rf.attrib[qn(k)]
            h.paragraph_format.space_before = Pt(antes)
            h.paragraph_format.space_after = Pt(6)
            h.paragraph_format.keep_with_next = True
        for nombre, tam, ital in (("Pie", 10, True), ("Tabla", 10, False)):
            e = st.add_style(nombre, WD_STYLE_TYPE.PARAGRAPH)
            e.base_style = n; e.font.size = Pt(tam); e.font.italic = ital
            e.paragraph_format.space_after = Pt(2 if nombre == "Tabla" else 10)
            e.paragraph_format.line_spacing = 1.0
        e = st.add_style("Ecuacion", WD_STYLE_TYPE.PARAGRAPH)
        e.base_style = n
        e.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.CENTER
        e.paragraph_format.space_before = Pt(4); e.paragraph_format.space_after = Pt(8)
        e = st.add_style("Vineta", WD_STYLE_TYPE.PARAGRAPH)
        e.base_style = n
        e.paragraph_format.left_indent = Inches(0.3)
        e.paragraph_format.first_line_indent = Inches(-0.2)
        e.paragraph_format.space_after = Pt(3)

    # -- bloques
    def h(self, texto, nivel=1):
        return self.d.add_heading(texto, nivel)

    def p(self, texto="", negrita_inicio=None, alin=WD_ALIGN_PARAGRAPH.JUSTIFY):
        par = self.d.add_paragraph()
        par.alignment = alin
        if negrita_inicio:
            par.add_run(negrita_inicio).bold = True
        self._texto(par, texto)
        return par

    def _texto(self, par, texto):
        # *cursiva* y subíndices x_{i}
        partes = texto.split("*")
        for k, t in enumerate(partes):
            for m, trozo in enumerate(re.split(r"_\{([^}]*)\}", t)):
                if trozo:
                    r = par.add_run(trozo)
                    r.italic = (k % 2 == 1)
                    r.font.subscript = (m % 2 == 1)

    def vineta(self, texto, negrita=None):
        par = self.d.add_paragraph(style="Vineta")
        par.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        par.add_run("•  ")
        if negrita:
            par.add_run(negrita).bold = True
        self._texto(par, texto)
        return par

    def eq(self, unicodemath):
        self.neq += 1
        par = self.d.add_paragraph(style="Ecuacion")
        par.add_run(f"{unicodemath}#({self.neq})")
        return self.neq

    def figura(self, ruta, pie, ancho=ANCHO):
        self.nfig += 1
        par = self.d.add_paragraph()
        par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        par.paragraph_format.keep_with_next = True
        par.paragraph_format.space_after = Pt(2)
        par.add_run().add_picture(str(ruta), width=Inches(ancho))
        c = self.d.add_paragraph(style="Pie")
        c.alignment = WD_ALIGN_PARAGRAPH.CENTER
        c.add_run(f"Figura {self.nfig}. ").bold = True
        self._texto(c, pie)
        return self.nfig

    def tabla(self, titulo, encabezado, filas, anchos=None, alin=None, nota=None):
        self.ntab += 1
        t = self.d.add_paragraph(style="Pie")
        t.alignment = WD_ALIGN_PARAGRAPH.CENTER
        t.paragraph_format.keep_with_next = True
        t.paragraph_format.space_after = Pt(3)
        t.add_run(f"Tabla {self.ntab}. ").bold = True
        self._texto(t, titulo)
        tab = self.d.add_table(rows=1, cols=len(encabezado))
        tab.alignment = WD_TABLE_ALIGNMENT.CENTER
        tab.autofit = False
        bordes_tabla(tab)
        for j, e in enumerate(encabezado):
            c = tab.rows[0].cells[j]
            c.text = ""
            par = c.paragraphs[0]; par.style = "Tabla"
            par.add_run(e).bold = True
            sombrear(c, "E8ECF2")
        repetir_encabezado(tab.rows[0])
        for fila in filas:
            cells = tab.add_row().cells
            negrita = isinstance(fila, tuple) and len(fila) and fila[0] == "__B__"
            valores = fila[1:] if negrita else fila
            for j, v in enumerate(valores):
                par = cells[j].paragraphs[0]; par.style = "Tabla"
                r = par.add_run(str(v)); r.bold = bool(negrita)
                if alin and alin[j] == "r":
                    par.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                elif alin and alin[j] == "c":
                    par.alignment = WD_ALIGN_PARAGRAPH.CENTER
        for fila in tab.rows:
            no_dividir(fila)
            for c in fila.cells:
                c.paragraphs[0].paragraph_format.keep_with_next = True
        if anchos:
            for fila in tab.rows:
                for j, w in enumerate(anchos):
                    fila.cells[j].width = Inches(w)
        # la última fila no debe arrastrar al párrafo siguiente
        for c in tab.rows[-1].cells:
            c.paragraphs[0].paragraph_format.keep_with_next = False
        if nota:
            n = self.d.add_paragraph(style="Pie")
            n.paragraph_format.space_before = Pt(3)
            self._texto(n, nota)
        else:
            self.d.add_paragraph().paragraph_format.space_after = Pt(4)
        return self.ntab

    def salto(self):
        self.d.add_paragraph().add_run().add_break(WD_BREAK.PAGE)


# ----------------------------------------------------------------------------- contenido
def portada(I):
    d = I.d
    par = d.add_paragraph(); par.alignment = WD_ALIGN_PARAGRAPH.CENTER
    par.paragraph_format.space_before = Emu(317500); par.paragraph_format.space_after = Emu(165100)
    par.add_run().add_picture(str(REC / "logo_ipn.png"), width=Emu(586451), height=Emu(868680))
    par.add_run("        ")
    par.add_run().add_picture(str(REC / "logo_escom.png"), width=Emu(1143000), height=Emu(819787))

    def linea(texto, negrita=False, despues=101600, antes=None):
        q = d.add_paragraph(); q.alignment = WD_ALIGN_PARAGRAPH.CENTER
        q.paragraph_format.space_after = Emu(despues)
        if antes:
            q.paragraph_format.space_before = Emu(antes)
        q.add_run(texto).bold = negrita

    linea("Instituto Politécnico Nacional", True)
    linea("Escuela Superior de Cómputo", True)
    linea("Ingeniería en Inteligencia Artificial", despues=431800)
    linea("Identificación de regiones con iluminación aparentemente insuficiente", True, 0)
    linea("en fotografías nocturnas de espacios públicos mediante", True, 0)
    linea("procesamiento digital de imágenes clásico", True, 215900)
    linea("Proyecto final de Procesamiento Digital de Imágenes", despues=508000)
    linea("Grupo 4BM1", True, 254000)
    for nombre in ("Ramírez Cabrera Alfredo  ·  Controlador",
                   "Reyes Nava José Pablo  ·  Crítico",
                   "Rizo López Bruno Alejandro  ·  Portavoz",
                   "Rodríguez Leocadio Miguel Ángel  ·  Secretaría",
                   "Sánchez Hérnandez Tadeo  ·  Coordinador"):
        linea(nombre, despues=127000)
    linea("6 de diciembre de 2026", antes=368300)


def indice(I):
    I.d.add_section(WD_SECTION.NEW_PAGE)
    t = I.d.add_paragraph(); t.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = t.add_run("Índice"); r.bold = True; r.font.size = Pt(15)
    t.paragraph_format.space_after = Pt(12)
    par = I.d.add_paragraph()
    campo(par, 'TOC \\o "1-2" \\h \\z \\u', "Actualice el índice (clic derecho > Actualizar campos).")
    I.d.add_section(WD_SECTION.NEW_PAGE)


def pie_de_pagina(I):
    secs = I.d.sections
    # portada sin pie
    secs[0].footer.is_linked_to_previous = False
    for s in secs[1:]:
        s.footer.is_linked_to_previous = False
        par = s.footer.paragraphs[0]
        par.text = ""
        par.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        r = par.add_run("PDI · ESCOM IPN  |  "); r.font.size = Pt(9); r.font.color.rgb = RGBColor(0x59, 0x59, 0x59)
        campo(par, "PAGE", "1")
        for run in par.runs:
            run.font.size = Pt(9)


def cuerpo(I):
    e3 = json.load(open(RES / "e3_resumen.json", encoding="utf-8"))
    fin_t, fin_d = e3["prueba_final"], e3["desarrollo_final"]
    e1 = leer_csv("e1_ajuste.csv")
    e2 = leer_csv("e2_estabilidad.csv")
    comp = leer_csv("e3_comparacion_metodos.csv")
    cond = leer_csv("e3_por_condicion_prueba.csv")
    rob = leer_csv("e4_robustez.csv")

    def e1v(bloque, variante, k="F1"):
        return float(next(r for r in e1 if r["bloque"] == bloque and r["variante"] == variante)[k])

    def e2v(variante, k="IoU_medio"):
        return float(next(r for r in e2 if r["variante"] == variante)[k])

    def cmp(prefijo, conj="prueba"):
        return float(next(r for r in comp if r["conjunto"] == conj and r["metodo"].startswith(prefijo))["F1"])

    fijos = [r for r in e1 if r["bloque"] == "A_umbral" and r["variante"].startswith("fijo")]
    mejor_t = max(fijos, key=lambda r: float(r["F1"]))
    t_mejor, f1_mejor = mejor_t["variante"].split("=")[1], float(mejor_t["F1"])
    planos = [float(r["F1"]) for r in e1 if r["bloque"] in ("B_sigma", "C_filtro", "E_fuentes", "F_morfologia")
              and r["variante"] not in ("sigma=32",)]

    # ================================================================ Resumen
    I.h("Resumen")
    I.p("Este proyecto desarrolla y evalúa un método de procesamiento digital de imágenes (PDI) clásico que marca, en una "
        "fotografía nocturna de un espacio público, las regiones del suelo que se ven oscuras. El método convierte la "
        "fotografía a luminancia, reduce el ruido con un filtro de mediana, detecta y excluye fuentes de luz y destellos con "
        "un top-hat morfológico y descriptores de forma, estima la iluminación aparente con un filtro paso bajo gaussiano "
        "aplicado en el dominio de Fourier, umbraliza con un umbral absoluto, limpia la máscara con apertura y cierre, y "
        "describe cada zona oscura con componentes conexas.")
    I.p(f"Se construyó un conjunto de 79 fotografías reales de Wikimedia Commons, de ciudades de al menos 20 países, con "
        f"licencias libres documentadas, y se anotó una referencia por celdas antes de ejecutar el algoritmo. Los parámetros "
        f"se eligieron con 27 imágenes de desarrollo y el método congelado se evaluó con 52 imágenes de prueba. En prueba, "
        f"la detección de celdas oscuras obtuvo F1 = {fin_t['F1']:.2f} y kappa de Cohen = {fin_t['kappa']:.2f}, por encima "
        f"de Otsu ({cmp('Otsu'):.2f}), Kapur ({cmp('Kapur'):.2f}), CLAHE con Otsu ({cmp('CLAHE + Otsu'):.2f}) y Watershed ({cmp('Watershed'):.2f}). El método es estable ante ruido, "
        f"compresión y cambios de resolución, pero depende fuertemente de la exposición de la cámara. Por eso describe la "
        f"apariencia del suelo en la fotografía y no mide iluminancia. El resultado se ofrece en una aplicación de "
        f"escritorio para Windows.")

    # ================================================================ 1
    I.h("1. Introducción")
    I.h("1.1 Planteamiento del problema", 2)
    I.p("De noche, una calle, una banqueta o un sendero con poca luz dificulta ver obstáculos, desniveles y a otras "
        "personas. En México, la Encuesta Nacional de Seguridad Pública Urbana del INEGI reportó que en diciembre de 2025 "
        "el 64.9 % de la población de 18 años y más se sentía insegura en las calles, y que Ecatepec de Morelos estaba "
        "entre las ciudades con mayor percepción de inseguridad (88.0 %) (INEGI, 2026). La revisión sistemática de Welsh y "
        "Farrington (2008) encontró que mejorar el alumbrado público se asoció con reducciones del delito en las "
        "evaluaciones que analizaron. Saber dónde se concentran las zonas oscuras es, por tanto, información útil para "
        "priorizar el mantenimiento del alumbrado.")
    I.p("Medir la iluminación con luxómetro en cada calle es costoso. En cambio, existen muchas fotografías nocturnas "
        "tomadas por ciudadanos, inspectores o vehículos. La pregunta de este proyecto es qué se puede concluir de esas "
        "fotografías usando solo las técnicas de PDI del curso: *¿qué partes del suelo de uso público se ven oscuras en la "
        "imagen, cuánto ocupan y dónde están?*")
    I.h("1.2 Justificación y relación con el ODS 11", 2)
    I.p("El Objetivo de Desarrollo Sostenible 11 busca ciudades inclusivas, seguras, resilientes y sostenibles. Su meta "
        "11.7 plantea, para 2030, proporcionar acceso universal a espacios públicos seguros, inclusivos y accesibles, en "
        "particular para mujeres, niñas y niños, personas mayores y personas con discapacidad (Naciones Unidas, s. f.). Una "
        "herramienta que señale en fotografías las zonas que se ven oscuras puede ayudar a un municipio o a un grupo vecinal "
        "a decidir qué calles inspeccionar primero. El método es general: no depende de una ciudad en particular y se evaluó "
        "con escenas de muchos países.")
    I.p("El curso exige técnicas clásicas. Por eso el proyecto no usa aprendizaje automático, redes neuronales ni modelos "
        "preentrenados: cada decisión del método se puede explicar con una operación de PDI y un parámetro.")
    I.h("1.3 Objetivos", 2)
    I.p("", "Objetivo general. ")
    I.d.paragraphs[-1].add_run("Desarrollar y evaluar un pipeline de PDI clásico que identifique y caracterice las regiones "
                               "del suelo que se ven oscuras en fotografías nocturnas de espacios públicos, y ofrecerlo "
                               "en una aplicación de escritorio fácil de usar.")
    I.p("Objetivos específicos:", alin=WD_ALIGN_PARAGRAPH.LEFT)
    for t in ("Reunir un conjunto documentado de fotografías reales con licencias libres y condiciones variadas.",
              "Definir un protocolo de anotación de referencia independiente del algoritmo y separar datos de desarrollo y de prueba.",
              "Comparar experimentalmente técnicas del curso (transformaciones de intensidad, ecualización, CLAHE, filtros, "
              "Otsu, Kapur, morfología, Fourier, Watershed) y justificar cuáles forman el método final.",
              "Medir el desempeño en prueba, la robustez ante degradaciones y los casos de éxito y fallo.",
              "Construir una aplicación para Windows que muestre el resultado y, por separado, las etapas y herramientas del curso.",
              "Declarar con precisión qué puede y qué no puede afirmar el método."):
        I.vineta(t)
    I.h("1.4 Alcance", 2)
    I.p("El método responde a una pregunta sobre la *imagen*: qué regiones del suelo tienen una intensidad digital baja "
        "después de suavizar la textura y excluir las fuentes de luz. No mide iluminancia en lux, no verifica normas de "
        "alumbrado (por ejemplo, las clases de la CIE 115:2010 o la NOM-013-ENER-2013, que requieren mediciones "
        "fotométricas) y no determina si una luminaria funciona. La sección 3 explica por qué y la sección 9 enumera las "
        "limitaciones.")

    # ================================================================ 2
    I.h("2. Marco teórico y fundamento matemático")
    I.h("2.1 Formación de la imagen: iluminación y reflectancia", 2)
    I.p("La intensidad que registra un píxel depende de la luz que llega a la superficie y de la fracción que esa "
        "superficie refleja. El modelo de iluminación-reflectancia (Gonzalez y Woods, 2018) escribe la imagen como un "
        "producto:")
    n_ir = I.eq("f(x,y)=i(x,y)⋅r(x,y), 0<i(x,y)<∞, 0<r(x,y)<1")
    I.p("donde *i* es la iluminación y *r* la reflectancia. La cámara agrega una función de respuesta no lineal *g* que "
        "incluye el tiempo de exposición *t*, la ganancia ISO, la corrección gamma y la compresión:")
    n_cam = I.eq("Z(x,y)=g(t⋅k⋅i(x,y)⋅r(x,y))")
    I.p(f"Dos consecuencias guían el proyecto. Primero, una misma intensidad *Z* puede venir de poca luz sobre una "
        f"superficie clara o de mucha luz sobre una superficie oscura (asfalto nuevo, suelo mojado): la ecuación ({n_ir}) "
        f"no se puede invertir con una sola fotografía. Segundo, la exposición automática cambia *t* y *k* de una foto a "
        f"otra, así que la misma calle puede verse clara u oscura según la cámara (ecuación {n_cam}). La teoría Retinex "
        f"(Land y McCann, 1971) aprovecha que la iluminación varía lentamente en el espacio y la reflectancia tiene "
        f"bordes y textura finos; el método final usa esa idea con un filtro paso bajo.")
    I.h("2.2 Operaciones punto a punto", 2)
    I.p("Una operación punto a punto transforma cada píxel sin mirar a sus vecinos, *s = T(r)*. El método convierte el "
        "color a luminancia con los pesos de la recomendación ITU-R BT.601:")
    I.eq("Y=0.299 R+0.587 G+0.114 B")
    I.p("Las transformaciones de intensidad evaluadas como preprocesamiento son la corrección gamma y la transformación "
        "lineal de brillo y contraste:")
    I.eq("s=255 (r/255)^γ, s=α r+β")
    I.p("Con γ < 1 se aclaran las sombras. Las operaciones lógicas (AND, OR, NOT) combinan máscaras binarias: la zona "
        "válida es *ROI ∧ ¬exclusión*, y la máscara final se recorta con un AND a esa zona.")
    I.h("2.3 Histograma, ecualización y CLAHE", 2)
    I.p("El histograma normalizado *p(k) = n_{k} / N* da la proporción de píxeles con intensidad *k*. La ecualización usa la "
        "función de distribución acumulada como transformación:")
    I.eq("s_k=255 ∑_(j=0)^k p(j)")
    I.p("CLAHE (Zuiderveld, 1994) aplica la ecualización por bloques, limita la altura del histograma de cada bloque para "
        "no amplificar el ruido e interpola entre bloques. Ambas técnicas mejoran la visibilidad para una persona, pero "
        "reasignan las intensidades según la propia imagen: una calle oscura y una iluminada terminan con histogramas "
        "parecidos. La sección 6 muestra que eso destruye la información que se quiere medir.")
    I.h("2.4 Filtrado espacial y dominio de la frecuencia", 2)
    I.p("El filtro de mediana sustituye cada píxel por la mediana de su vecindad de 5 × 5; elimina ruido impulsivo y "
        "artefactos de compresión sin desplazar bordes. El filtro gaussiano es una convolución con")
    I.eq("G_σ (x,y)=1/(2πσ^2 ) e^(-(x^2+y^2)/(2σ^2))")
    I.p("Por el teorema de convolución, convolucionar en el espacio equivale a multiplicar en frecuencia. La transformada "
        "de Fourier de la gaussiana es otra gaussiana, de modo que el filtro se aplica como")
    I.eq("G_σ*f=ℱ^(-1) [ℱ[f]⋅H], H(u,v)=e^(-2π^2 σ^2 (u^2+v^2))")
    I.p("con *u, v* en ciclos por píxel. Es un filtro paso bajo: conserva las variaciones lentas (la iluminación) y atenúa "
        "las rápidas (textura, marcas viales). Antes de la transformada se rellena la imagen por reflexión para evitar que "
        "la periodicidad de la DFT mezcle bordes opuestos.")
    I.h("2.5 Umbralización", 2)
    I.p("Un umbral *T* convierte una imagen en máscara binaria, *m = [f ≤ T]*. Se compararon tres formas de elegir *T*. "
        "Un umbral fijo, elegido con datos de desarrollo. El método de Otsu (1979), que elige el *T* que maximiza la "
        "varianza entre las dos clases:")
    I.eq("σ_B^2 (T)=ω_0 (T) ω_1 (T) [μ_0 (T)-μ_1 (T)]^2")
    I.p("donde *ω* son las proporciones y *μ* las medias de cada clase. Y el método de Kapur, Sahoo y Wong (1985), que "
        "maximiza la suma de las entropías de las dos clases:")
    I.eq("T^*=arg max┬T [H_0 (T)+H_1 (T)]")
    I.eq("H_0 (T)=-∑_(k=0)^T (p_k)/(P_T ) ln((p_k)/(P_T )), H_1 (T)=-∑_(k=T+1)^255 (p_k)/(1-P_T ) ln((p_k)/(1-P_T ))")
    I.p("donde *P_{T}* es la probabilidad acumulada hasta *T*. Otsu y Kapur siempre dividen el histograma en dos clases, aunque "
        "toda la escena esté bien iluminada o toda esté oscura. También se probó un umbral relativo, *T = c · mediana*.")
    I.h("2.6 Morfología matemática", 2)
    I.p("Con un elemento estructurante *B* (aquí, una elipse), la erosión y la dilatación de una imagen en escala de grises "
        "son el mínimo y el máximo locales; en imágenes binarias, encogen y crecen las regiones (Soille, 2003):")
    I.eq("(f⊖B)(x)=min┬(b∈B) f(x+b), (f⊕B)(x)=max┬(b∈B) f(x+b)")
    I.p("La apertura *f ∘ B = (f ⊖ B) ⊕ B* elimina objetos más pequeños que *B*; el cierre *f • B = (f ⊕ B) ⊖ B* rellena "
        "huecos pequeños. El top-hat blanco y el black-hat resaltan, respectivamente, estructuras claras y oscuras más "
        "pequeñas que *B*:")
    I.eq("TH_w=f-(f∘B), TH_b=(f•B)-f")
    I.p("El método usa el top-hat blanco para encontrar luminarias, faros y reflejos, y la apertura y el cierre para "
        "limpiar la máscara oscura. El black-hat se muestra en el laboratorio de la aplicación, pero no forma parte del "
        "método.")
    I.h("2.7 Componentes conexas y descriptores", 2)
    I.p("El etiquetado de componentes conexas con vecindad de 8 asigna un número a cada región de píxeles conectados. "
        "De cada región se obtienen área *A*, perímetro *P*, centroide e intensidad media. La circularidad")
    I.eq("C=4πA/P^2")
    I.p("vale 1 para un círculo y disminuye para formas alargadas o irregulares. Se usa para distinguir fuentes puntuales "
        "(luminarias, faros) de regiones extensas (fachadas o letreros iluminados).")
    I.h("2.8 Transformada Watershed", 2)
    I.p("Watershed trata la magnitud del gradiente como un relieve topográfico y lo «inunda» desde marcadores; las líneas "
        "donde se encuentran dos inundaciones son las fronteras entre regiones (Vincent y Soille, 1991). Con marcadores "
        "bien elegidos divide la imagen en cuencas homogéneas. En este proyecto se evaluó como alternativa: dividir el "
        "suelo en cuencas de iluminación y clasificar cada cuenca por su iluminación media.")
    I.h("2.9 Métricas de evaluación", 2)
    I.p("Con la clase *oscura* como positiva, VP, FP, FN y VN cuentan aciertos y errores. Se reportan:")
    I.eq('"Precisión"=VP/(VP+FP), "Sensibilidad"=VP/(VP+FN), "F1"=2VP/(2VP+FP+FN)')
    I.eq('κ=(p_o-p_e)/(1-p_e), "IoU"=VP/(VP+FP+FN)')
    I.p("donde *p_{o}* es la concordancia observada y *p_{e}* la esperada por azar (Cohen, 1960). Kappa y F1 son adecuados "
        "porque las clases están desbalanceadas: hay más celdas iluminadas que oscuras, y una exactitud simple premiaría "
        "decir siempre «iluminada».")

    # ================================================================ 3
    I.h("3. Variables del problema")
    I.p("Antes de diseñar el método se identificaron las variables que cambian la intensidad de un píxel sin que cambie "
        "la luz real, o al revés. La Tabla 1 resume su efecto y cómo las trata el proyecto.")
    I.tabla("Variables que afectan el resultado y su tratamiento.",
            ["Variable", "Efecto en la imagen", "Error típico", "Tratamiento en el proyecto"],
            [["Exposición automática, ISO, HDR, modo nocturno", "Escala o curva las intensidades de toda la foto", "FN (foto aclarada) o FP (foto oscurecida)", "No se puede corregir con una foto. Se cuantifica (E4) y se recomienda exposición fija."],
             ["Reflectancia y material", "Asfalto nuevo o pavimento mojado se ven oscuros con buena luz", "FP", "El paso bajo atenúa la textura fina; la confusión total no se resuelve (Figura 15)."],
             ["Humedad y reflejos", "Manchas especulares muy claras sobre el suelo", "FN locales", "Top-hat + exclusión de fuentes y reflejos."],
             ["Fuentes de luz, faros, letreros", "Píxeles saturados que elevan el promedio local", "FN", "Detección por saturación y top-hat; se excluyen del cálculo."],
             ["Niebla", "La dispersión aclara toda la escena", "FN", "Sin corrección; se reporta (Tabla 9)."],
             ["Sombras, vegetación, vehículos", "Oscuridad local que no se debe a falta de alumbrado", "FP", "ROI por polígono; la apertura elimina zonas pequeñas."],
             ["Perspectiva y distancia", "El suelo lejano ocupa pocos píxeles y se ve más oscuro", "FP lejanos", "ROI bajo el horizonte; área mínima de zona."],
             ["Ruido, compresión, desenfoque", "Granos, bloques JPEG, bordes suaves", "Máscaras fragmentadas", "Mediana 5 × 5 y paso bajo; robustez medida en E2 y E4."],
             ["Resolución", "Cambia la escala de los filtros", "Inconsistencia entre fotos", "Se normaliza a 960 px en el lado mayor."],
             ["Saturación", "Recorta la información en 255", "Fuentes mal medidas", "Se excluye; se reporta la fracción saturada."]],
            anchos=[1.45, 1.75, 1.1, 2.4])
    I.p("La conclusión de este análisis es que una fotografía permite afirmar que una región *se ve oscura*, no que *está "
        "físicamente mal iluminada*. Para lo segundo hacen falta mediciones con luxómetro o una cámara calibrada con "
        "exposición fija y conocida.")

    # ================================================================ 4
    I.h("4. Conjunto de datos")
    I.h("4.1 Fuentes y selección", 2)
    I.p("El equipo no cuenta con fotografías propias, así que el conjunto se formó con fotografías reales de Wikimedia "
        "Commons, descargadas con su API pública. Se hicieron 27 búsquedas temáticas (calles, callejones, avenidas, "
        "estacionamientos, pasos inferiores, niebla, nieve, en inglés y español) y solo se aceptaron archivos con licencia "
        "CC0, CC BY, CC BY-SA o de dominio público. Se descartaron conjuntos académicos como Dark Zurich y BDD100K porque "
        "sus licencias no permiten redistribuirlos dentro de la entrega, así como boletines gubernamentales e imágenes "
        "generadas por IA.")
    I.p("De 487 candidatas se revisaron visualmente todas en hojas de contactos y se descartaron fotos diurnas, "
        "interiores, duplicadas, muy editadas o sin suelo público visible. Se eligieron 80 buscando variedad de "
        "condiciones y se eliminó una copia en escala de grises, para quedar con 79 imágenes. El archivo "
        "*dataset/catalogo.csv* guarda para cada una el autor, la licencia, el enlace, la partición y una huella SHA-256.")
    I.figura(FIG / "f01_dataset.png", "Muestra del conjunto de datos por categoría de referencia. Fotografías de "
             "Wikimedia Commons; créditos en el Anexo D.", 6.3)
    I.tabla("Composición del conjunto por categoría de referencia y partición.",
            ["Categoría de referencia", "Desarrollo", "Prueba", "Total"],
            [["1. Iluminación aparente adecuada", 14, 28, 42], ["2. Parcial", 7, 15, 22],
             ["3. Deficiente", 5, 7, 12], ["4. Muy oscura", 1, 2, 3], ("__B__", "Total", 27, 52, 79)],
            anchos=[3.0, 1.1, 1.1, 1.1], alin="lrrr")
    I.p("Las condiciones más frecuentes son avenida (15 imágenes), luz de sodio (13), vehículos (13), faros (11), "
        "calle residencial (11), luz LED (9), suelo mojado (9), vegetación (8), crepúsculo (8), callejón (7), sendero (7) "
        "y estacionamiento (7). Hay además casos de niebla, nieve, ruido de sensor, desenfoque, vista elevada, una sola "
        "luminaria y un par de fotografías de la misma acera con distinta exposición. El conjunto no está balanceado: "
        "predominan las escenas bien iluminadas porque son las más comunes en Commons, y las categorías 3 y 4 tienen "
        "pocas imágenes.")
    I.h("4.2 Protocolo de anotación", 2)
    I.p("Anotar a mano el contorno exacto de cada zona oscura es lento y poco repetible, porque el paso de oscuro a "
        "iluminado es gradual. Se eligió una referencia por celdas: cada imagen se divide en una rejilla de 8 × 6 y cada "
        "celda se marca como D (suelo de uso público que se ve oscuro), I (suelo que se ve iluminado) o X (no evaluable: "
        "cielo, fachadas, vehículos, pasto o menos de la mitad de suelo). También se asignó una categoría a la escena. La "
        "anotación se hizo antes de ejecutar el algoritmo y no se modificó después; no se usó ninguna predicción del "
        "método como referencia. En total hay 359 celdas D y 809 celdas I.")
    I.p("Limitación importante: las 79 imágenes fueron anotadas por un solo anotador, el asistente de IA que preparó esta "
        "versión del proyecto, por inspección visual. No se midió el acuerdo entre anotadores. El equipo debe revisar al "
        "menos una muestra del conjunto de prueba y volver a ejecutar la evaluación (Anexo C).")
    I.h("4.3 Partición desarrollo/prueba", 2)
    I.p("La partición se hizo una sola vez, estratificada por categoría y con semilla fija (2026): 27 imágenes de "
        "desarrollo (431 celdas evaluables) y 52 de prueba (737 celdas). Las dos fotografías de la misma acera quedaron "
        "en la misma partición. Todas las decisiones del método se tomaron con desarrollo; prueba se usó una vez al final.")

    # ================================================================ 5
    I.h("5. Pipeline final")
    I.p("La Figura 2 resume el método y la Tabla 3 sus parámetros. La Figura 3 muestra cada etapa sobre una calle con "
        "una sola luminaria.")
    I.figura(FIG / "f00_diagrama.png", "Pipeline final. La detección de fuentes de luz produce una máscara que se "
             "excluye del cálculo de la iluminación aparente.")
    I.tabla("Etapas y parámetros del método final (congelados tras el ajuste con desarrollo).",
            ["Etapa", "Técnica del curso", "Parámetro"],
            [["1. Normalizar tamaño", "Interpolación por área", "Lado mayor 960 px"],
             ["2. Zona de análisis (ROI)", "Máscara lógica", "Horizonte 45 %, polígono o imagen completa"],
             ["3. Luminancia Y", "Operación punto a punto", "Pesos BT.601"],
             ["4. Reducción de ruido", "Filtro de mediana", "5 × 5"],
             ["5. Fuentes de luz y destellos", "Umbral de saturación, top-hat blanco, apertura, componentes conexas, circularidad, dilatación",
              "Y ≥ 240, o top-hat ≥ 60 con Y ≥ 180; área ≥ 6 px; puntual si C ≥ 0.55; dilatación con elipse de 19 px"],
             ["6. Iluminación aparente L", "Paso bajo gaussiano en Fourier, convolución normalizada", "σ = 4 px"],
             ["7. Umbral", "Umbral absoluto", "L ≤ 45"],
             ["8. Limpieza", "Apertura y cierre, filtrado por área", "Elipses de 5 y 11 px; zonas ≥ 0.3 % de la ROI"],
             ["9. Zonas e indicadores", "Componentes conexas, extracción de características", "Área, L media, posición, fracción oscura"],
             ["10. Categoría de la escena", "Cortes sobre la fracción oscura", "15 %, 30 %, 95 %"]],
            anchos=[1.6, 2.6, 2.5])
    I.figura(FIG / "f02_etapas.png", "Etapas del método sobre la fotografía n002 (calle con una sola luminaria). En la "
             "etapa 8, magenta indica la zona oscura (81.8 % del suelo válido).")
    I.h("5.1 Fuentes de luz", 2)
    I.p("Las luminarias, los faros y sus reflejos son los píxeles más claros de la escena, pero ocupan poca área. Si se "
        "promedian con el suelo, hacen que la zona alrededor parezca mejor iluminada de lo que se ve. El top-hat blanco con "
        "un disco de radio 15 px aísla los picos claros más pequeños que el disco; se unen con los píxeles casi saturados, "
        "se limpian con una apertura y se etiquetan. Cada componente se describe por su área y circularidad y se clasifica "
        "como puntual o extensa (Figura 4). Las componentes se dilatan y se excluyen del cálculo siguiente.")
    I.figura(FIG / "f07_fuentes.png", "Detección de fuentes de luz y reflejos en una avenida con pavimento mojado (n029): "
             "top-hat blanco, componentes detectadas y máscara de exclusión.")
    I.h("5.2 Iluminación aparente con Fourier", 2)
    I.p("La iluminación aparente *L* es un promedio gaussiano de *Y* que ignora los píxeles excluidos (convolución "
        "normalizada):")
    I.eq("L=(G_σ*(Y⋅W))/(G_σ*W)")
    I.p("donde *W* vale 1 en la zona válida y 0 fuera de ella. Así, el cielo, las fachadas fuera de la ROI y los destellos "
        "no contaminan la estimación sobre el suelo. Los dos productos de convolución se calculan en el dominio de "
        "Fourier. La Figura 5 muestra el espectro, el filtro y la comprobación numérica: la diferencia máxima entre el "
        "filtrado en frecuencia y el filtrado espacial con OpenCV es 0.011 niveles de gris.")
    I.figura(FIG / "f05_fourier.png", "Filtrado en el dominio de la frecuencia: espectro de magnitud de Y, función de "
             "transferencia H(u,v) con σ = 4 px, resultado y diferencia con la convolución espacial.")
    I.h("5.3 Umbral, morfología y zonas", 2)
    I.p("Un píxel de la zona válida es aparentemente oscuro si *L ≤ 45*. La apertura con una elipse de 5 px quita puntos "
        "aislados, el cierre con una elipse de 11 px une zonas separadas por marcas viales o grietas, y se descartan las "
        "componentes menores al 0.3 % de la zona de análisis. Cada componente restante es una zona oscura con área, "
        "porcentaje del suelo, iluminación media y posición. Los indicadores de la escena son la fracción oscura, la "
        "media y el percentil 10 de *L*, la uniformidad aparente *P10/media* y el número de fuentes de luz. La categoría "
        "de la escena se asigna con los cortes de la Tabla 3, ajustados en desarrollo.")

    # ================================================================ 6
    I.h("6. Experimentación y selección del método")
    I.h("6.1 Diseño experimental", 2)
    I.p("Los experimentos usan exactamente el mismo código que la aplicación. La unidad de evaluación es la celda: la ROI "
        "de evaluación es la unión de las celdas D e I de la referencia, y una celda se predice oscura si al menos la "
        "mitad de sus píxeles válidos está en la máscara oscura. La Tabla 4 resume los cinco experimentos.")
    I.tabla("Experimentos realizados.",
            ["Experimento", "Datos", "Pregunta"],
            [["E1. Ajuste", "Desarrollo", "¿Qué umbral, escala del paso bajo, filtro, preproceso y morfología funcionan mejor?"],
             ["E2. Estabilidad", "Desarrollo", "Entre variantes empatadas en E1, ¿cuál da una máscara estable ante ruido, JPEG y resolución?"],
             ["E3. Evaluación", "Prueba", "Desempeño del método congelado frente a alternativas; por condición, por imagen y por categoría."],
             ["E4. Robustez", "Prueba", "Cambio del resultado con ruido, compresión, desenfoque, resolución, brillo, gamma y contraste."],
             ["E5. Figuras", "Ambos", "Comparaciones visuales para el informe y la exposición."]],
            anchos=[1.4, 1.0, 4.3])
    I.p("La regla de selección se fijó antes de abrir prueba: el mayor F1 en desarrollo y, en empate (diferencia menor a "
        "0.01), la opción más simple. Como la métrica por celdas no distingue máscaras fragmentadas de máscaras "
        "coherentes, entre las variantes de filtrado, paso bajo y morfología se eligió la de mayor F1 cuya estabilidad "
        "(IoU medio entre la máscara original y la degradada) fuera al menos 0.98.")
    I.h("6.2 Método de umbralización", 2)
    I.p(f"La Figura 6 muestra el F1 en desarrollo en función del umbral fijo. El máximo está en *T = {t_mejor}* (F1 = {f1_mejor:.3f}). "
        "Con umbrales menores la precisión es alta pero se pierden zonas oscuras; con umbrales mayores aparecen falsos "
        "positivos. Otsu y Kapur quedaron muy por debajo porque eligen un umbral distinto en cada imagen: en una calle "
        "bien iluminada separan el suelo en «menos claro» y «más claro» y marcan como oscura una parte que no lo es, y en "
        "una calle oscura hacen lo contrario (Figuras 7 y 8).")
    I.figura(FIG / "g01_umbral.png", "F1, precisión y sensibilidad por celdas en desarrollo según el umbral fijo; "
             "referencias de Otsu y Kapur.", 5.2)
    filas = []
    for r in e1:
        if r["bloque"] == "A_umbral" and r["variante"] in ("fijo T=35", "fijo T=45", "fijo T=55", "fijo T=65", "otsu", "kapur",
                                                          "relativo 0.5·mediana", "relativo 0.7·mediana"):
            filas.append([r["variante"].replace("·", " × ").replace("otsu", "Otsu").replace("kapur", "Kapur").replace("fijo ", "Fijo ").replace("relativo", "Relativo"), f3(r["precision"]), f3(r["sensibilidad"]), f3(r["F1"]), f3(r["kappa"])])
    I.tabla("Comparación de métodos de umbralización sobre L (desarrollo, 431 celdas).",
            ["Umbral", "Precisión", "Sensibilidad", "F1", "Kappa"], filas,
            anchos=[2.4, 1.05, 1.05, 1.05, 1.05], alin="lrrrr")
    I.figura(FIG / "f03_histogramas.png", "Histogramas de L en una escena bien iluminada (n006) y en una deficiente "
             "(n002) con el umbral fijo, Otsu y Kapur. Los umbrales adaptativos se mueven con cada imagen.")
    I.figura(FIG / "f04_metodos.png", "Comparación visual de métodos en dos escenas (n006 y n024): umbral fijo, Otsu, "
             "Kapur, CLAHE con Otsu y ecualización con Otsu.")
    I.h("6.3 Transformaciones de intensidad, filtros y morfología", 2)
    filas = []
    etiquetas = {("D_preproceso", "ninguno"): "Sin preproceso (final)", ("D_preproceso", "ecualizacion"): "Ecualización + T = 45",
                 ("D_preproceso", "clahe"): "CLAHE + T = 45", ("D_preproceso", "gamma"): "Gamma 0.5 + T = 45",
                 ("G_combinado", "ecualizacion + otsu"): "Ecualización + Otsu", ("G_combinado", "clahe + otsu"): "CLAHE + Otsu",
                 ("C_filtro", "ninguno 1"): "Sin filtro", ("C_filtro", "mediana 5"): "Mediana 5 × 5 (final)",
                 ("C_filtro", "gaussiano 5"): "Gaussiano 5 × 5", ("C_filtro", "bilateral 7"): "Bilateral 7",
                 ("B_sigma", "sigma=0"): "Sin paso bajo (σ = 0)", ("B_sigma", "sigma=4"): "Paso bajo σ = 4 (final)",
                 ("B_sigma", "sigma=12"): "Paso bajo σ = 12", ("B_sigma", "sigma=32"): "Paso bajo σ = 32",
                 ("E_fuentes", "excluir=False"): "Sin excluir fuentes de luz",
                 ("F_morfologia", "apertura 1 / cierre 1"): "Sin morfología", ("F_morfologia", "apertura 9 / cierre 21"): "Apertura 9 / cierre 21"}
    for (b, v), nombre in etiquetas.items():
            r = next(x for x in e1 if x["bloque"] == b and x["variante"] == v)
            filas.append([nombre, f3(r["precision"]), f3(r["sensibilidad"]), f3(r["F1"])])
    I.tabla("Efecto de cada decisión del pipeline (desarrollo). Cada fila cambia una sola decisión respecto al método base.",
            ["Variante", "Precisión", "Sensibilidad", "F1"], filas,
            anchos=[3.1, 1.15, 1.15, 1.15], alin="lrrr")
    I.p(f"La ecualización, CLAHE y la corrección gamma reducen mucho el F1 ({e1v('D_preproceso', 'ecualizacion'):.2f}, "
        f"{e1v('D_preproceso', 'clahe'):.2f} y {e1v('D_preproceso', 'gamma'):.2f} con el mismo umbral) "
        "porque aclaran las sombras: son útiles para que una persona vea detalles, pero borran la diferencia de "
        "intensidad que el método necesita medir. Por eso no forman parte del pipeline y la aplicación las ofrece solo "
        f"como vista de «realce de sombras». Con Otsu tampoco funcionan ({e1v('G_combinado', 'ecualizacion + otsu'):.2f} y "
        f"{e1v('G_combinado', 'clahe + otsu'):.2f}).")
    I.p("Los filtros, la escala del paso bajo, la exclusión de fuentes y la morfología cambian poco el F1 por celdas "
        f"(entre {min(planos):.2f} y {max(planos):.2f}, salvo un paso bajo muy grande): una celda solo pregunta si la mayoría de sus píxeles es oscura, y esa decisión no cambia "
        "con detalles finos de la máscara. Para decidir entre ellas se usó E2.")
    I.h("6.4 Estabilidad de la máscara", 2)
    filas = [[r["variante"].replace("sigma ", "σ = "), f3(r["IoU_gauss8"]), f3(r["IoU_salpimienta2"]), f3(r["IoU_jpeg25"]), f3(r["IoU_mitad"]),
              f3(r["IoU_medio"]), f"{float(r['zonas_por_imagen']):.2f}"] for r in e2]
    I.tabla("Estabilidad de la máscara en desarrollo: IoU entre la máscara de la imagen original y la de la imagen "
            "degradada, y número medio de zonas oscuras por imagen.",
            ["Variante", "Ruido σ=8", "Sal y pim. 2 %", "JPEG 25", "Resol. 1/2", "IoU medio", "Zonas"], filas,
            anchos=[2.35, 0.72, 0.8, 0.7, 0.72, 0.72, 0.6], alin="lrrrrrr")
    v0, v4, v12 = "sin filtro, sigma 0, sin morfología", "mediana 5, sigma 4, morfología", "mediana 5, sigma 12, morfología"
    I.p(f"Sin filtro ni paso bajo, la máscara cambia más ante ruido y compresión (IoU medio {e2v(v0):.3f}) y se fragmenta "
        f"en más zonas ({e2v(v0, 'zonas_por_imagen'):.1f} por imagen). Con mediana 5 × 5 y paso bajo de σ = 4 el IoU medio "
        f"sube a {e2v(v4):.3f} con {e2v(v4, 'zonas_por_imagen'):.1f} zonas por imagen. Un paso bajo mayor (σ = 12) es "
        f"apenas más estable ({e2v(v12):.3f}), pero en E1 su F1 es menor ({e1v('B_sigma', 'sigma=12'):.3f} frente a "
        f"{e1v('B_sigma', 'sigma=4'):.3f}). Aplicando la regla declarada, el método final usa mediana 5 × 5, σ = 4 px, "
        f"apertura 5 y cierre 11. La variante sin paso bajo tiene un F1 algo mayor en desarrollo "
        f"({e1v('B_sigma', 'sigma=0'):.3f}) pero su máscara es menos estable (IoU {e2v('mediana 5, sigma 0, morfología'):.3f}); "
        f"en prueba se reporta como alternativa.")

    # ================================================================ 7
    I.h("7. Resultados en el conjunto de prueba")
    I.h("7.1 Comparación de métodos", 2)
    filas = []
    for r in comp:
        if r["conjunto"] != "prueba":
            continue
        nombre = r["metodo"].replace("Final: mediana + paso bajo (sigma 4) + T=45 + morfología", "Método final").replace("sigma", "σ")
        nombre = nombre.replace("Watershed (cuencas con L media <= T)", "Watershed (cuencas con L media ≤ T)")
        dev = next(x for x in comp if x["metodo"] == r["metodo"] and x["conjunto"] == "desarrollo")
        fila = [nombre, f3(r["precision"]), f3(r["sensibilidad"]), f3(r["especificidad"]), f3(r["F1"]), f3(r["kappa"]), f3(dev["F1"])]
        filas.append(("__B__", *fila) if nombre == "Método final" else fila)
    I.tabla("Resultados en prueba (52 imágenes, 737 celdas, 219 oscuras). La última columna repite el F1 en desarrollo "
            "para mostrar la diferencia de generalización.",
            ["Método", "Precisión", "Sensib.", "Especif.", "F1", "Kappa", "F1 desarr."], filas,
            anchos=[2.45, 0.75, 0.7, 0.72, 0.65, 0.68, 0.75], alin="lrrrrrr")
    I.p(f"El método final obtuvo en prueba precisión {fin_t['precision']:.2f}, sensibilidad {fin_t['sensibilidad']:.2f}, "
        f"especificidad {fin_t['especificidad']:.2f}, F1 {fin_t['F1']:.3f}, exactitud balanceada "
        f"{fin_t['exactitud_balanceada']:.2f} y kappa {fin_t['kappa']:.2f} (VP = {fin_t['TP']}, FP = {fin_t['FP']}, "
        f"FN = {fin_t['FN']}, VN = {fin_t['TN']}). Un kappa de {fin_t['kappa']:.2f} indica una concordancia sustancial con la referencia, "
        f"más allá del azar. El F1 bajó de {fin_d['F1']:.3f} en desarrollo a {fin_t['F1']:.3f} en prueba: hubo un "
        f"sobreajuste moderado del umbral, esperable con 27 imágenes de ajuste. El orden de los métodos se mantuvo: el "
        f"umbral fijo superó a todas las alternativas, y la variante sin paso bajo quedó prácticamente empatada "
        f"({cmp('Sin paso bajo'):.3f}), lo que confirma que el paso bajo aporta estabilidad más que exactitud.")
    I.figura(FIG / "g02_metodos.png", "F1 por celdas de cada método en el conjunto de prueba.", 5.4)
    m_h = e3["prueba_roi_horizonte"]
    I.p(f"La evaluación anterior usa como zona de análisis la unión de las celdas anotadas. Con la zona automática por "
        f"horizonte que usa la aplicación por omisión, el F1 en prueba fue {m_h['F1']:.3f} y kappa {m_h['kappa']:.2f}, "
        f"casi igual, porque las celdas evaluadas son las mismas; en la práctica el horizonte incluye fachadas y "
        f"vehículos, por lo que la aplicación recomienda trazar un polígono.")
    I.h("7.2 Watershed", 2)
    I.p("Watershed dividió el suelo en cuencas a partir de marcadores claros (L en el percentil 85 o más) y oscuros (la "
        "máscara final erosionada) sobre el gradiente de Sobel de *L*. Clasificar cuencas completas suaviza las fronteras "
        f"(Figura 10), pero en prueba obtuvo F1 = {cmp('Watershed'):.3f}, por debajo del método final: cuando una cuenca mezcla suelo oscuro "
        "y claro, su media decide toda la cuenca. Se conserva como herramienta de análisis en la aplicación.")
    I.figura(FIG / "f06_watershed.png", "Watershed sobre la iluminación aparente (n061): iluminación L, cuencas y cuencas "
             "clasificadas como oscuras (L media ≤ T).", 5.8)
    I.h("7.3 Resultados por condición", 2)
    filas = [[r["condicion"], r["imagenes"], r["celdas"], r["celdas_D"], f3(r["precision"]), f3(r["sensibilidad"]), f3(r["F1"])]
             for r in cond]
    I.tabla("Resultados en prueba por condición de la escena. Una imagen puede pertenecer a varias condiciones.",
            ["Condición", "Imágenes", "Celdas", "Celdas D", "Precisión", "Sensib.", "F1"], filas,
            anchos=[2.5, 0.75, 0.65, 0.72, 0.75, 0.7, 0.6], alin="lrrrrrr",
            nota="Las condiciones con pocas celdas D (nieve, 2; LED, 4) tienen un F1 muy incierto y no deben interpretarse como diferencias reales.")
    I.figura(FIG / "g04_condiciones.png", "F1 por condición en prueba, solo condiciones con al menos 5 celdas oscuras de referencia.", 5.4)
    I.p("El método funciona mejor en callejones (F1 0.84), escenas con luz natural residual (0.95), residenciales (0.71) "
        "y avenidas (0.70). Los peores casos son el pavimento mojado con reflejos (0.43), la vista elevada (0.52), el "
        "ruido o desenfoque (0.61) y la niebla (0.64). En niebla y ruido la sensibilidad cae a 0.45-0.50: la dispersión de "
        "la luz y la amplificación del sensor elevan la intensidad digital del suelo aunque a la vista se perciba oscuro.")
    I.h("7.4 Categoría de la escena", 2)
    conf = e3["categoria_confusion_filas_ref_cols_pred"]
    noms = ["1 Adecuada", "2 Parcial", "3 Deficiente", "4 Muy oscura"]
    I.tabla("Matriz de confusión de la categoría de la escena en prueba (filas: referencia; columnas: predicción).",
            ["Referencia \\ Predicción"] + noms,
            [[noms[i]] + conf[i] for i in range(4)], anchos=[1.9, 1.1, 1.1, 1.1, 1.1], alin="lcccc")
    rho = e3["spearman_fraccion_vs_categoria"]
    I.p(f"La categoría coincidió en {e3['categoria_exactitud'] * 100:.0f} % de las escenas de prueba y quedó a lo más a "
        f"una categoría de distancia en {e3['categoria_a_una_distancia'] * 100:.0f} %. La fracción oscura se correlaciona "
        f"con la categoría de referencia (Spearman ρ = {rho['rho']:.2f}, p = {rho['p']:.1e}). La categoría es, por tanto, "
        f"un indicador ordinal útil para ordenar escenas, pero no una clasificación precisa: la mayoría de los errores "
        f"está en la frontera entre «adecuada» y «parcial».")
    I.h("7.5 Robustez", 2)
    filas = [[r["degradacion"].replace("sigma", "σ").replace(" x", " ×"), f3(r["F1"]), f3(r["IoU_vs_original"]),
              f"{float(r['cambio_fraccion_pp']):+.1f}"] for r in rob]
    I.tabla("Robustez en prueba: F1 contra la referencia, IoU entre la máscara original y la degradada, y cambio medio "
            "de la fracción oscura en puntos porcentuales.",
            ["Degradación", "F1", "IoU vs. original", "Δ fracción oscura (pp)"], filas,
            anchos=[2.9, 0.9, 1.3, 1.6], alin="lrrr")
    I.figura(FIG / "g03_robustez.png", "IoU entre la máscara original y la degradada en prueba.", 5.4)
    I.p("El método es robusto ante ruido gaussiano, ruido sal y pimienta, compresión JPEG de calidad 20 y reducción de "
        "resolución a la mitad (IoU ≥ 0.96, F1 casi sin cambio). En cambio, cambiar la exposición modifica mucho el "
        "resultado: multiplicar el brillo por 0.7 aumenta la fracción oscura en 17.5 puntos porcentuales y por 1.4 la "
        "reduce en 8.6. Este comportamiento no es un error de programación: el método mide intensidad digital y una "
        "cámara con otra exposición produce otras intensidades. La Figura 13 lo muestra con dos fotografías reales de la "
        "misma acera.")
    I.figura(FIG / "f09_exposicion.png", "Dependencia de la exposición: dos fotografías de la misma acera tomadas con "
             "distinta exposición (n035 y n036) dan 5 % y 100 % de suelo oscuro; oscurecer n035 por 0.6 da 45.7 %.")

    # ================================================================ 8
    I.h("8. Interpretación: casos de éxito y de fallo")
    I.p("La Figura 14 muestra los tres mejores y los tres peores casos de prueba. En los aciertos (n063, paseo peatonal "
        "con LED; n065, calle con nieve; n069, estacionamiento al anochecer) el suelo tiene una iluminación que cambia "
        "lentamente y la cámara no amplificó la señal.")
    I.figura(FIG / "f08_exito_fallo.png", "Casos de éxito (arriba) y de fallo (abajo) en prueba.")
    I.p("Los tres fallos son falsos negativos, es decir, zonas que se ven oscuras pero que el método no marcó:")
    I.vineta("la cámara amplificó la señal y se ve mucho ruido; el suelo tiene intensidades por encima de 45 aunque "
             "visualmente sea oscuro.", "n014, paseo con luces decorativas: ")
    I.vineta("un reflector ilumina el estacionamiento desde lejos; el asfalto queda gris oscuro, con L media cercana a 59, "
             "por encima del umbral.", "n067, estacionamiento visto desde arriba: ")
    I.vineta("la niebla dispersa la luz de sodio y aclara uniformemente toda la escena.", "n056, calle con niebla: ")
    I.p("Los falsos positivos aparecen sobre todo con pavimento mojado y luces de vehículos: el asfalto mojado refleja la "
        "luz en una dirección y se ve negro fuera de los reflejos (n026). También hay falsos positivos por sombras de "
        "vehículos y árboles, que el método no puede distinguir de la falta de alumbrado.")
    I.p("La Figura 15 muestra el límite fundamental con una imagen sintética, construida a propósito para este fin y "
        "separada de las fotografías reales. En el caso A una franja recibe la mitad de luz; en el caso B la luz es "
        "uniforme y la franja refleja la mitad. Las dos imágenes son idénticas píxel a píxel (diferencia máxima 0), así "
        "que ningún método que use solo esa imagen puede distinguir entre poca luz y superficie oscura.")
    I.figura(FIG / "f10_reflectancia.png", "Demostración sintética (no es una fotografía): iluminación reducida frente a "
             "reflectancia reducida producen la misma imagen.")

    # ================================================================ 9
    I.h("9. Limitaciones")
    for neg, t in (
        ("Intensidad digital, no lux. ", "El resultado depende de la cámara, la exposición, el HDR y la edición. No permite "
         "verificar normas de alumbrado ni comparar calles fotografiadas con cámaras o ajustes distintos."),
        ("Reflectancia. ", "Un pavimento oscuro bien iluminado y uno claro mal iluminado pueden producir la misma imagen."),
        ("Referencia de un solo anotador. ", "La anotación la hizo el asistente de IA que preparó esta versión, sin acuerdo "
         "entre anotadores. Las métricas deben confirmarse cuando el equipo revise la referencia."),
        ("Tamaño del conjunto. ", "79 imágenes y solo 3 escenas «muy oscuras». Los intervalos de confianza de las métricas "
         "por condición son amplios."),
        ("Umbral global. ", "T = 45 se ajustó con fotografías de Commons, que suelen estar bien expuestas. Fotos de teléfonos "
         "en modo nocturno tienden a aclararse y producir falsos negativos."),
        ("Zona de análisis. ", "La zona por horizonte incluye fachadas, vehículos y vegetación; para resultados confiables "
         "hay que trazar el polígono del suelo."),
        ("Sombras. ", "La sombra de un vehículo o un árbol se marca como oscura aunque el alumbrado sea suficiente."),
        ("Niebla, ruido y reflejos. ", "Son las condiciones con más errores (Tabla 9)."),
    ):
        I.vineta(t, neg)
    I.p("Para obtener conclusiones físicas haría falta: una cámara con exposición, ISO y balance de blancos fijos; una "
        "calibración de su respuesta con un luxómetro o una carta de reflectancia conocida; y mediciones de referencia en "
        "campo.")

    # ================================================================ 10
    I.h("10. Funcionamiento de la aplicación")
    I.p("*Luz Urbana* es una aplicación de escritorio para Windows distribuida como un solo archivo ejecutable "
        "(LuzUrbana.exe, 87 MB, construido con PyInstaller). No requiere instalar Python. Usa exactamente el mismo módulo "
        "del pipeline que los experimentos. Se verificó abriendo el ejecutable en Windows 11 con una fotografía de ejemplo, "
        "ejecutando el análisis y revisando cada pestaña.")
    I.p("La pantalla principal está pensada para un usuario sin conocimientos de PDI: abrir una fotografía (o un ejemplo), "
        "elegir la zona de análisis (horizonte, polígono o imagen completa), pulsar «Analizar» y arrastrar el divisor "
        "para comparar el original con el resultado. A la derecha se muestran la categoría, el porcentaje de suelo "
        "oscuro, el número de zonas, la iluminación aparente media, las fuentes de luz y una advertencia sobre lo que "
        "el resultado no mide. «Exportar resultados» guarda las imágenes y un reporte JSON.")
    I.figura(REC / "gui_resultado.png", "Pantalla principal con el divisor entre original y resultado (n002).", 5.6)
    I.figura(REC / "gui_poligono.png", "Zona de análisis trazada con un polígono sobre la fotografía n061.", 5.6)
    I.p("Las herramientas académicas están separadas en pestañas: *Etapas del pipeline* muestra las ocho etapas y permite "
        "ampliarlas; *Histograma* muestra los histogramas de *Y* y *L* con los umbrales fijo, Otsu y Kapur; *Laboratorio "
        "PDI* permite comparar umbralizaciones, transformaciones de intensidad (gamma, ecualización, CLAHE), el espectro de "
        "Fourier, la morfología (erosión, dilatación, apertura, cierre, top-hat y black-hat), Watershed y la detección de "
        "fuentes de luz, y probar otros valores de T y σ; *Método y límites* resume el método y sus límites.")
    I.figura(REC / "gui_etapas.png", "Pestaña «Etapas del pipeline».", 5.6)
    I.figura(REC / "gui_lab_umbral.png", "Pestaña «Laboratorio PDI», comparación de umbralizaciones.", 5.6)

    # ================================================================ 11
    I.h("11. Aplicación en comunidades como Ecatepec")
    I.p("El método no se diseñó para una ciudad concreta y el conjunto de datos no contiene fotografías de Ecatepec. Sin "
        "embargo, en municipios con alta percepción de inseguridad, como Ecatepec de Morelos, podría servir como "
        "herramienta de priorización con el siguiente protocolo:")
    for t in ("Fotografiar cada calle o sendero con el mismo teléfono o cámara, con exposición, ISO y balance de blancos "
              "fijos (modo manual o profesional) y sin modo nocturno ni HDR, a la misma hora y desde la altura de una persona.",
              "Analizar cada foto con el polígono trazado sobre el suelo de uso público.",
              "Ordenar las calles por fracción oscura y por número y tamaño de zonas, y revisar en campo primero las de "
              "mayor fracción oscura.",
              "Confirmar con luxómetro en los puntos señalados antes de tomar decisiones de inversión o de mantenimiento.",
              "Repetir las fotografías después de una intervención para comparar con la misma cámara y los mismos ajustes."):
        I.vineta(t)
    I.p("Con exposición fija, la principal limitación del método (la dependencia de la exposición) se reduce, y las "
        "comparaciones entre calles se vuelven más justas. El resultado seguiría siendo una apariencia, útil para decidir "
        "dónde medir, no un sustituto de la medición.")

    # ================================================================ 12
    I.h("12. Conclusiones")
    I.p("Se desarrolló un método de PDI clásico, concreto y reproducible que marca las regiones del suelo que se ven "
        f"oscuras en fotografías nocturnas. Evaluado con 52 fotografías reales que no se usaron para ajustarlo, alcanzó "
        f"F1 = {fin_t['F1']:.2f} y kappa = {fin_t['kappa']:.2f} contra una referencia por celdas, y superó a Otsu, Kapur, "
        "CLAHE, la ecualización y Watershed.")
    I.p("La comparación experimental explica por qué. Los umbrales adaptativos (Otsu, Kapur) y las transformaciones que "
        "redistribuyen el histograma (ecualización, CLAHE, gamma) siempre encuentran una parte «oscura» y otra «clara» en "
        "cada imagen, de modo que pierden la información absoluta que el problema necesita. Un umbral absoluto sobre una "
        "iluminación aparente suavizada, con las fuentes de luz excluidas, conserva esa información. El filtro de mediana, "
        "el paso bajo calculado con Fourier y la morfología no cambian mucho la exactitud, pero hacen que la máscara sea "
        "estable ante ruido y compresión y que se divida en pocas zonas interpretables.")
    I.p("La conclusión más importante es sobre el alcance. Una fotografía permite decir qué partes del suelo *se ven* "
        "oscuras; no permite medir lux ni separar la falta de luz de una superficie oscura, y el resultado cambia con la "
        "exposición de la cámara. Con esas condiciones claras, el método y la aplicación son útiles para priorizar "
        "inspecciones del alumbrado público, en línea con la meta 11.7 del ODS 11.")
    I.p("Como trabajo futuro se propone: revisar la referencia con al menos dos anotadores del equipo y medir su acuerdo; "
        "ampliar el conjunto con más escenas muy oscuras y con fotografías tomadas con exposición fija; y calibrar una "
        "cámara con un luxómetro para relacionar *L* con la iluminancia en un caso de estudio.")

    # ================================================================ Referencias
    I.h("Referencias")
    refs = [
        "Bradski, G. (2000). The OpenCV Library. *Dr. Dobb’s Journal of Software Tools*, 25(11), 120-125.",
        "CIE. (2010). *Lighting of roads for motor and pedestrian traffic* (CIE 115:2010, 2.ª ed.). Commission Internationale de l’Éclairage.",
        "Cohen, J. (1960). A coefficient of agreement for nominal scales. *Educational and Psychological Measurement*, 20(1), 37-46. https://doi.org/10.1177/001316446002000104",
        "Gonzalez, R. C., y Woods, R. E. (2018). *Digital image processing* (4.ª ed.). Pearson.",
        "INEGI. (2026, 23 de enero). *Encuesta Nacional de Seguridad Pública Urbana (ENSU). Cuarto trimestre de 2025* (Comunicado de prensa 4/26). Instituto Nacional de Estadística y Geografía. https://www.inegi.org.mx/contenidos/saladeprensa/boletines/2026/ensu/ENSU2026_01_CP.pdf",
        "ITU-R. (2011). *Recommendation BT.601-7: Studio encoding parameters of digital television for standard 4:3 and wide-screen 16:9 aspect ratios*. International Telecommunication Union.",
        "Kapur, J. N., Sahoo, P. K., y Wong, A. K. C. (1985). A new method for gray-level picture thresholding using the entropy of the histogram. *Computer Vision, Graphics, and Image Processing*, 29(3), 273-285. https://doi.org/10.1016/0734-189X(85)90125-2",
        "Land, E. H., y McCann, J. J. (1971). Lightness and retinex theory. *Journal of the Optical Society of America*, 61(1), 1-11. https://doi.org/10.1364/JOSA.61.000001",
        "Naciones Unidas. (s. f.). *Objetivo 11: Lograr que las ciudades sean más inclusivas, seguras, resilientes y sostenibles*. Recuperado el 6 de diciembre de 2026, de https://www.un.org/sustainabledevelopment/es/cities/",
        "Otsu, N. (1979). A threshold selection method from gray-level histograms. *IEEE Transactions on Systems, Man, and Cybernetics*, 9(1), 62-66. https://doi.org/10.1109/TSMC.1979.4310076",
        "Secretaría de Energía. (2013). *NOM-013-ENER-2013, Eficiencia energética para sistemas de alumbrado en vialidades*. Diario Oficial de la Federación.",
        "Soille, P. (2003). *Morphological image analysis: Principles and applications* (2.ª ed.). Springer.",
        "Vincent, L., y Soille, P. (1991). Watersheds in digital spaces: An efficient algorithm based on immersion simulations. *IEEE Transactions on Pattern Analysis and Machine Intelligence*, 13(6), 583-598. https://doi.org/10.1109/34.87344",
        "Welsh, B. C., y Farrington, D. P. (2008). Effects of improved street lighting on crime. *Campbell Systematic Reviews*, 4(1), 1-51. https://doi.org/10.4073/csr.2008.13",
        "Wikimedia Commons. (2026). *Archivos con licencias libres* [Repositorio de medios]. Wikimedia Foundation. https://commons.wikimedia.org",
        "Zuiderveld, K. (1994). Contrast limited adaptive histogram equalization. En P. S. Heckbert (Ed.), *Graphics gems IV* (pp. 474-485). Academic Press.",
    ]
    for r in refs:
        par = I.d.add_paragraph()
        par.paragraph_format.left_indent = Inches(0.4)
        par.paragraph_format.first_line_indent = Inches(-0.4)
        par.paragraph_format.space_after = Pt(6)
        I._texto(par, r)

    # ================================================================ Anexos
    I.salto()
    I.h("Anexo A. Estructura del proyecto y reproducción")
    I.tabla("Contenido de la entrega.",
            ["Carpeta", "Contenido"],
            [["app/", "Código de la aplicación: iluminacion/ (pipeline y umbrales), interfaz.py (GUI), ejemplos/ y recursos/."],
             ["ejecutable/", "LuzUrbana.exe para Windows."],
             ["dataset/", "79 imágenes, catalogo.csv (fuentes, licencias, partición, SHA-256), anotaciones/celdas.txt, DATASET.md, ANOTACION.md."],
             ["experimentos/", "e1–e5 y comun.py; resultados/ con CSV, JSON y figuras."],
             ["pruebas/", "Ocho pruebas unitarias del software."],
             ["herramientas/", "Descarga de candidatas, armado del conjunto, hojas de anotación y generación de este informe."],
             ["informe/, presentacion/, bitacora/", "Informe (Word y PDF), presentación editable y bitácora."]],
            anchos=[1.8, 4.9])
    I.p("Para reproducir los resultados: instalar las dependencias de *requirements.txt* (Python 3.12) y ejecutar, desde "
        "*experimentos/*, los scripts e1 a e5 en orden. Los resultados se escriben en *experimentos/resultados/*. El "
        "README de la raíz describe también cómo reconstruir el ejecutable.")
    I.h("Anexo B. Pruebas unitarias y validación experimental")
    I.p("Las pruebas unitarias comprueban que el software hace lo que dice, no que el método sea correcto en fotografías "
        "reales. Verifican que Otsu coincide con la implementación de OpenCV, que Kapur separa dos modos, que el histograma "
        "suma el número de píxeles, que una escena sintética mitad oscura se detecta, que una escena iluminada no produce "
        "zonas, que el filtrado en Fourier equivale al gaussiano espacial, que una fuente circular tiene circularidad alta "
        "y que la zona por polígono funciona. Las ocho pruebas pasan. La validación del método es la de las secciones 6 y 7.")
    I.h("Anexo C. Revisión pendiente de la referencia")
    I.p("Procedimiento sugerido para que el equipo confirme las métricas: (1) cada integrante revisa de forma "
        "independiente las hojas de rejilla de 10 imágenes de prueba elegidas al azar, siguiendo *dataset/ANOTACION.md*; "
        "(2) se calcula el kappa entre anotadores con la función *metricas* de *experimentos/comun.py*; (3) las "
        "discrepancias se discuten y se corrige *celdas.txt*; (4) se vuelve a ejecutar *e3_evaluacion_prueba.py* sin "
        "cambiar los parámetros del método, y se actualizan las cifras de este informe.")
    I.h("Anexo D. Créditos de las fotografías mostradas")
    cat = {r["id"]: r for r in csv.DictReader(open(RAIZ / "dataset" / "catalogo.csv", encoding="utf-8"))}
    ids = set()
    filas_cat = list(cat.values())
    for c in (1, 2, 3, 4):
        grupo = [f["id"] for f in filas_cat if int(f["categoria_referencia"]) == c]
        ids.update(grupo[:: max(1, len(grupo) // 6)][:6])
    ids.update(["n002", "n006", "n024", "n029", "n061", "n063", "n065", "n069", "n014", "n067", "n056", "n035", "n036"])
    filas = [[i, cat[i]["autor"], cat[i]["licencia"], cat[i]["titulo_commons"]] for i in sorted(ids)]
    I.tabla("Fotografías de Wikimedia Commons que aparecen en las figuras. Cada archivo se consulta en "
            "https://commons.wikimedia.org/wiki/ seguido de su título (enlaces completos en dataset/catalogo.csv).",
            ["Id", "Autor", "Licencia", "Título en Commons"], filas, anchos=[0.55, 1.65, 1.1, 3.4])


def main():
    I = Informe()
    portada(I)
    indice(I)
    cuerpo(I)
    pie_de_pagina(I)
    SALIDA.parent.mkdir(exist_ok=True)
    I.d.save(SALIDA)
    print("Guardado", SALIDA, "figuras:", I.nfig, "tablas:", I.ntab, "ecuaciones:", I.neq)


if __name__ == "__main__":
    main()
