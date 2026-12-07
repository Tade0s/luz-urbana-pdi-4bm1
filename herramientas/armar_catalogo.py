"""Une fuentes.csv, anotaciones y partición en dataset/catalogo.csv (se ejecuta una vez)."""
import csv, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "experimentos"))
from comun import DATASET, cargar_anotaciones, crear_particion, leer_imagen

anot = cargar_anotaciones()
part = crear_particion(anot)
fuentes = {r["id"]: r for r in csv.DictReader(open(DATASET / "fuentes.csv", encoding="utf-8"))}
filas = []
for i in sorted(anot):
    f = fuentes[i]; im = leer_imagen(DATASET / "imagenes" / f"{i}.jpg")
    c = anot[i]["celdas"]
    filas.append({"id": i, "particion": part[i], "categoria_referencia": anot[i]["categoria"],
                  "celdas_D": int((c == "D").sum()), "celdas_I": int((c == "I").sum()),
                  "etiquetas": " ".join(anot[i]["etiquetas"]),
                  "ancho": im.shape[1], "alto": im.shape[0],
                  "ancho_original": f["ancho_original"], "alto_original": f["alto_original"],
                  "titulo_commons": f["titulo"], "autor": f["autor"], "licencia": f["licencia"],
                  "url_licencia": f["url_licencia"], "pagina": f["pagina"], "url_descarga": f["url_descarga"],
                  "fecha": f["fecha"], "sha256": f["sha256"]})
with open(DATASET / "catalogo.csv", "w", newline="", encoding="utf-8") as fh:
    w = csv.DictWriter(fh, fieldnames=list(filas[0])); w.writeheader(); w.writerows(filas)
import collections
print(collections.Counter((r["particion"], r["categoria_referencia"]) for r in filas))
print(sum(r["celdas_D"] for r in filas), sum(r["celdas_I"] for r in filas))
