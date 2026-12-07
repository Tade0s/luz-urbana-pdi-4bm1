"""Utilidades compartidas por los experimentos: carga del dataset, partición y métricas.

La referencia es la anotación por celdas (dataset/anotaciones/celdas.txt): una rejilla de
8 x 6 celdas por imagen con D (suelo aparentemente oscuro), I (suelo aparentemente
iluminado) o X (no evaluable). Solo las celdas D/I entran en las métricas.
"""
from __future__ import annotations

import csv
import random
import sys
from pathlib import Path

import cv2
import numpy as np

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "app"))
from iluminacion import pipeline  # noqa: E402

DATASET = RAIZ / "dataset"
RESULTADOS = RAIZ / "experimentos" / "resultados"
COLS, FILAS = 8, 6


def leer_imagen(ruta) -> np.ndarray:
    return cv2.imdecode(np.fromfile(str(ruta), np.uint8), cv2.IMREAD_COLOR)


def cargar_anotaciones():
    anot = {}
    for linea in open(DATASET / "anotaciones" / "celdas.txt", encoding="utf-8"):
        if not linea.strip() or linea.startswith("#"):
            continue
        izq, _, etiquetas = linea.partition("|")
        partes = izq.split()
        anot[partes[0]] = {
            "categoria": int(partes[1]),
            "celdas": np.array([list(f) for f in partes[2:8]]),
            "etiquetas": etiquetas.split(),
        }
    return anot


def particion():
    """Lee la columna 'particion' del catálogo (desarrollo / prueba)."""
    return {r["id"]: r["particion"] for r in csv.DictReader(open(DATASET / "catalogo.csv", encoding="utf-8"))}


def crear_particion(anot, frac_desarrollo=0.33, semilla=2026):
    """Partición estratificada por categoría; los pares de la misma escena van juntos."""
    grupos = {"n036": "n035"}  # misma escena con dos exposiciones
    rng = random.Random(semilla)
    por_cat = {}
    for i, a in anot.items():
        if i in grupos:
            continue
        por_cat.setdefault(a["categoria"], []).append(i)
    dev = set()
    for c, ids in sorted(por_cat.items()):
        ids = sorted(ids)
        rng.shuffle(ids)
        dev.update(ids[: max(1, round(frac_desarrollo * len(ids)))])
    for hijo, padre in grupos.items():
        if padre in dev:
            dev.add(hijo)
    return {i: ("desarrollo" if i in dev else "prueba") for i in anot}


def mascara_celdas(celdas, forma, clases=("D", "I")):
    h, w = forma[:2]
    m = np.zeros((h, w), bool)
    for r in range(FILAS):
        for c in range(COLS):
            if celdas[r, c] in clases:
                m[round(r * h / FILAS):round((r + 1) * h / FILAS), round(c * w / COLS):round((c + 1) * w / COLS)] = True
    return m


def prediccion_celdas(mask_oscura, roi, celdas, umbral=0.5):
    """Celda predicha oscura si al menos `umbral` de sus píxeles válidos están en la máscara."""
    h, w = mask_oscura.shape
    ref, pred = [], []
    for r in range(FILAS):
        for c in range(COLS):
            e = celdas[r, c]
            if e not in ("D", "I"):
                continue
            sl = (slice(round(r * h / FILAS), round((r + 1) * h / FILAS)), slice(round(c * w / COLS), round((c + 1) * w / COLS)))
            v = roi[sl]
            frac = mask_oscura[sl][v].mean() if v.any() else 0.0
            ref.append(e == "D")
            pred.append(frac >= umbral)
    return np.array(ref, bool), np.array(pred, bool)


def metricas(ref, pred):
    ref, pred = np.asarray(ref, bool), np.asarray(pred, bool)
    tp = int((ref & pred).sum()); fp = int((~ref & pred).sum())
    fn = int((ref & ~pred).sum()); tn = int((~ref & ~pred).sum())
    n = tp + fp + fn + tn
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    esp = tn / (tn + fp) if tn + fp else 0.0
    acc = (tp + tn) / n if n else 0.0
    pe = ((tp + fp) * (tp + fn) + (fn + tn) * (fp + tn)) / n ** 2 if n else 0.0
    kappa = (acc - pe) / (1 - pe) if pe < 1 else 0.0
    iou = tp / (tp + fp + fn) if tp + fp + fn else 0.0
    return {"TP": tp, "FP": fp, "FN": fn, "TN": tn, "precision": prec, "sensibilidad": rec,
            "especificidad": esp, "F1": f1, "exactitud_balanceada": (rec + esp) / 2,
            "kappa": kappa, "IoU": iou}


def evaluar(ids, anot, imagenes, roi_modo="anotada", **params):
    """Ejecuta el pipeline con `params` sobre `ids` y acumula la matriz de confusión por celdas.
    roi_modo='anotada': la ROI es la unión de celdas D/I (equivale a que el usuario marque el suelo).
    roi_modo='horizonte': ROI automática bajo la línea de horizonte."""
    refs, preds, por_imagen = [], [], {}
    for i in ids:
        img = imagenes[i]
        a = anot[i]
        roi = mascara_celdas(a["celdas"], img.shape) if roi_modo == "anotada" else None
        res = pipeline.analizar(img, roi=roi, **params)
        celdas_roi = mascara_celdas(a["celdas"], res.imagen.shape)
        r, p = prediccion_celdas(res.mascara_oscura, res.etapas["valida"] | (celdas_roi & ~res.roi), a["celdas"])
        refs.append(r); preds.append(p)
        por_imagen[i] = {"res": res, "ref": r, "pred": p}
    return metricas(np.concatenate(refs), np.concatenate(preds)), por_imagen


def cargar_imagenes(ids):
    return {i: leer_imagen(DATASET / "imagenes" / f"{i}.jpg") for i in ids}


def guardar_csv(ruta, filas):
    ruta = Path(ruta)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    with open(ruta, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0].keys()))
        w.writeheader()
        for fila in filas:
            w.writerow({k: (round(v, 4) if isinstance(v, float) else v) for k, v in fila.items()})
