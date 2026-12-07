"""Genera hojas de contactos numeradas para inspección visual de candidatos."""
import sys
from pathlib import Path
import cv2
import numpy as np

def main(carpeta, salida, por_hoja=48, cols=8, w=240, h=170):
    fs = sorted(Path(carpeta).glob("c*.jpg"))
    Path(salida).mkdir(parents=True, exist_ok=True)
    for k in range(0, len(fs), por_hoja):
        lote = fs[k:k + por_hoja]
        filas = (len(lote) + cols - 1) // cols
        hoja = np.zeros((filas * h, cols * w, 3), np.uint8)
        for i, f in enumerate(lote):
            im = cv2.imdecode(np.fromfile(str(f), np.uint8), cv2.IMREAD_COLOR)
            if im is None:
                continue
            im = cv2.resize(im, (w - 4, h - 4))
            r, c = divmod(i, cols)
            hoja[r*h+2:r*h+h-2, c*w+2:c*w+w-2] = im
            cv2.putText(hoja, f.stem[1:], (c*w+6, r*h+22), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 4)
            cv2.putText(hoja, f.stem[1:], (c*w+6, r*h+22), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)
        cv2.imwrite(str(Path(salida) / f"hoja_{k // por_hoja:02d}.jpg"), hoja, [cv2.IMWRITE_JPEG_QUALITY, 85])

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
