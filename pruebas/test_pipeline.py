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


class TestAjustesV3(unittest.TestCase):
    """Una prueba por cada ajuste de la v3_Calibrada (auditoría «Bajo la lupa»)."""
    BASE = {"normalizar_exposicion": False, "umbral_hibrido": False, "regla_mojado": False}

    def test_reflejo_en_suelo_cuenta_como_luz(self):
        img = np.full((300, 400, 3), 30, np.uint8)
        cv2.circle(img, (200, 220), 10, (255, 255, 255), -1)         # charco brillante dentro del suelo
        roi = np.zeros((300, 400), bool); roi[150:] = True
        excl = pipeline.analizar(img, roi=roi, lado_max=400, **{**self.BASE, "reflejos_suelo": "excluir"})
        evid = pipeline.analizar(img, roi=roi, lado_max=400, **{**self.BASE, "reflejos_suelo": "evidencia"})
        self.assertFalse(excl.etapas["valida"][220, 200])
        self.assertTrue(evid.etapas["valida"][220, 200])
        self.assertGreater(evid.indicadores["fraccion_reflejos_suelo"], 0)
        self.assertEqual(evid.indicadores["fuentes_luz"], 0)          # el reflejo no se cuenta como lámpara

    def test_normalizacion_de_exposicion_acotada(self):
        p = {**pipeline.PARAMETROS, "nivel_referencia": 95.0, "percentil_referencia": 90,
             "ganancia_min": 0.6, "ganancia_max": 1.0}
        valida = np.ones((50, 50), bool)
        _, g_claro = pipeline.normalizar_exposicion(np.full((50, 50), 200, np.float32), valida, p)
        _, g_oscuro = pipeline.normalizar_exposicion(np.full((50, 50), 20, np.float32), valida, p)
        self.assertAlmostEqual(g_claro, 0.6)      # foto sobreexpuesta: se oscurece, con límite
        self.assertAlmostEqual(g_oscuro, 1.0)     # escena oscura de verdad: no se aclara

    def test_umbral_hibrido_marca_oscuridad_relativa(self):
        L = np.full((200, 200), 140, np.float32); L[:, :100] = 60      # 60 > 45, pero es 0.43 del entorno
        valida = np.ones_like(L, bool); sin = np.zeros_like(valida)
        p = {**pipeline.PARAMETROS, "umbral_hibrido": True, "umbral_alto": 70, "alfa_relativo": 0.6,
             "envolvente": 81, "regla_mojado": False}
        fijo = pipeline.segmentar(L, valida, sin, 45, {**p, "umbral_hibrido": False})
        hib = pipeline.segmentar(L, valida, sin, 45, p)
        self.assertFalse(fijo[:, :100].any())
        self.assertTrue(hib[:, 60:100].all())
        self.assertFalse(hib[:, 100:].any())

    def test_regla_de_suelo_mojado(self):
        L = np.full((200, 200), 140, np.float32); L[:, :100] = 60
        valida = np.ones_like(L, bool)
        reflejos = np.zeros_like(valida); reflejos[100, 80] = True
        p = {**pipeline.PARAMETROS, "umbral_hibrido": True, "umbral_alto": 70, "alfa_relativo": 0.6,
             "envolvente": 81, "regla_mojado": True, "vecindad_reflejo": 31}
        m = pipeline.segmentar(L, valida, reflejos, 45, p)
        self.assertFalse(m[100, 80])             # junto al reflejo no se marca oscuro
        self.assertTrue(m[10, 90])               # lejos del reflejo sí

    def test_v2_se_reproduce(self):
        img = np.full((300, 400, 3), 140, np.uint8); img[:, :200] = 20
        a = pipeline.analizar(img, roi=np.ones((300, 400), bool), **pipeline.VERSIONES["v2"])
        self.assertAlmostEqual(a.indicadores["fraccion_oscura"], 0.5, delta=0.03)
        self.assertEqual(a.indicadores["version"], "v2")


if __name__ == "__main__":
    unittest.main()
