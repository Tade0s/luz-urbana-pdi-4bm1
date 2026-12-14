"""Auditoría de falsos positivos / negativos de Luz Urbana, por versión del método (v2 o v3_Calibrada).

Solo LEE el programa: importa app/iluminacion/pipeline.py del repositorio y lo ejecuta con sus
parámetros congelados, igual que el experimento E3 (zona de análisis = celdas anotadas D/I).
No modifica código, parámetros ni archivos del repositorio.

Uso:  python auditar.py <ruta_del_repositorio> <carpeta_de_salida> [v2 | v3_Calibrada]   (por omisión v2)
"""
import csv
import hashlib
import json
import sys
from pathlib import Path

sys.dont_write_bytecode = True  # no dejar __pycache__ dentro del repositorio

import cv2
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

REPO = Path(sys.argv[1]).resolve()
SALIDA = Path(sys.argv[2]).resolve()
sys.path.insert(0, str(REPO / "app"))
sys.path.insert(0, str(REPO / "experimentos"))
from iluminacion import pipeline  # noqa: E402
import comun  # noqa: E402

CASOS = {"n026": "026", "n014": "014"}
EQ, VER = "Eq6", (sys.argv[3] if len(sys.argv) > 3 else "v2")
COLS, FILAS = comun.COLS, comun.FILAS
ROJO = (0, 0, 255)


def celdas_slices(h, w):
    for r in range(FILAS):
        for c in range(COLS):
            yield r, c, (slice(round(r * h / FILAS), round((r + 1) * h / FILAS)),
                         slice(round(c * w / COLS), round((c + 1) * w / COLS)))


def guardar(ruta, img):
    ok, buf = cv2.imencode(".png", img)
    buf.tofile(str(ruta))


def main():
    SALIDA.mkdir(parents=True, exist_ok=True)
    anot = comun.cargar_anotaciones()
    huellas = {p: hashlib.sha256((REPO / p).read_bytes()).hexdigest()
               for p in ("app/iluminacion/pipeline.py", "app/iluminacion/umbrales.py", "app/interfaz.py")}
    resumen = {"version_pipeline": VER, "parametros": {**pipeline.PARAMETROS, **pipeline.VERSIONES[VER]},
               "sha256_codigo": huellas, "casos": {}}

    for nid, num in CASOS.items():
        base = f"{EQ}_Img{num}_{VER}"
        img = comun.leer_imagen(REPO / "dataset" / "imagenes" / f"{nid}.jpg")
        a = anot[nid]
        roi = comun.mascara_celdas(a["celdas"], img.shape)
        res = pipeline.analizar(img, roi=roi, **pipeline.VERSIONES[VER])   # misma llamada que E3 / E7
        h, w = res.mascara_oscura.shape
        valida = res.etapas["valida"]
        celdas_roi = comun.mascara_celdas(a["celdas"], res.imagen.shape)
        ref, pred = comun.prediccion_celdas(res.mascara_oscura, valida | (celdas_roi & ~res.roi), a["celdas"])
        m = comun.metricas(ref, pred)

        # ---- 1. original RGB (tal como la procesa el programa: lado mayor 960 px)
        guardar(SALIDA / f"{base}_1_Original.png", res.imagen)
        # ---- 2. intermedia: luminancia filtrada (mediana 5x5) dentro de la zona; fuera en gris tenue
        inter = cv2.cvtColor(res.y_filtrada, cv2.COLOR_GRAY2BGR)
        inter[~res.roi] = (inter[~res.roi] * 0.35).astype(np.uint8)
        inter[res.exclusion & res.roi] = (0, 200, 255)          # fuentes/reflejos excluidos en amarillo
        inter[res.etapas["reflejos"]] = (255, 200, 0)           # v3: reflejos conservados como luz, en azul claro
        guardar(SALIDA / f"{base}_2_Intermedia_Yfiltrada.png", inter)
        # ---- 3. máscara binaria final (blanco = zona oscura)
        mask = (res.mascara_oscura * 255).astype(np.uint8)
        guardar(SALIDA / f"{base}_3_Mascara.png", mask)
        # ---- 4. copia de la máscara con el error en rojo (la máscara original no se toca)
        err = cv2.cvtColor(mask.copy(), cv2.COLOR_GRAY2BGR)
        err[~res.roi] = (40, 40, 40)
        filas_celdas = []
        for r, c, sl in celdas_slices(h, w):
            e = a["celdas"][r, c]
            if e not in ("D", "I"):
                continue
            v = (valida | (celdas_roi & ~res.roi))[sl]
            frac = float(res.mascara_oscura[sl][v].mean()) if v.any() else 0.0
            p_osc = frac >= 0.5
            tipo = "VP" if (e == "D" and p_osc) else "FP" if (e == "I" and p_osc) else "FN" if (e == "D") else "VN"
            Lc = res.iluminacion[sl][valida[sl]]
            Lc = Lc[~np.isnan(Lc)]
            filas_celdas.append({
                "celda": f"{'ABCDEF'[r]}{c + 1}", "referencia": e, "prediccion": "D" if p_osc else "I", "resultado": tipo,
                "pct_celda_en_mascara": round(100 * frac, 1),
                "Y_media": round(float(res.y[sl][res.roi[sl]].mean()), 1),
                "L_media": round(float(Lc.mean()), 1) if Lc.size else "",
                "L_p10": round(float(np.percentile(Lc, 10)), 1) if Lc.size else "",
                "pct_excluido_por_fuentes": round(100 * float((res.exclusion[sl] & res.roi[sl]).mean() / max(res.roi[sl].mean(), 1e-9)), 1),
            })
            y0, y1, x0, x1 = sl[0].start, sl[0].stop, sl[1].start, sl[1].stop
            if tipo == "FP":
                zona = np.zeros((h, w), bool); zona[sl] = True
                err[zona & res.mascara_oscura] = ROJO                  # píxeles marcados de más
                cv2.rectangle(err, (x0 + 2, y0 + 2), (x1 - 3, y1 - 3), ROJO, 3)
            elif tipo == "FN":
                sub = err[sl]
                faltan = ~res.mascara_oscura[sl] & res.roi[sl]
                rayas = (np.add.outer(np.arange(sub.shape[0]), np.arange(sub.shape[1])) // 6) % 2 == 0
                sub[faltan & rayas] = ROJO                             # zona oscura que no se detectó (rayado)
                cv2.rectangle(err, (x0 + 2, y0 + 2), (x1 - 3, y1 - 3), ROJO, 3)
            cv2.putText(err, f"{'ABCDEF'[r]}{c + 1}:{e}", (x0 + 6, y0 + 22), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255, 200, 0), 2)
        for r in range(1, FILAS):
            cv2.line(err, (0, round(r * h / FILAS)), (w, round(r * h / FILAS)), (110, 110, 110), 1)
        for c in range(1, COLS):
            cv2.line(err, (round(c * w / COLS), 0), (round(c * w / COLS), h), (110, 110, 110), 1)
        guardar(SALIDA / f"{base}_4_Error_en_rojo.png", err)
        # ---- 5. salida del programa (superposición en magenta, la que muestra la interfaz)
        guardar(SALIDA / f"{base}_Segmentada.png", pipeline.superponer(res))

        # ---- histograma de L en la zona válida, separado por la referencia
        refD = comun.mascara_celdas(a["celdas"], res.imagen.shape, ("D",)) & valida & ~np.isnan(res.iluminacion)
        refI = comun.mascara_celdas(a["celdas"], res.imagen.shape, ("I",)) & valida & ~np.isnan(res.iluminacion)
        plt.rcParams.update({"font.size": 12}); fig, ax = plt.subplots(figsize=(6.4, 3.2), dpi=160)
        bins = np.arange(0, 257, 4)
        ax.hist(res.iluminacion[refI], bins=bins, alpha=0.75, color="#7d8590", label="celdas iluminadas (I) según referencia")
        ax.hist(res.iluminacion[refD], bins=bins, alpha=0.75, color="#1f1f1f", label="celdas oscuras (D) según referencia")
        ax.axvline(res.umbral, color="red", lw=2, label=f"umbral fijo T = {res.umbral}")
        ax.set_xlabel("Iluminación aparente L (0-255)"); ax.set_ylabel("píxeles"); ax.legend(fontsize=10, frameon=False)
        ax.spines[["top", "right"]].set_visible(False)
        fig.tight_layout(); fig.savefig(SALIDA / f"{base}_2b_Histograma_L.png"); plt.close(fig)

        # ---- vector de características (lo que exporta el programa en reporte.json)
        ind = dict(res.indicadores)
        n_eval = len(ref); n_D = int(ref.sum())
        with open(SALIDA / f"{base}_caracteristicas.csv", "w", newline="", encoding="utf-8") as f:
            wr = csv.writer(f)
            wr.writerow(["caracteristica", "valor_obtenido_v2", "valor_segun_referencia"])
            wr.writerow(["porcentaje_oscuro", ind["porcentaje_oscuro"], round(100 * n_D / n_eval, 1)])
            wr.writerow(["categoria", f'{ind["categoria"]} ({ind["categoria_texto"]})', f'{a["categoria"]} ({pipeline.CATEGORIAS[a["categoria"]]})'])
            for k in ("L_media", "L_p10", "uniformidad_aparente", "zonas_oscuras", "fuentes_luz", "fuentes_puntuales", "fraccion_saturada", "umbral"):
                wr.writerow([k, ind[k], ""])
        with open(SALIDA / f"{base}_celdas.csv", "w", newline="", encoding="utf-8") as f:
            wr = csv.DictWriter(f, fieldnames=list(filas_celdas[0].keys()))
            wr.writeheader(); wr.writerows(filas_celdas)

        def media(tipo, k):
            v = [x[k] for x in filas_celdas if x["resultado"] == tipo and x[k] != ""]
            return round(float(np.mean(v)), 1) if v else None
        resumen["casos"][nid] = {
            "archivo_base": base, "indicadores": ind, "categoria_referencia": a["categoria"],
            "celdas_evaluadas": n_eval, "celdas_D_ref": n_D, "metricas_celdas": m,
            "pct_oscuro_referencia_aprox": round(100 * n_D / n_eval, 1),
            "medias_por_tipo": {t: {k: media(t, k) for k in ("L_media", "Y_media", "pct_excluido_por_fuentes", "pct_celda_en_mascara")}
                                for t in ("VP", "FP", "FN", "VN")},
            "celdas": filas_celdas,
        }
    (SALIDA / "resultados_auditoria.json").write_text(json.dumps(resumen, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    print(json.dumps({k: {kk: v[kk] for kk in ("metricas_celdas", "medias_por_tipo", "pct_oscuro_referencia_aprox")} | {"ind": v["indicadores"]}
                      for k, v in resumen["casos"].items()}, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
