"""Copia las candidatas seleccionadas visualmente a dataset/imagenes y genera el catálogo."""
import csv, shutil, sys
from pathlib import Path

SELECCION = """0004 0014 0015 0020 0022 0024 0025 0028 0030 0035 0036 0040 0062 0065 0092 0094 0095 0096
0101 0102 0103 0105 0106 0111 0112 0116 0117 0119 0128 0138 0147 0148 0160 0164 0169 0170 0171 0174
0177 0186 0187 0207 0212 0221 0236 0241 0242 0260 0265 0266 0267 0279 0285 0294 0296 0335 0337 0344
0349 0351 0371 0379 0390 0411 0414 0415 0422 0427 0428 0429 0432 0436 0442 0443 0445 0449 0464 0465
0482 0486""".split()

def main(cand=Path("_candidatos"), dst=Path("dataset")):
    filas = {r["candidato"]: r for r in csv.DictReader(open(cand / "candidatos.csv", encoding="utf-8"))}
    (dst / "imagenes").mkdir(parents=True, exist_ok=True)
    out = []
    for i, c in enumerate(SELECCION, 1):
        r = filas[f"c{c}.jpg"]
        nid = f"n{i:03d}"
        shutil.copy(cand / r["candidato"], dst / "imagenes" / f"{nid}.jpg")
        out.append({"id": nid, "archivo": f"imagenes/{nid}.jpg", **{k: r[k] for k in
                    ("titulo", "autor", "licencia", "url_licencia", "pagina", "url_descarga",
                     "ancho_original", "alto_original", "fecha", "sha256")}})
    with open(dst / "fuentes.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(out[0]))
        w.writeheader(); w.writerows(out)
    print(len(out))

if __name__ == "__main__":
    main()
