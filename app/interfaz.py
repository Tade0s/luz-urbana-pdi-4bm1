"""Aplicación de escritorio: Luz Urbana · regiones aparentemente oscuras en fotografías nocturnas.

Ejecutar:  python app/interfaz.py      (o el ejecutable LuzUrbana.exe)
La operación simple está en la pestaña "Resultado". Las demás pestañas muestran las etapas,
histogramas y experimentos de PDI que sustentan el resultado.
"""
from __future__ import annotations

import json
import os
import sys
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk
import cv2
import matplotlib
import numpy as np
from PIL import Image, ImageTk

matplotlib.use("TkAgg")
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg  # noqa: E402
from matplotlib.figure import Figure  # noqa: E402

BASE = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
sys.path.insert(0, str(BASE))
from iluminacion import pipeline, umbrales  # noqa: E402

# ---------------------------------------------------------------- identidad visual
ASFALTO = "#1c1e23"      # fondo
CALZADA = "#25282f"      # superficies
BORDE = "#3a3e48"
TEXTO = "#ebe8e1"
TENUE = "#9aa0a8"
SODIO = "#f2a33a"        # acento: luz de sodio
MAGENTA = "#e04fd0"      # zonas oscuras (mismo color que en la imagen)
LED = "#7cc4ff"
CAT_COLOR = {1: "#6cc08b", 2: "#e7c35a", 3: "#f08a4b", 4: "#d9534f"}
TITULO = "Bahnschrift"
CUERPO = "Segoe UI"

ETAPAS = [
    ("original", "Fotografía", "Imagen redimensionada a 960 px en su lado mayor."),
    ("roi", "Zona de análisis", "Solo se evalúa el suelo: lo demás se oscurece."),
    ("y", "Luminancia Y", "Y = 0.299R + 0.587G + 0.114B, operación punto a punto."),
    ("yf", "Mediana 5×5", "Quita ruido impulsivo y de compresión sin borrar bordes."),
    ("fuentes", "Fuentes de luz", "Saturación y top-hat blanco; se excluyen con dilatación."),
    ("L", "Iluminación aparente L", "Paso bajo gaussiano calculado con la FFT (σ = 4 px)."),
    ("umbral", "Umbral L ≤ T", "Píxeles cuya iluminación aparente no supera T = 45."),
    ("final", "Morfología y zonas", "Apertura, cierre y componentes conexas numeradas."),
]


def leer(ruta: str) -> np.ndarray | None:
    datos = np.fromfile(ruta, np.uint8)
    return cv2.imdecode(datos, cv2.IMREAD_COLOR)


def a_pil(img: np.ndarray) -> Image.Image:
    if img.ndim == 2:
        return Image.fromarray(img)
    return Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))


def ajustar(pil: Image.Image, w: int, h: int) -> Image.Image:
    s = min(w / pil.width, h / pil.height)
    return pil.resize((max(1, int(pil.width * s)), max(1, int(pil.height * s))), Image.LANCZOS)


class Visor(tk.Canvas):
    """Lienzo con comparación deslizable original | resultado y edición de polígono."""

    def __init__(self, master, app):
        super().__init__(master, bg=ASFALTO, highlightthickness=0, cursor="arrow")
        self.app = app
        self.izq = None   # imagen BGR mostrada a la izquierda del divisor
        self.der = None
        self.divisor = 0.5
        self._foto = None
        self._geo = (0, 0, 1.0)  # x0, y0, escala
        self.bind("<Configure>", lambda e: self.dibujar())
        self.bind("<Button-1>", self._clic)
        self.bind("<B1-Motion>", self._arrastre)

    def mostrar(self, izq, der=None):
        self.izq, self.der = izq, der
        self.dibujar()

    def dibujar(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        if self.izq is None:
            self.create_text(w / 2, h / 2 - 14, text="Abre una fotografía nocturna de una calle",
                             fill=TEXTO, font=(TITULO, 18))
            self.create_text(w / 2, h / 2 + 16, text="o elige uno de los ejemplos incluidos.",
                             fill=TENUE, font=(CUERPO, 11))
            return
        img = self.izq
        if self.der is not None:
            x = int(self.divisor * img.shape[1])
            img = np.concatenate([self.izq[:, :x], self.der[:, x:]], axis=1)
        pil = a_pil(img)
        s = min(w / pil.width, h / pil.height)
        vis = pil.resize((max(1, int(pil.width * s)), max(1, int(pil.height * s))), Image.LANCZOS)
        x0, y0 = (w - vis.width) // 2, (h - vis.height) // 2
        self._geo = (x0, y0, s)
        self._foto = ImageTk.PhotoImage(vis)
        self.create_image(x0, y0, image=self._foto, anchor="nw")
        if self.der is not None:
            xd = x0 + self.divisor * vis.width
            self.create_line(xd, y0, xd, y0 + vis.height, fill=SODIO, width=2)
            yc = y0 + vis.height / 2
            self.create_oval(xd - 13, yc - 13, xd + 13, yc + 13, fill=SODIO, outline=ASFALTO, width=2)
            self.create_text(xd, yc, text="⇔", fill=ASFALTO, font=(CUERPO, 11, "bold"))
            self.create_text(x0 + 10, y0 + 10, text="Original", anchor="nw", fill=TEXTO, font=(CUERPO, 10, "bold"))
            self.create_text(x0 + vis.width - 10, y0 + 10, text="Resultado", anchor="ne", fill=TEXTO, font=(CUERPO, 10, "bold"))
        pts = self.app.poligono
        if self.app.modo_roi.get() == "Polígono" and pts:
            coords = []
            for px, py in pts:
                cx, cy = x0 + px * vis.width, y0 + py * vis.height
                coords += [cx, cy]
                self.create_oval(cx - 4, cy - 4, cx + 4, cy + 4, fill=SODIO, outline="")
            if len(pts) >= 2:
                self.create_line(*coords, *(coords[:2] if self.app.poligono_cerrado else []), fill=SODIO, width=2)

    def _a_imagen(self, ev):
        x0, y0, s = self._geo
        if self.izq is None:
            return None
        h, w = self.izq.shape[:2]
        px, py = (ev.x - x0) / (w * s), (ev.y - y0) / (h * s)
        return (px, py) if 0 <= px <= 1 and 0 <= py <= 1 else None

    def _clic(self, ev):
        p = self._a_imagen(ev)
        if p is None:
            return
        if self.app.modo_roi.get() == "Polígono" and not self.app.poligono_cerrado:
            self.app.poligono.append(p)
            self.app.actualizar_estado_poligono()
            self.dibujar()
        elif self.der is not None:
            self.divisor = p[0]
            self.dibujar()

    def _arrastre(self, ev):
        p = self._a_imagen(ev)
        editando = self.app.modo_roi.get() == "Polígono" and not self.app.poligono_cerrado
        if p is not None and self.der is not None and not editando:
            self.divisor = p[0]
            self.dibujar()


class Tarjeta(ctk.CTkFrame):
    def __init__(self, master, titulo):
        super().__init__(master, fg_color=CALZADA, corner_radius=6)
        self.valor = ctk.CTkLabel(self, text="–", font=(TITULO, 26), text_color=TEXTO, anchor="w")
        self.valor.pack(fill="x", padx=14, pady=(10, 0))
        ctk.CTkLabel(self, text=titulo, font=(CUERPO, 11), text_color=TENUE, anchor="w").pack(fill="x", padx=14, pady=(0, 10))


class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        ctk.set_appearance_mode("dark")
        self.title(f"Luz Urbana {pipeline.PARAMETROS['version']} · regiones aparentemente oscuras")
        # Ajusta la ventana al área visible (pantallas de 1080 px con barra de tareas).
        ancho = min(1440, self.winfo_screenwidth() - 40)
        alto = min(880, self.winfo_screenheight() - 110)
        self.geometry(f"{ancho}x{alto}+{max((self.winfo_screenwidth() - ancho) // 2, 0)}+10")
        self.minsize(min(1180, ancho), min(700, alto))
        self.configure(fg_color=ASFALTO)
        icono = BASE / "recursos" / "icono.ico"
        if icono.exists():
            try:
                self.iconbitmap(str(icono))
            except tk.TclError:
                pass
        self.img = None
        self.nombre = ""
        self.res = None
        self.poligono: list[tuple[float, float]] = []
        self.poligono_cerrado = False
        self.params_lab: dict = {}
        self.modo_roi = tk.StringVar(value="Horizonte")
        self.vista = tk.StringVar(value="Comparar")
        self._miniaturas = []
        self._construir()

    # ----------------------------------------------------------------- estructura
    def _construir(self):
        barra = ctk.CTkFrame(self, fg_color=ASFALTO, height=64)
        barra.pack(fill="x", padx=20, pady=(14, 4))
        ctk.CTkLabel(barra, text="Luz Urbana", font=(TITULO, 26), text_color=SODIO).pack(side="left")
        ctk.CTkLabel(barra, text="  regiones aparentemente oscuras en fotografías nocturnas",
                     font=(CUERPO, 13), text_color=TENUE).pack(side="left", pady=(8, 0))
        self.b_exportar = ctk.CTkButton(barra, text="Exportar resultados", width=150, fg_color=CALZADA,
                                        hover_color=BORDE, border_width=1, border_color=BORDE,
                                        command=self.exportar, state="disabled")
        self.b_exportar.pack(side="right", padx=(8, 0))
        self.b_analizar = ctk.CTkButton(barra, text="Analizar", width=120, fg_color=SODIO, hover_color="#d98d27",
                                        text_color=ASFALTO, font=(CUERPO, 13, "bold"), command=self.analizar,
                                        state="disabled")
        self.b_analizar.pack(side="right", padx=(8, 0))
        ejemplos = sorted(p.name for p in (BASE / "ejemplos").glob("*.jpg"))
        self.m_ejemplos = ctk.CTkOptionMenu(barra, values=ejemplos or ["(sin ejemplos)"], width=130,
                                            fg_color=CALZADA, button_color=BORDE, button_hover_color=BORDE,
                                            command=self.abrir_ejemplo)
        self.m_ejemplos.set("Ejemplos")
        self.m_ejemplos.pack(side="right", padx=(8, 0))
        ctk.CTkButton(barra, text="Abrir fotografía", width=140, fg_color=CALZADA, hover_color=BORDE,
                      border_width=1, border_color=BORDE, command=self.abrir).pack(side="right")

        self.tabs = ctk.CTkTabview(self, fg_color=ASFALTO, segmented_button_fg_color=CALZADA,
                                   segmented_button_selected_color=BORDE,
                                   segmented_button_selected_hover_color=BORDE,
                                   segmented_button_unselected_color=CALZADA, text_color=TEXTO,
                                   anchor="w", command=self._al_cambiar_pestana)
        self.tabs.pack(fill="both", expand=True, padx=14, pady=(0, 12))
        for t in ("Resultado", "Etapas del pipeline", "Histograma", "Laboratorio PDI", "Método y límites"):
            self.tabs.add(t)
        self._tab_resultado(self.tabs.tab("Resultado"))
        self._tab_etapas(self.tabs.tab("Etapas del pipeline"))
        self._tab_histograma(self.tabs.tab("Histograma"))
        self._tab_laboratorio(self.tabs.tab("Laboratorio PDI"))
        self._tab_metodo(self.tabs.tab("Método y límites"))

    def _tab_resultado(self, t):
        t.grid_columnconfigure(0, weight=1)
        t.grid_rowconfigure(0, weight=1)
        izq = ctk.CTkFrame(t, fg_color=ASFALTO)
        izq.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
        self.visor = Visor(izq, self)
        self.visor.pack(fill="both", expand=True)
        pie = ctk.CTkFrame(izq, fg_color=ASFALTO)
        pie.pack(fill="x", pady=(8, 0))
        ctk.CTkLabel(pie, text="Ver", text_color=TENUE).pack(side="left", padx=(0, 8))
        ctk.CTkSegmentedButton(pie, values=["Comparar", "Resultado", "Mapa de iluminación", "Realce de sombras"],
                               variable=self.vista, command=lambda _: self._refrescar_visor(),
                               selected_color=BORDE, unselected_color=CALZADA, fg_color=CALZADA).pack(side="left")
        self.leyenda = ctk.CTkLabel(pie, text="", text_color=TENUE, font=(CUERPO, 11))
        self.leyenda.pack(side="right")

        der = ctk.CTkScrollableFrame(t, width=340, fg_color=ASFALTO)
        der.grid(row=0, column=1, sticky="ns")
        ctk.CTkLabel(der, text="Zona de análisis", font=(TITULO, 16), text_color=TEXTO, anchor="w").pack(fill="x", pady=(0, 6))
        self.seg_roi = ctk.CTkSegmentedButton(der, values=["Horizonte", "Polígono", "Imagen completa"],
                                              variable=self.modo_roi, command=self._cambio_roi, selected_color=BORDE,
                                              unselected_color=CALZADA, fg_color=CALZADA)
        self.seg_roi.pack(fill="x")
        self.f_horizonte = ctk.CTkFrame(der, fg_color=ASFALTO)
        self.f_horizonte.pack(fill="x", pady=(8, 0))
        self.l_horizonte = ctk.CTkLabel(self.f_horizonte, text="Se analiza por debajo del 45 % de la altura",
                                        text_color=TENUE, font=(CUERPO, 11), anchor="w")
        self.l_horizonte.pack(fill="x")
        self.s_horizonte = ctk.CTkSlider(self.f_horizonte, from_=0.1, to=0.9, number_of_steps=80,
                                         button_color=SODIO, progress_color=BORDE, command=self._mover_horizonte)
        self.s_horizonte.set(pipeline.PARAMETROS["horizonte"])
        self.s_horizonte.pack(fill="x", pady=(2, 0))
        self.f_poligono = ctk.CTkFrame(der, fg_color=ASFALTO)
        self.l_poligono = ctk.CTkLabel(self.f_poligono, text="Haz clic sobre la imagen para marcar el contorno del suelo.",
                                       text_color=TENUE, font=(CUERPO, 11), anchor="w", justify="left", wraplength=320)
        self.l_poligono.pack(fill="x")
        fb = ctk.CTkFrame(self.f_poligono, fg_color=ASFALTO)
        fb.pack(fill="x", pady=(4, 0))
        ctk.CTkButton(fb, text="Cerrar contorno", width=150, fg_color=CALZADA, hover_color=BORDE,
                      command=self.cerrar_poligono).pack(side="left")
        ctk.CTkButton(fb, text="Borrar", width=80, fg_color=CALZADA, hover_color=BORDE,
                      command=self.borrar_poligono).pack(side="left", padx=6)

        ctk.CTkLabel(der, text="Lectura de la escena", font=(TITULO, 16), text_color=TEXTO, anchor="w").pack(fill="x", pady=(18, 6))
        self.chip = ctk.CTkLabel(der, text="Sin analizar", font=(TITULO, 17), corner_radius=6, fg_color=CALZADA,
                                 text_color=TENUE, height=44)
        self.chip.pack(fill="x")
        grid = ctk.CTkFrame(der, fg_color=ASFALTO)
        grid.pack(fill="x", pady=(8, 0))
        grid.grid_columnconfigure((0, 1), weight=1)
        self.tarjetas = {}
        for k, (clave, tit) in enumerate((("porcentaje", "del suelo se ve oscuro"), ("zonas", "zonas oscuras"),
                                          ("L", "iluminación aparente media (0-255)"), ("fuentes", "regiones brillantes"))):
            c = Tarjeta(grid, tit)
            c.grid(row=k // 2, column=k % 2, sticky="nsew", padx=(0 if k % 2 == 0 else 4, 4 if k % 2 == 0 else 0), pady=4)
            self.tarjetas[clave] = c
        self.t_zonas = ctk.CTkLabel(der, text="", font=(CUERPO, 12), text_color=TEXTO, anchor="w", justify="left")
        self.t_zonas.pack(fill="x", pady=(10, 0))
        ctk.CTkLabel(der, text=("Magenta: zona aparentemente oscura. Amarillo: fuente de luz o reflejo, excluido "
                                "del cálculo. Contorno cian: zona de análisis.\n\nEl resultado describe cómo se ve "
                                "el suelo en esta fotografía. No mide lux ni verifica normas de alumbrado: la "
                                "exposición de la cámara cambia el resultado."),
                     font=(CUERPO, 11), text_color=TENUE, anchor="w", justify="left", wraplength=320).pack(fill="x", pady=(12, 0))

    def _tab_etapas(self, t):
        self.f_etapas = ctk.CTkScrollableFrame(t, fg_color=ASFALTO)
        self.f_etapas.pack(fill="both", expand=True)
        for c in range(4):
            self.f_etapas.grid_columnconfigure(c, weight=1)
        self.etapa_widgets = []
        for k, (clave, tit, desc) in enumerate(ETAPAS):
            f = ctk.CTkFrame(self.f_etapas, fg_color=CALZADA, corner_radius=6)
            f.grid(row=k // 4, column=k % 4, sticky="nsew", padx=6, pady=6)
            ctk.CTkLabel(f, text=f"{k + 1}. {tit}", font=(TITULO, 15), text_color=TEXTO, anchor="w").pack(fill="x", padx=12, pady=(10, 0))
            img = ctk.CTkLabel(f, text="Analiza una imagen para ver esta etapa", text_color=TENUE, height=200)
            img.pack(fill="both", expand=True, padx=12, pady=6)
            img.bind("<Button-1>", lambda e, c=clave, ti=tit: self._ampliar_etapa(c, ti))
            ctk.CTkLabel(f, text=desc, font=(CUERPO, 11), text_color=TENUE, anchor="w", justify="left",
                         wraplength=300).pack(fill="x", padx=12, pady=(0, 10))
            self.etapa_widgets.append((clave, img))
        ctk.CTkLabel(self.f_etapas, text="Haz clic en una etapa para verla en grande.", text_color=TENUE).grid(
            row=2, column=0, columnspan=4, pady=8)

    def _tab_histograma(self, t):
        self.fig_hist = Figure(figsize=(10, 5), facecolor=ASFALTO)
        self.canvas_hist = FigureCanvasTkAgg(self.fig_hist, master=t)
        self.canvas_hist.get_tk_widget().pack(fill="both", expand=True)

    def _tab_laboratorio(self, t):
        sup = ctk.CTkFrame(t, fg_color=ASFALTO)
        sup.pack(fill="x")
        self.lab_modo = tk.StringVar(value="Umbralización")
        ctk.CTkSegmentedButton(sup, values=["Umbralización", "Intensidad", "Fourier", "Morfología", "Watershed", "Fuentes de luz"],
                               variable=self.lab_modo, command=lambda _: self.dibujar_lab(), selected_color=BORDE,
                               unselected_color=CALZADA, fg_color=CALZADA).pack(side="left")
        par = ctk.CTkFrame(t, fg_color=ASFALTO)
        par.pack(fill="x", pady=(8, 0))
        self.l_T = ctk.CTkLabel(par, text="T = 45", width=70, text_color=TEXTO)
        self.l_T.pack(side="left")
        self.s_T = ctk.CTkSlider(par, from_=10, to=120, number_of_steps=110, width=220, button_color=SODIO,
                                 progress_color=BORDE, command=lambda v: self.l_T.configure(text=f"T = {int(v)}"))
        self.s_T.set(pipeline.PARAMETROS["umbral_fijo"])
        self.s_T.pack(side="left")
        self.l_S = ctk.CTkLabel(par, text="σ = 4", width=70, text_color=TEXTO)
        self.l_S.pack(side="left", padx=(16, 0))
        self.s_S = ctk.CTkSlider(par, from_=0, to=30, number_of_steps=30, width=200, button_color=SODIO,
                                 progress_color=BORDE, command=lambda v: self.l_S.configure(text=f"σ = {int(v)}"))
        self.s_S.set(pipeline.PARAMETROS["sigma_iluminacion"])
        self.s_S.pack(side="left")
        ctk.CTkButton(par, text="Probar parámetros", width=150, fg_color=CALZADA, hover_color=BORDE,
                      command=self.probar_parametros).pack(side="left", padx=(16, 6))
        ctk.CTkButton(par, text="Restablecer", width=110, fg_color=CALZADA, hover_color=BORDE,
                      command=self.restablecer_parametros).pack(side="left")
        self.l_lab = ctk.CTkLabel(par, text="", text_color=TENUE, font=(CUERPO, 11))
        self.l_lab.pack(side="left", padx=12)
        self.fig_lab = Figure(figsize=(10, 5.4), facecolor=ASFALTO)
        self.canvas_lab = FigureCanvasTkAgg(self.fig_lab, master=t)
        self.canvas_lab.get_tk_widget().pack(fill="both", expand=True, pady=(6, 0))
        self.l_lab_nota = ctk.CTkLabel(t, text="", text_color=TENUE, font=(CUERPO, 11), anchor="w", justify="left", wraplength=1300)
        self.l_lab_nota.pack(fill="x")

    def _tab_metodo(self, t):
        caja = ctk.CTkTextbox(t, fg_color=CALZADA, text_color=TEXTO, font=(CUERPO, 13), wrap="word")
        caja.pack(fill="both", expand=True, padx=40, pady=10)
        texto = (BASE / "recursos" / "metodo.txt")
        caja.insert("1.0", texto.read_text(encoding="utf-8") if texto.exists() else "")
        caja.configure(state="disabled")

    # ----------------------------------------------------------------- acciones
    def abrir(self):
        ruta = filedialog.askopenfilename(title="Selecciona una fotografía",
                                          filetypes=[("Imágenes", "*.jpg *.jpeg *.png *.bmp *.tif *.tiff *.webp"), ("Todos", "*.*")])
        if ruta:
            self._cargar(ruta)

    def abrir_ejemplo(self, nombre):
        ruta = BASE / "ejemplos" / nombre
        if ruta.exists():
            self._cargar(str(ruta))

    def _cargar(self, ruta):
        img = leer(ruta)
        if img is None:
            messagebox.showerror("No se pudo abrir", "El archivo no es una imagen compatible (JPG, PNG, BMP, TIFF o WEBP).")
            return
        self.img = pipeline.redimensionar(img, pipeline.PARAMETROS["lado_max"])
        self.nombre = Path(ruta).stem
        self.res = None
        self.borrar_poligono(redibujar=False)
        self.b_analizar.configure(state="normal")
        self.b_exportar.configure(state="disabled")
        self.chip.configure(text="Sin analizar", fg_color=CALZADA, text_color=TENUE)
        for c in self.tarjetas.values():
            c.valor.configure(text="–")
        self.t_zonas.configure(text="")
        self.tabs.set("Resultado")
        self._refrescar_visor()
        self.after(50, self.analizar)

    def _roi_actual(self):
        modo = self.modo_roi.get()
        if modo == "Imagen completa":
            return np.ones(self.img.shape[:2], bool), None
        if modo == "Polígono" and self.poligono_cerrado and len(self.poligono) >= 3:
            return None, list(self.poligono)
        return pipeline.roi_horizonte(self.img.shape, float(self.s_horizonte.get())), None

    def analizar(self, **extra):
        if self.img is None:
            return
        if self.modo_roi.get() == "Polígono" and not self.poligono_cerrado:
            messagebox.showinfo("Falta el contorno", "Marca al menos tres puntos y pulsa «Cerrar contorno», "
                                "o elige «Horizonte».")
            return
        self.configure(cursor="watch")
        self.update_idletasks()
        roi, pol = self._roi_actual()
        params = {**self.params_lab, **extra}
        self.res = pipeline.analizar(self.img, roi=roi, poligono=pol, **params)
        self.configure(cursor="")
        self._mostrar_resultado()

    def _mostrar_resultado(self):
        r = self.res
        ind = r.indicadores
        cat = ind["categoria"]
        self.chip.configure(text=ind["categoria_texto"], fg_color=CAT_COLOR[cat], text_color=ASFALTO)
        self.tarjetas["porcentaje"].valor.configure(text=f"{ind['porcentaje_oscuro']:.0f} %")
        self.tarjetas["zonas"].valor.configure(text=str(ind["zonas_oscuras"]))
        self.tarjetas["L"].valor.configure(text=f"{ind['L_media']:.0f}")
        self.tarjetas["fuentes"].valor.configure(text=str(ind["fuentes_luz"]))
        lineas = []
        for z in r.zonas[:6]:
            lineas.append(f"Zona {z['id']}:  {z['porcentaje_roi']:.1f} % del suelo · L media {z['L_media']:.0f}")
        if len(r.zonas) > 6:
            lineas.append(f"… y {len(r.zonas) - 6} zonas más pequeñas")
        if not r.zonas:
            lineas.append("No hay zonas por debajo del umbral.")
        self.t_zonas.configure(text="\n".join(lineas))
        modif = "  ·  parámetros de laboratorio activos" if self.params_lab else ""
        self.leyenda.configure(text=f"{r.parametros['version']}  ·  Umbral T = {r.umbral}  ·  σ = {r.parametros['sigma_iluminacion']:g} px{modif}")
        self.b_exportar.configure(state="normal")
        self._refrescar_visor()
        self._actualizar_etapas()
        self._dibujar_histograma()
        self.dibujar_lab()

    def _refrescar_visor(self):
        if self.img is None:
            self.visor.mostrar(None)
            return
        if self.modo_roi.get() == "Polígono" and not self.poligono_cerrado:
            self.visor.mostrar(self.img)
            return
        if self.res is None:
            vis = self.img.copy()
            roi, pol = self._roi_actual()
            if roi is None:
                roi = pipeline.roi_poligono(self.img.shape, pol)
            vis[~roi] = (vis[~roi] * 0.45).astype(np.uint8)
            self.visor.mostrar(vis)
            return
        v = self.vista.get()
        if v == "Comparar":
            self.visor.mostrar(self.res.imagen, pipeline.superponer(self.res))
        elif v == "Resultado":
            self.visor.mostrar(pipeline.superponer(self.res))
        elif v == "Mapa de iluminación":
            self.visor.mostrar(self.res.imagen, pipeline.mapa_iluminacion(self.res))
        else:
            self.visor.mostrar(self.res.imagen, pipeline.realce_gamma(self.res.imagen, 0.45))

    def _cambio_roi(self, modo):
        self.f_horizonte.pack_forget()
        self.f_poligono.pack_forget()
        if modo == "Horizonte":
            self.f_horizonte.pack(fill="x", pady=(8, 0), after=self.seg_roi)
        elif modo == "Polígono":
            self.f_poligono.pack(fill="x", pady=(8, 0), after=self.seg_roi)
            self.vista.set("Comparar")
        self.res = None
        self._refrescar_visor()
        if modo == "Imagen completa":
            self.analizar()

    def _mover_horizonte(self, v):
        self.l_horizonte.configure(text=f"Se analiza por debajo del {int(round(v * 100))} % de la altura")
        if self.img is not None:
            self.res = None
            self._refrescar_visor()

    def actualizar_estado_poligono(self):
        n = len(self.poligono)
        self.l_poligono.configure(text=f"{n} puntos marcados. Pulsa «Cerrar contorno» cuando rodees el suelo."
                                  if n else "Haz clic sobre la imagen para marcar el contorno del suelo.")

    def cerrar_poligono(self):
        if len(self.poligono) < 3:
            messagebox.showinfo("Contorno incompleto", "Marca al menos tres puntos sobre el suelo.")
            return
        self.poligono_cerrado = True
        self.l_poligono.configure(text=f"Contorno cerrado con {len(self.poligono)} puntos.")
        self.analizar()

    def borrar_poligono(self, redibujar=True):
        self.poligono = []
        self.poligono_cerrado = False
        self.actualizar_estado_poligono()
        if redibujar:
            self.res = None
            self._refrescar_visor()

    def probar_parametros(self):
        self.params_lab = {"umbral_fijo": int(self.s_T.get()), "sigma_iluminacion": float(int(self.s_S.get()))}
        self.l_lab.configure(text="Parámetros de prueba aplicados al análisis.")
        self.analizar()

    def restablecer_parametros(self):
        self.params_lab = {}
        self.s_T.set(pipeline.PARAMETROS["umbral_fijo"])
        self.s_S.set(pipeline.PARAMETROS["sigma_iluminacion"])
        self.l_T.configure(text=f"T = {pipeline.PARAMETROS['umbral_fijo']}")
        self.l_S.configure(text=f"σ = {pipeline.PARAMETROS['sigma_iluminacion']:g}")
        self.l_lab.configure(text="Parámetros del método final.")
        self.analizar()

    def exportar(self):
        if self.res is None:
            return
        carpeta = filedialog.askdirectory(title="Carpeta donde guardar los resultados")
        if not carpeta:
            return
        destino = Path(carpeta) / f"{self.nombre}_analisis"
        destino.mkdir(parents=True, exist_ok=True)
        r = self.res
        guardar = {
            "1_original.png": r.imagen, "2_resultado.png": pipeline.superponer(r),
            "3_mapa_iluminacion.png": pipeline.mapa_iluminacion(r),
            "4_mascara_oscura.png": (r.mascara_oscura * 255).astype(np.uint8),
            "5_fuentes_luz.png": (r.fuentes * 255).astype(np.uint8),
        }
        for n, im in guardar.items():
            ok, buf = cv2.imencode(".png", im)
            buf.tofile(str(destino / n))
        reporte = {"imagen": self.nombre, "indicadores": r.indicadores, "zonas_oscuras": r.zonas,
                   "fuentes_luz": r.lista_fuentes,
                   "parametros": {k: v for k, v in r.parametros.items() if not isinstance(v, np.ndarray)},
                   "zona_analisis": self.modo_roi.get(), "poligono": self.poligono if self.poligono_cerrado else None,
                   "nota": "Intensidades digitales de la fotografía (0-255). No son mediciones de iluminancia."}
        (destino / "reporte.json").write_text(json.dumps(reporte, indent=2, ensure_ascii=False), encoding="utf-8")
        messagebox.showinfo("Resultados exportados", f"Se guardaron 5 imágenes y reporte.json en:\n{destino}")

    # ----------------------------------------------------------------- pestañas académicas
    def _imagen_etapa(self, clave):
        r = self.res
        if clave == "original":
            return r.imagen
        if clave == "roi":
            v = r.imagen.copy()
            v[~r.roi] = (v[~r.roi] * 0.25).astype(np.uint8)
            return v
        if clave == "y":
            return r.y
        if clave == "yf":
            return r.y_filtrada
        if clave == "fuentes":
            v = cv2.cvtColor(r.y, cv2.COLOR_GRAY2BGR)
            v[r.exclusion] = (0, 160, 230)
            v[r.fuentes] = (0, 255, 255)
            return v
        if clave == "L":
            return pipeline.mapa_iluminacion(r)
        if clave == "umbral":
            return (r.mascara_umbral * 255).astype(np.uint8)
        return pipeline.superponer(r)

    def _actualizar_etapas(self):
        self._miniaturas = []
        for clave, lbl in self.etapa_widgets:
            pil = ajustar(a_pil(self._imagen_etapa(clave)), 320, 210)
            ci = ctk.CTkImage(light_image=pil, dark_image=pil, size=pil.size)
            self._miniaturas.append(ci)
            lbl.configure(image=ci, text="")

    def _ampliar_etapa(self, clave, titulo):
        if self.res is None:
            return
        top = ctk.CTkToplevel(self)
        top.title(titulo)
        top.geometry("1100x760")
        top.configure(fg_color=ASFALTO)
        pil = ajustar(a_pil(self._imagen_etapa(clave)), 1060, 720)
        ci = ctk.CTkImage(light_image=pil, dark_image=pil, size=pil.size)
        lbl = ctk.CTkLabel(top, image=ci, text="")
        lbl.image = ci
        lbl.pack(expand=True, padx=10, pady=10)
        top.after(100, top.lift)

    def _estilo_ejes(self, ax):
        ax.set_facecolor(CALZADA)
        for s in ("top", "right"):
            ax.spines[s].set_visible(False)
        for s in ("left", "bottom"):
            ax.spines[s].set_color(BORDE)
        ax.tick_params(colors=TENUE, labelsize=9)
        ax.xaxis.label.set_color(TENUE)
        ax.yaxis.label.set_color(TENUE)
        ax.title.set_color(TEXTO)

    def _valores_roi(self):
        r = self.res
        v = r.etapas["valida"] & ~np.isnan(r.iluminacion)
        return np.round(r.iluminacion[v]).astype(int), r.y_filtrada[v].astype(int)

    def _dibujar_histograma(self):
        self.fig_hist.clear()
        if self.res is None:
            self.canvas_hist.draw()
            return
        L, Y = self._valores_roi()
        ax1, ax2 = self.fig_hist.subplots(1, 2)
        for ax, vals, tit in ((ax1, L, "Iluminación aparente L dentro de la zona de análisis"),
                              (ax2, Y, "Luminancia Y filtrada (sin paso bajo)")):
            self._estilo_ejes(ax)
            h = umbrales.histograma(vals)
            ax.bar(np.arange(256), 100 * h / max(h.sum(), 1), width=1.0, color="#7d8590")
            ax.set_xlim(0, 255)
            ax.set_xlabel("Intensidad (0-255)")
            ax.set_ylabel("% de píxeles")
            ax.set_title(tit, fontsize=10)
        t_o, t_k = umbrales.otsu(L), umbrales.kapur(L)
        ax1.axvline(self.res.umbral, color=SODIO, lw=2, label=f"T usado = {self.res.umbral}")
        ax1.axvline(t_o, color=LED, lw=1.5, ls="--", label=f"Otsu = {t_o}")
        ax1.axvline(t_k, color=TEXTO, lw=1.5, ls=":", label=f"Kapur = {t_k}")
        acum = np.cumsum(umbrales.histograma(L)) / max(len(L), 1) * 100
        ax1b = ax1.twinx()
        ax1b.plot(acum, color=MAGENTA, lw=1.2)
        ax1b.set_ylim(0, 105)
        ax1b.tick_params(colors=MAGENTA, labelsize=8)
        ax1b.spines["right"].set_color(MAGENTA)
        ax1b.set_ylabel("% acumulado", color=MAGENTA, fontsize=9)
        ax1.legend(frameon=False, labelcolor=TEXTO, fontsize=9, loc="center right")
        self.fig_hist.tight_layout()
        self.canvas_hist.draw()

    def _al_cambiar_pestana(self):
        if self.tabs.get() == "Laboratorio PDI":
            self.dibujar_lab()

    def dibujar_lab(self):
        if self.tabs.get() != "Laboratorio PDI" or self.res is None:
            return
        fig = self.fig_lab
        fig.clear()
        r = self.res
        modo = self.lab_modo.get()
        nota = ""
        roi, pol = self._roi_actual()

        def mostrar(ax, im, tit, cmap=None):
            ax.imshow(im if im.ndim == 2 else cv2.cvtColor(im, cv2.COLOR_BGR2RGB), cmap=cmap)
            ax.set_title(tit, color=TEXTO, fontsize=10)
            ax.axis("off")

        if modo == "Umbralización":
            axs = fig.subplots(1, 4)
            for ax, (nom, kw) in zip(axs, (("Fijo (método final)", {}), ("Otsu", {"metodo_umbral": "otsu"}),
                                          ("Kapur", {"metodo_umbral": "kapur"}),
                                          ("Relativo 0.7 × mediana", {"metodo_umbral": "relativo", "factor_relativo": 0.7}))):
                rr = pipeline.analizar(self.img, roi=roi, poligono=pol, **{**self.params_lab, **kw})
                mostrar(ax, pipeline.superponer(rr, numerar=False), f"{nom}\nT = {rr.umbral} · {rr.indicadores['porcentaje_oscuro']} % oscuro")
            nota = ("Otsu y Kapur siempre dividen el histograma en dos clases, aunque toda la calle esté bien iluminada o "
                    "toda esté oscura. En el conjunto de prueba su F1 por celdas fue 0.56 y 0.55; el umbral fijo, 0.73.")
        elif modo == "Intensidad":
            axs = fig.subplots(2, 4, gridspec_kw={"height_ratios": [3, 1.3]})
            y = r.y
            variantes = (("Y original", y), ("Ecualización", cv2.equalizeHist(y)),
                         ("CLAHE (clip 2, 8×8)", cv2.createCLAHE(2.0, (8, 8)).apply(y)),
                         ("Gamma 0.5", pipeline.realce_gamma(y, 0.5)))
            for k, (nom, im) in enumerate(variantes):
                mostrar(axs[0, k], im, nom, "gray")
                self._estilo_ejes(axs[1, k])
                axs[1, k].hist(im.ravel(), bins=64, range=(0, 255), color="#7d8590")
                axs[1, k].set_yticks([])
            nota = ("Estas transformaciones mejoran la visibilidad para una persona, pero redistribuyen las intensidades: "
                    "una calle oscura deja de verse oscura. Por eso solo se usan para visualizar (vista «Realce de sombras»).")
        elif modo == "Fourier":
            axs = fig.subplots(1, 4)
            yf = r.y_filtrada.astype(np.float32)
            F = np.fft.fftshift(np.fft.fft2(yf))
            s = max(r.parametros["sigma_iluminacion"], 0.5)
            u = np.fft.fftshift(np.fft.fftfreq(yf.shape[1]))[None, :]
            v = np.fft.fftshift(np.fft.fftfreq(yf.shape[0]))[:, None]
            H = np.exp(-2 * (np.pi * s) ** 2 * (u ** 2 + v ** 2))
            mostrar(axs[0], r.y_filtrada, "Y filtrada", "gray")
            mostrar(axs[1], np.log1p(np.abs(F)), "Espectro log(1 + |F|)", "magma")
            mostrar(axs[2], H, f"Filtro gaussiano H, σ = {s:g} px", "gray")
            mostrar(axs[3], pipeline.filtro_gaussiano_fourier(yf, s), "IFFT(F · H)", "gray")
            nota = ("El paso bajo conserva la variación lenta de la luz y atenúa la textura fina del pavimento. Multiplicar "
                    "por H en frecuencia equivale a convolucionar con una gaussiana en el espacio (teorema de convolución).")
        elif modo == "Morfología":
            axs = fig.subplots(1, 4)
            m0 = r.mascara_umbral.astype(np.uint8)
            ap = cv2.morphologyEx(m0, cv2.MORPH_OPEN, pipeline.elipse(r.parametros["apertura"]))
            ci = cv2.morphologyEx(ap, cv2.MORPH_CLOSE, pipeline.elipse(r.parametros["cierre"]))
            mostrar(axs[0], m0 * 255, "Máscara del umbral", "gray")
            mostrar(axs[1], ap * 255, f"Apertura (elipse {r.parametros['apertura']})", "gray")
            mostrar(axs[2], ci * 255, f"Cierre (elipse {r.parametros['cierre']})", "gray")
            bh = cv2.morphologyEx(r.y, cv2.MORPH_BLACKHAT, pipeline.elipse(31))
            mostrar(axs[3], bh, "Black-hat (estructuras oscuras pequeñas)", "gray")
            nota = ("La apertura elimina puntos aislados y la cierre rellena huecos pequeños. El black-hat resalta "
                    "detalles oscuros menores que el elemento estructurante; se muestra como contraparte del top-hat.")
        elif modo == "Watershed":
            axs = fig.subplots(1, 3)
            et, mw = pipeline.zonas_watershed(r)
            rng = np.random.default_rng(3)
            colores = rng.integers(40, 255, (max(et.max(), 1) + 2, 3)).astype(np.uint8)
            vis = colores[np.clip(et, 0, None)]
            vis[et <= 0] = 0
            sup = r.imagen.copy()
            sup[mw] = (sup[mw] * 0.45 + np.array([255, 0, 255]) * 0.55).astype(np.uint8)
            mostrar(axs[0], pipeline.mapa_iluminacion(r), "Iluminación aparente L")
            mostrar(axs[1], vis[:, :, ::-1], f"Cuencas Watershed ({len(np.unique(et)) - 1})")
            mostrar(axs[2], sup, "Cuencas con L media ≤ T")
            nota = ("Watershed sobre el gradiente de L con marcadores claros y oscuros divide el suelo en «charcos de luz». "
                    "En prueba obtuvo F1 = 0.70, sin superar al umbral directo (0.73); queda como herramienta de análisis.")
        else:
            axs = fig.subplots(1, 3, gridspec_kw={"width_ratios": [1, 1, 0.7]})
            mostrar(axs[0], r.etapas["tophat"], "Top-hat blanco", "gray")
            vis = r.imagen.copy()
            for f in r.lista_fuentes:
                c = (0, 230, 255) if f["tipo"] == "puntual" else (255, 140, 0)
                cv2.circle(vis, (int(f["centro"][0]), int(f["centro"][1])), 7, c, 2)
            mostrar(axs[1], vis, "Puntuales (amarillo) y extensas (azul)")
            self._estilo_ejes(axs[2])
            axs[2].hist([f["circularidad"] for f in r.lista_fuentes], bins=np.linspace(0, 1, 21), color="#7d8590")
            axs[2].axvline(0.55, color=SODIO, lw=2)
            axs[2].set_xlabel("Circularidad 4πA/P²")
            axs[2].set_title(f"{len(r.lista_fuentes)} regiones brillantes", fontsize=10)
            nota = ("Las regiones brillantes incluyen luminarias, faros, ventanas, anuncios y reflejos. La circularidad separa "
                    "fuentes compactas de superficies extensas, pero no identifica qué objeto es cada una.")
        fig.tight_layout()
        self.canvas_lab.draw()
        self.l_lab_nota.configure(text=nota)


def main():
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.shcore.SetProcessDpiAwareness(1)
        except Exception:  # noqa: BLE001
            pass
    app = App()
    if len(sys.argv) > 1 and os.path.exists(sys.argv[1]):
        app.after(300, lambda: app._cargar(sys.argv[1]))
    app.mainloop()


if __name__ == "__main__":
    main()
