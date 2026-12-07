"""Pruebas de software (verifican la implementación, no la validez experimental del método)."""
import sys
import unittest
from pathlib import Path

import cv2
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "app"))
from iluminacion import pipeline, umbrales  # noqa: E402


class TestUmbrales(unittest.TestCase):
    def test_otsu_coincide_con_opencv(self):
        rng = np.random.default_rng(0)
        v = np.concatenate([rng.normal(40, 8, 4000), rng.normal(150, 15, 6000)]).clip(0, 255).astype(np.uint8)
        t_cv, _ = cv2.threshold(v.reshape(1, -1), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        self.assertLessEqual(abs(umbrales.otsu(v) - t_cv), 1)

    def test_kapur_separa_modos(self):
        v = np.concatenate([np.full(500, 30), np.full(500, 200)]).astype(np.uint8)
        self.assertTrue(30 <= umbrales.kapur(v) < 200)

    def test_histograma_suma(self):
        v = np.arange(256, dtype=np.uint8).repeat(3)
        h = umbrales.histograma(v)
        self.assertEqual(h.sum(), 768)
        self.assertTrue(np.all(h == 3))


class TestPipeline(unittest.TestCase):
    def escena(self):
        """Suelo sintético: mitad izquierda oscura (20) y derecha iluminada (140)."""
        img = np.full((300, 400, 3), 140, np.uint8)
        img[:, :200] = 20
        return img

    def test_detecta_mitad_oscura(self):
        res = pipeline.analizar(self.escena(), roi=np.ones((300, 400), bool))
        self.assertAlmostEqual(res.indicadores["fraccion_oscura"], 0.5, delta=0.03)
        self.assertEqual(res.indicadores["zonas_oscuras"], 1)

    def test_escena_iluminada_sin_zonas(self):
        img = np.full((300, 400, 3), 160, np.uint8)
        res = pipeline.analizar(img, roi=np.ones((300, 400), bool))
        self.assertEqual(res.indicadores["zonas_oscuras"], 0)
        self.assertEqual(res.indicadores["categoria"], 1)

    def test_fourier_equivale_a_gaussiano_espacial(self):
        rng = np.random.default_rng(1)
        f = rng.uniform(0, 255, (120, 160)).astype(np.float32)
        a = pipeline.filtro_gaussiano_fourier(f, 4)
        b = cv2.GaussianBlur(f, (0, 0), 4, borderType=cv2.BORDER_REFLECT)
        self.assertLess(np.abs(a - b)[15:-15, 15:-15].max(), 0.5)

    def test_fuente_circular(self):
        img = np.full((300, 400), 30, np.uint8)
        cv2.circle(img, (200, 100), 12, 255, -1)
        _, _, lista, _ = pipeline.detectar_fuentes(img, pipeline.PARAMETROS)
        self.assertEqual(len(lista), 1)
        self.assertEqual(lista[0]["tipo"], "puntual")
        self.assertGreater(lista[0]["circularidad"], 0.8)

    def test_poligono_y_salida_en_rango(self):
        res = pipeline.analizar(self.escena(), poligono=[(0, 0.5), (1, 0.5), (1, 1), (0, 1)])
        self.assertFalse(res.roi[:100].any())
        self.assertTrue(res.mascara_oscura[~res.roi].sum() == 0)


if __name__ == "__main__":
    unittest.main()
