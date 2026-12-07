"""Genera láminas con rejilla 8x6 para la anotación por celdas (protocolo en dataset/ANOTACION.md)."""
import sys
from pathlib import Path
import cv2
import numpy as np
COLS, FILAS = 8, 6

def con_rejilla(im, w=640):
    h = int(im.shape[0] * w / im.shape[1])
    im = cv2.resize(im, (w, h), interpolation=cv2.INTER_AREA)
    for c in range(1, COLS):
        x = round(c * w / COLS); cv2.line(im, (x, 0), (x, h), (0, 255, 255), 1)
    for r in range(1, FILAS):
        y = round(r * h / FILAS); cv2.line(im, (0, y), (w, y), (0, 255, 255), 1)
    for r in range(FILAS):
        for c in range(COLS):
            t = f"{'ABCDEF'[r]}{c+1}"
            p = (round(c * w / COLS) + 3, round(r * h / FILAS) + 13)
            cv2.putText(im, t, p, cv2.FONT_HERSHEY_SIMPLEX, 0.38, (0, 0, 0), 3)
            cv2.putText(im, t, p, cv2.FONT_HERSHEY_SIMPLEX, 0.38, (0, 255, 255), 1)
    return im

def main(carpeta, salida, por_lamina=2):
    fs = sorted(Path(carpeta).glob("n*.jpg")); Path(salida).mkdir(parents=True, exist_ok=True)
    for k in range(0, len(fs), por_lamina):
        ims = []
        for f in fs[k:k+por_lamina]:
            im = con_rejilla(cv2.imdecode(np.fromfile(str(f), np.uint8), cv2.IMREAD_COLOR))
            cv2.putText(im, f.stem, (540, im.shape[0]-10), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0,0,0), 4)
            cv2.putText(im, f.stem, (540, im.shape[0]-10), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255,255,255), 2)
            ims.append(im)
        H = max(i.shape[0] for i in ims)
        ims = [cv2.copyMakeBorder(i, 0, H-i.shape[0], 0, 6, cv2.BORDER_CONSTANT) for i in ims]
        cv2.imwrite(str(Path(salida)/f"lam_{k//por_lamina:02d}.jpg"), np.hstack(ims), [cv2.IMWRITE_JPEG_QUALITY, 90])

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
