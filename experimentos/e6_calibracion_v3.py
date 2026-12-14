"""Experimento 6. Calibración de la v3_Calibrada (auditoría «Bajo la lupa») SOLO con desarrollo.

Ajustes que se prueban (propuesta de la auditoría, sección 4):
  P2  reflejos_suelo = evidencia : las fuentes dentro del suelo son reflejos y cuentan como luz.
  P1  normalizar_exposicion      : L_n = L · clip(R / p90(L), g_min, g_max).
  H   umbral_hibrido             : L <= 45, o 45 < L <= T_alto y L <= alfa · E (E = dilatación de L).
  M   regla_mojado               : la vecindad de un reflejo no entra por la banda relativa.

Regla de selección (escrita antes de correr este script):
  1. Criterio: F1 por celdas en las 27 fotos de desarrollo, igual que en E1.
  2. Se toma la combinación de mayor F1. Entre las que quedan a menos de 0.005 de ella se prefiere
     la que activa menos ajustes; si siguen empatadas, la de mayor kappa.
  3. La v3 solo adopta ajustes si mejora el F1 de desarrollo de la v2 (0.845) en 0.01 o más.
     Si no, la v3 es igual a la v2 y se reporta así.
  4. Con la combinación elegida se recalculan los cortes de categoría con desarrollo (mismo
     procedimiento que E3).
  5. Las 52 fotos de prueba no se usan aquí. Se evalúan una sola vez en e7, con todo congelado.
Salidas: experimentos/resultados/e6_calibracion.csv y e6_seleccion.json
"""
import itertools
import json

import numpy as np

from comun import (RESULTADOS, cargar_anotaciones, cargar_imagenes, guardar_csv, mascara_celdas,
                   metricas, particion, prediccion_celdas)
from iluminacion import pipeline

anot = cargar_anotaciones()
dev = sorted(i for i, p in particion().items() if p == "desarrollo")
imgs = cargar_imagenes(dev)
V2 = pipeline.VERSIONES["v2"]
print(f"Desarrollo: {len(dev)} imágenes")

# Etapas costosas (hasta L) una vez por imagen y por modo de reflejos.
cache = {}
for modo in ("excluir", "evidencia"):
    for i in dev:
        res = pipeline.analizar(imgs[i], roi=mascara_celdas(anot[i]["celdas"], imgs[i].shape),
                                **{**V2, "reflejos_suelo": modo})
        celdas_roi = mascara_celdas(anot[i]["celdas"], res.imagen.shape)
        cache[modo, i] = (res, res.etapas["valida"] | (celdas_roi & ~res.roi))


def evaluar_combo(c):
    p = {**pipeline.PARAMETROS, **V2, **c}
    R, P, fr = [], [], {}
    for i in dev:
        res, valida_eval = cache[p["reflejos_suelo"], i]
        L, valida = res.iluminacion, res.etapas["valida"]
        if p["normalizar_exposicion"]:
            L, _ = pipeline.normalizar_exposicion(L, valida, p)
        m = pipeline.limpiar_mascara(pipeline.segmentar(L, valida, res.etapas["reflejos"], 45, p), valida, p)
        r, pr = prediccion_celdas(m, valida_eval, anot[i]["celdas"])
        R.append(r); P.append(pr)
        fr[i] = float(m.sum()) / max(int(valida.sum()), 1)
    return metricas(np.concatenate(R), np.concatenate(P)), fr


# Rejilla reducida (56 combinaciones) para que la calibración quepa en el tiempo de entrega.
NORM = [{"normalizar_exposicion": False}] + [
    {"normalizar_exposicion": True, "nivel_referencia": r, "ganancia_min": 0.5, "ganancia_max": 1.0}
    for r in (55, 65, 75)]
HIB = [{"umbral_hibrido": False}] + [
    {"umbral_hibrido": True, "umbral_alto": ta, "alfa_relativo": a, "envolvente": 61}
    for ta in (60, 75) for a in (0.6, 0.7)]

combos = []
for modo, n, h in itertools.product(("excluir", "evidencia"), NORM, HIB):
    combos.append({"reflejos_suelo": modo, **n, **h, "regla_mojado": False})
    if modo == "evidencia" and h["umbral_hibrido"]:
        combos.append({"reflejos_suelo": modo, **n, **h, "regla_mojado": True})


def activos(c):
    return (c["reflejos_suelo"] == "evidencia") + c["normalizar_exposicion"] + c["umbral_hibrido"] + c["regla_mojado"]


filas = []
for k, c in enumerate(combos):
    m, _ = evaluar_combo(c)
    filas.append({**{kk: v for kk, v in c.items()}, "ajustes": activos(c), **m})
    if k % 10 == 0:
        print(f"{k}/{len(combos)}")
todas = list(dict.fromkeys(k for f in filas for k in f))
guardar_csv(RESULTADOS / "e6_calibracion.csv", [{k: f.get(k, "") for k in todas} for f in filas])

f1_v2 = next(f["F1"] for f in filas if activos(f) == 0)
f1_max = max(f["F1"] for f in filas)
candidatas = [f for f in filas if f["F1"] >= f1_max - 0.005]
elegida = sorted(candidatas, key=lambda f: (f["ajustes"], -f["kappa"]))[0]
claves = ("reflejos_suelo", "normalizar_exposicion", "nivel_referencia", "ganancia_min", "ganancia_max",
          "umbral_hibrido", "umbral_alto", "alfa_relativo", "envolvente", "regla_mojado")
config = {k: elegida[k] for k in claves if k in elegida}
adoptar = elegida["F1"] - f1_v2 >= 0.01

# Mejor resultado de cada ajuste por separado (para la bitácora)
solos = {}
for nombre, cond in {
    "P2 reflejos como evidencia": lambda f: f["ajustes"] == 1 and f["reflejos_suelo"] == "evidencia",
    "P1 normalización de exposición": lambda f: f["ajustes"] == 1 and f["normalizar_exposicion"],
    "Umbral híbrido": lambda f: f["ajustes"] == 1 and f["umbral_hibrido"],
}.items():
    mejor = max((f for f in filas if cond(f)), key=lambda f: f["F1"])
    solos[nombre] = {k: mejor[k] for k in ("F1", "kappa", "FP", "FN")}

# Cortes de categoría con desarrollo (mismo procedimiento que E3)
cortes = tuple(pipeline.PARAMETROS["cortes_categoria"])
if adoptar:
    _, fr = evaluar_combo(config)
    mejor = None
    for c in itertools.combinations(np.round(np.arange(0.05, 1.0, 0.05), 2), 3):
        pred = [pipeline.categoria(fr[i], c) for i in dev]
        acc = np.mean([p == anot[i]["categoria"] for p, i in zip(pred, dev)])
        mae = np.mean([abs(p - anot[i]["categoria"]) for p, i in zip(pred, dev)])
        clave = (acc, -mae, -sum(c))
        if mejor is None or clave > mejor[0]:
            mejor = (clave, tuple(float(x) for x in c))
    cortes = mejor[1]

sel = {"combinaciones": len(combos), "F1_v2_desarrollo": f1_v2, "F1_max_desarrollo": f1_max,
       "elegida": {k: elegida[k] for k in ("F1", "kappa", "FP", "FN", "TP", "TN")}, "config": config,
       "adoptar": bool(adoptar), "cortes_categoria": cortes, "ajustes_por_separado": solos}
json.dump(sel, open(RESULTADOS / "e6_seleccion.json", "w", encoding="utf-8"), indent=2, ensure_ascii=False, default=str)
print(json.dumps(sel, indent=1, ensure_ascii=False, default=str))
