import os
import re
import tempfile
import unittest
from fractions import Fraction as F

os.environ["SPK_DB"] = os.path.join(tempfile.mkdtemp(), "uji.db")

import app as aplikasi  # noqa: E402

# Dihitung dengan pecahan eksak, terpisah dari saw.py
HARAPAN = [
    ("A3", F(30, 100) * F(15, 20) + F(25, 100) * F(4, 5) + F(25, 100) * F(8700, 12500) + F(20, 100) * F(2, 2)),
    ("A5", F(30, 100) * F(15, 15) + F(25, 100) * F(2, 5) + F(25, 100) * F(7200, 12500) + F(20, 100) * F(2, 2)),
    ("A1", F(30, 100) * F(15, 35) + F(25, 100) * F(5, 5) + F(25, 100) * F(12500, 12500) + F(20, 100) * F(2, 5)),
    ("A4", F(30, 100) * F(15, 25) + F(25, 100) * F(3, 5) + F(25, 100) * F(11000, 12500) + F(20, 100) * F(2, 3)),
    ("A2", F(30, 100) * F(15, 30) + F(25, 100) * F(4, 5) + F(25, 100) * F(9800, 12500) + F(20, 100) * F(2, 4)),
]


class UjiAplikasi(unittest.TestCase):
    def setUp(self):
        with aplikasi.app.app_context():
            with aplikasi.db():
                aplikasi.database.isi_data_contoh(aplikasi.db())
        self.c = aplikasi.app.test_client()
        self.post("/login", username="admin", password="admin123")

    def token(self):
        self.c.get("/login")
        with self.c.session_transaction() as s:
            return s["csrf"]

    def post(self, url, **data):
        return self.c.post(url, data={"csrf": self.token(), **data}, follow_redirects=True)

    def hasil(self):
        with aplikasi.app.app_context():
            return aplikasi.jalankan_saw()

    def form_nilai(self, ganti=None):
        alt, krit, nilai, _, _ = self.hasil()
        data = {f"x{i}_{j}": f"{v:g}" for (i, j), v in nilai.items()}
        for (a, k), v in (ganti or {}).items():
            i = next(x["id"] for x in alt if x["kode"] == a)
            j = next(x["id"] for x in krit if x["kode"] == k)
            data[f"x{i}_{j}"] = v
        return data

    def form_bobot(self, *w):
        return {f'w{k["id"]}': str(v) for k, v in zip(self.hasil()[1], w)}

    def test_sesuai_hitungan_manual(self):
        ranking = self.hasil()[3]["ranking"]
        self.assertEqual([h["kode"] for h in ranking], [k for k, _ in HARAPAN])
        for h, (_, v) in zip(ranking, HARAPAN):
            self.assertAlmostEqual(h["v"], float(v), places=12)

    def test_semua_halaman(self):
        for url in ["/", "/alternatif", "/kriteria", "/bobot", "/penilaian", "/perhitungan",
                    "/hasil", "/hasil/unduh", "/password", "/alternatif/tambah", "/kriteria/tambah"]:
            self.assertEqual(self.c.get(url).status_code, 200, url)

    def test_wajib_login_dan_csrf(self):
        tamu = aplikasi.app.test_client()
        self.assertEqual(tamu.get("/hasil").status_code, 302)
        self.assertEqual(self.c.post("/reset", data={}).status_code, 400)
        r = self.post("/logout")
        self.assertIn("Masuk", r.get_data(as_text=True))
        r = self.post("/login", username="admin", password="salah")
        self.assertIn("salah", r.get_data(as_text=True))

    def test_ubah_bobot(self):
        self.post("/bobot", **self.form_bobot(50, 20, 10, 20))
        self.assertEqual(self.hasil()[3]["ranking"][0]["kode"], "A5")

    def test_bobot_tidak_100_ditolak(self):
        r = self.post("/bobot", **self.form_bobot(40, 25, 25, 20))
        self.assertIn("Total bobot harus 100%", r.get_data(as_text=True))
        self.assertEqual(self.hasil()[1][0]["bobot"], 30)

    def test_ubah_nilai(self):
        self.post("/penilaian", **self.form_nilai({("A1", "C1"): "18"}))
        self.assertEqual(self.hasil()[3]["ranking"][0]["kode"], "A1")

    def test_nilai_tidak_valid_ditolak(self):
        for kunci, v in [(("A1", "C1"), "0"), (("A1", "C1"), "abc"), (("A1", "C1"), "nan"),
                         (("A1", "C2"), "6"), (("A1", "C4"), "2.5"), (("A1", "C3"), "")]:
            r = self.post("/penilaian", **self.form_nilai({kunci: v}))
            self.assertIn("Tidak disimpan", r.get_data(as_text=True), v)
        self.test_sesuai_hitungan_manual()

    def test_crud_alternatif(self):
        self.post("/alternatif/tambah", kode="a6", nama="Lokasi Baru", keterangan="")
        self.assertIn("A6-C1", self.hasil()[4])
        i = next(a["id"] for a in self.hasil()[0] if a["kode"] == "A6")
        self.post(f"/alternatif/{i}/ubah", kode="A6", nama="Nama Ubah", keterangan="")
        self.assertIn("Nama Ubah", self.c.get("/alternatif").get_data(as_text=True))
        r = self.post("/alternatif/tambah", kode="A1", nama="Ganda", keterangan="")
        self.assertIn("sudah digunakan", r.get_data(as_text=True))
        self.post(f"/alternatif/{i}/hapus")
        self.assertIsNone(self.hasil()[4])

    def test_crud_kriteria(self):
        self.post("/kriteria/tambah", kode="C5", nama="Parkir", jenis="benefit",
                  tipe="skala", satuan="", keterangan="")
        self.post("/bobot", **self.form_bobot(25, 25, 20, 20, 10))
        alt, krit, *_ = self.hasil()
        self.assertIn("A1-C5", self.hasil()[4])
        self.post("/penilaian", **{**self.form_nilai(),
                  **{f'x{a["id"]}_{krit[4]["id"]}': "3" for a in alt}})
        self.assertIsNone(self.hasil()[4])
        self.post(f'/kriteria/{krit[4]["id"]}/hapus')
        self.assertIn("Total bobot", self.hasil()[4])


if __name__ == "__main__":
    unittest.main()
