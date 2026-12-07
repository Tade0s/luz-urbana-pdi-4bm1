"""Crea los ZIP de entrega en ZIP_entrega/.

* Entrega_PDI_4BM1_Luz_Urbana_completa.zip: todo el proyecto, incluido el ejecutable.
* Entrega_PDI_4BM1_Luz_Urbana_sin_exe.zip: lo mismo sin el ejecutable (para Classroom si el
  límite de tamaño es un problema; el .exe se sube aparte o se reconstruye con el README).

Se excluyen cachés, compilaciones, la versión anterior y las imágenes candidatas descartadas.
"""
import zipfile
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
DESTINO = RAIZ / "ZIP_entrega"
INCLUIR = ["README.md", "requirements.txt", ".gitignore", "app", "dataset", "experimentos", "herramientas",
           "pruebas", "informe", "presentacion", "bitacora", "ejecutable"]
EXCLUIR_PARTES = {"__pycache__", "build", "dist", ".venv", ".git"}
EXCLUIR_SUFIJOS = {".pyc", ".spec", ".log"}
CARPETA = "Proyecto_PDI_4BM1_Luz_Urbana"


def archivos(sin_exe):
    for nombre in INCLUIR:
        ruta = RAIZ / nombre
        if sin_exe and nombre == "ejecutable":
            continue
        candidatos = [ruta] if ruta.is_file() else sorted(p for p in ruta.rglob("*") if p.is_file())
        for p in candidatos:
            rel = p.relative_to(RAIZ)
            if EXCLUIR_PARTES & set(rel.parts) or p.suffix in EXCLUIR_SUFIJOS or p.name.startswith("~$"):
                continue
            yield p, rel


def crear(nombre, sin_exe):
    DESTINO.mkdir(exist_ok=True)
    salida = DESTINO / nombre
    n = 0
    with zipfile.ZipFile(salida, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for p, rel in archivos(sin_exe):
            z.write(p, Path(CARPETA) / rel)
            n += 1
    print(f"{salida.name}: {n} archivos, {salida.stat().st_size / 2**20:.1f} MB")


if __name__ == "__main__":
    crear("Entrega_PDI_4BM1_Luz_Urbana_completa.zip", sin_exe=False)
    crear("Entrega_PDI_4BM1_Luz_Urbana_sin_exe.zip", sin_exe=True)
