"""Busca y descarga fotografías candidatas de Wikimedia Commons con licencia libre.

Uso:  python herramientas/buscar_candidatos.py _candidatos
Guarda miniaturas (1280 px de ancho) y un CSV con fuente, autor y licencia.
La selección final se hace por inspección visual (ver dataset/DATASET.md).
"""
import csv
import hashlib
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://commons.wikimedia.org/w/api.php"
UA = "PDI-ESCOM-academic-project/1.0 (classical image processing coursework)"
CONSULTAS = [
    "dark street at night", "street at night streetlights", "residential street night",
    "unlit street night", "poorly lit street", "alley at night", "night road wet asphalt",
    "street night rain reflections", "avenue at night traffic", "street lamp night sidewalk",
    "calle de noche", "calle nocturna alumbrado", "night street Mexico", "barrio de noche calle",
    "village street at night", "suburban street night", "night pedestrian path lamps",
    "park path at night", "street light outage", "dark road night", "night street India",
    "night street Brazil", "night street Japan residential", "night street snow",
    "parking lot at night", "underpass at night", "night street fog",
]
LIC_OK = re.compile(r"^(cc0|cc[- ]by(-sa)?[- ]?\d|public domain|pd)", re.I)


def pedir(params):
    url = API + "?" + urllib.parse.urlencode(params)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.load(r)


def limpiar(html):
    return re.sub(r"<[^>]+>", "", html or "").strip()


def main(destino: Path, por_consulta=25):
    destino.mkdir(parents=True, exist_ok=True)
    filas, vistos = [], set()
    for q in CONSULTAS:
        datos = pedir({
            "action": "query", "format": "json", "generator": "search",
            "gsrsearch": f"filetype:bitmap {q}", "gsrnamespace": 6, "gsrlimit": por_consulta,
            "prop": "imageinfo", "iiprop": "url|extmetadata|size|mime", "iiurlwidth": 1280,
        })
        for p in (datos.get("query", {}).get("pages", {}) or {}).values():
            t = p["title"]
            if t in vistos or "imageinfo" not in p:
                continue
            vistos.add(t)
            ii = p["imageinfo"][0]
            md = ii.get("extmetadata", {})
            lic = md.get("LicenseShortName", {}).get("value", "")
            if not LIC_OK.match(lic) or ii.get("mime") != "image/jpeg":
                continue
            if min(ii.get("width", 0), ii.get("height", 0)) < 480:
                continue
            nombre = "c%04d.jpg" % len(filas)
            try:
                req = urllib.request.Request(ii["thumburl"], headers={"User-Agent": UA})
                with urllib.request.urlopen(req, timeout=60) as r:
                    datos_img = r.read()
            except Exception as e:  # noqa: BLE001
                print("fallo", t, e)
                continue
            (destino / nombre).write_bytes(datos_img)
            filas.append({
                "candidato": nombre, "titulo": t, "consulta": q,
                "pagina": ii.get("descriptionurl", ""), "url_descarga": ii["thumburl"],
                "ancho_original": ii.get("width"), "alto_original": ii.get("height"),
                "autor": limpiar(md.get("Artist", {}).get("value", ""))[:150],
                "licencia": lic, "url_licencia": md.get("LicenseUrl", {}).get("value", ""),
                "fecha": limpiar(md.get("DateTimeOriginal", {}).get("value", ""))[:40],
                "sha256": hashlib.sha256(datos_img).hexdigest(),
            })
            time.sleep(0.2)
        print(q, "->", len(filas))
    with open(destino / "candidatos.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(filas[0].keys()))
        w.writeheader()
        w.writerows(filas)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
