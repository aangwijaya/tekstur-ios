import tempfile
import unittest
from pathlib import Path

import numpy as np
from PIL import Image

import uji_warna as u


class Warna(unittest.TestCase):
    def test_hex_bolak_balik(self):
        for kode in ("#CD2527", "#FCE0BB", "#000000", "#FFFFFF"):
            self.assertEqual(u.linear_ke_hex(u.hex_ke_linear(kode)), kode)

    def test_delta_e_sesuai_data_acuan(self):
        # Pasangan dari Sharma dkk. (2005), "The CIEDE2000 Color-Difference Formula".
        for a, b, harapan in [((50, 2.6772, -79.7751), (50, 0, -82.7485), 2.0425),
                              ((50, 2.5, 0), (73, 25, -18), 27.1492),
                              ((2.0776, 0.0795, -1.1350), (0.9033, -0.0636, -0.5514), 0.9082)]:
            self.assertAlmostEqual(u.delta_e(a, b), harapan, places=4)

    def test_putih_di_lab(self):
        np.testing.assert_allclose(u.ke_lab([1, 1, 1]), [100, 0, 0], atol=0.02)


class Swatch(unittest.TestCase):
    def foto(self, lampu, pigmen):
        a = np.zeros((100, 200, 3))
        a[:, :100] = np.array(lampu) * u.PANTULAN_KERTAS
        a[:, 100:] = np.array(lampu) * pigmen
        return u.ke_gambar(a)

    def test_warna_lampu_terhapus(self):
        pigmen = u.hex_ke_linear("#CD2527")
        for lampu in ([0.8, 0.8, 0.8], [0.95, 0.7, 0.45]):
            hasil = u.ukur_swatch(self.foto(lampu, pigmen))
            self.assertLess(u.delta_e(u.ke_lab(hasil), u.ke_lab(pigmen)), 1)

    def test_kertas_terlalu_terang_ditolak(self):
        with self.assertRaises(ValueError):
            u.ukur_swatch(self.foto([1.2, 1.2, 1.2], u.hex_ke_linear("#CD2527")))


class Simulasi(unittest.TestCase):
    def setUp(self):
        self.foto = np.full((60, 60, 3), 0.3)
        self.foto[:, 30:] *= 0.5
        self.masker = np.zeros((60, 60))
        self.masker[20:40, 10:50] = 1

    def test_di_luar_bibir_tidak_berubah(self):
        hasil = u.warnai(self.foto, self.masker, u.hex_ke_linear("#CD2527"))
        np.testing.assert_array_equal(hasil[self.masker == 0], self.foto[self.masker == 0])

    def test_opasitas_penuh_memberi_warna_shade(self):
        rata = np.full((60, 60, 3), 0.3)
        hasil = u.warnai(rata, self.masker, u.hex_ke_linear("#CD2527"), opasitas=1)
        self.assertEqual(u.linear_ke_hex(u.warna_bibir(hasil, self.masker)), "#CD2527")

    def test_bayangan_bibir_tetap_ada(self):
        hasil = u.terang(u.warnai(self.foto, self.masker, u.hex_ke_linear("#CD2527")))
        self.assertGreater(hasil[30, 15], hasil[30, 45])

    def test_celah_mulut_tidak_diwarnai(self):
        luar = np.array([(10, 10), (90, 10), (90, 90), (10, 90)], float)
        dalam = np.array([(30, 40), (70, 40), (70, 60), (30, 60)], float)
        m = u.masker_bibir((100, 100), luar, dalam)
        self.assertEqual((m[50, 50], m[25, 50], m[2, 2]), (0, 1, 0))


class Penilaian(unittest.TestCase):
    kunci = {"1": {"asli": "merah", "pilihan": {"A": "nude", "B": "merah"}}}

    def test_benar_dan_tertukar(self):
        self.assertEqual(u.nilai(self.kunci, [("Ani", "1", "b"), ("Budi", "1", "A")]),
                         (1, 2, {("merah", "nude"): 1}))

    def test_jawaban_ganda_dan_asing_ditolak(self):
        for baris in ([("Ani", "1", "A"), ("ani ", "1", "B")], [("Ani", "9", "A")], [("Ani", "1", "Z")]):
            with self.assertRaises(ValueError):
                u.nilai(self.kunci, baris)


class Folder(unittest.TestCase):
    def test_folder_di_dalam_repo_ditolak(self):
        with tempfile.TemporaryDirectory() as t:
            (Path(t) / ".git").mkdir()
            (Path(t) / "data").mkdir()
            with self.assertRaises(SystemExit):
                u.folder_data(str(Path(t) / "data"))


if __name__ == "__main__":
    unittest.main()
