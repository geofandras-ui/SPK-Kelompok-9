"""Akses database SQLite dan data awal (data simulasi)."""
import os
import sqlite3

from werkzeug.security import generate_password_hash

DB_PATH = os.environ.get(
    "SPK_DB", os.path.join(os.path.dirname(os.path.abspath(__file__)), "spk.db")
)

SKEMA = """
CREATE TABLE IF NOT EXISTS users (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    username TEXT NOT NULL UNIQUE,
    password TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS alternatif (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kode TEXT NOT NULL UNIQUE,
    nama TEXT NOT NULL,
    keterangan TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS kriteria (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kode TEXT NOT NULL UNIQUE,
    nama TEXT NOT NULL,
    jenis TEXT NOT NULL CHECK (jenis IN ('benefit','cost')),
    bobot REAL NOT NULL DEFAULT 0,
    tipe TEXT NOT NULL CHECK (tipe IN ('angka','skala')),
    satuan TEXT DEFAULT '',
    keterangan TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS penilaian (
    alternatif_id INTEGER NOT NULL REFERENCES alternatif(id) ON DELETE CASCADE,
    kriteria_id INTEGER NOT NULL REFERENCES kriteria(id) ON DELETE CASCADE,
    nilai REAL NOT NULL CHECK (nilai > 0),
    PRIMARY KEY (alternatif_id, kriteria_id)
);
"""

ALTERNATIF = [
    ("A1", "Ruko Jl. Dr. Mansyur", "Dekat kawasan kampus"),
    ("A2", "Ruko Jl. Setia Budi", "Kawasan komersial"),
    ("A3", "Ruko Jl. Willem Iskandar", "Dekat kawasan pendidikan"),
    ("A4", "Ruko Jl. Jamin Ginting", "Jalur lintas utama"),
    ("A5", "Ruko Jl. Marelan Raya", "Kawasan permukiman"),
]

# kode, nama, jenis, bobot(%), tipe, satuan, keterangan
KRITERIA = [
    ("C1", "Harga Sewa", "cost", 30, "angka", "juta Rp/tahun",
     "Biaya sewa per tahun. Semakin murah semakin baik."),
    ("C2", "Aksesibilitas", "benefit", 25, "skala", "skala 1-5",
     "1 sangat sulit, 2 sulit, 3 cukup, 4 mudah, 5 sangat mudah dijangkau."),
    ("C3", "Kepadatan Penduduk", "benefit", 25, "angka", "jiwa/km²",
     "Perkiraan jumlah penduduk per km². Semakin padat semakin besar pasar."),
    ("C4", "Tingkat Persaingan", "cost", 20, "skala", "skala 1-5",
     "Usaha sejenis radius 500 m: 1 = 0-1, 2 = 2-3, 3 = 4-5, 4 = 6-7, 5 = 8 atau lebih."),
]

# baris = alternatif A1..A5, kolom = C1..C4
NILAI = [
    [35, 5, 12500, 5],
    [30, 4, 9800, 4],
    [20, 4, 8700, 2],
    [25, 3, 11000, 3],
    [15, 2, 7200, 2],
]


def koneksi():
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    con.execute("PRAGMA foreign_keys = ON")
    return con


def isi_data_contoh(con):
    """Kembalikan alternatif, kriteria, dan penilaian ke data awal."""
    for tabel in ("penilaian", "alternatif", "kriteria"):
        con.execute(f"DELETE FROM {tabel}")
    id_alt = [
        con.execute("INSERT INTO alternatif (kode,nama,keterangan) VALUES (?,?,?)", a).lastrowid
        for a in ALTERNATIF
    ]
    id_krit = [
        con.execute(
            "INSERT INTO kriteria (kode,nama,jenis,bobot,tipe,satuan,keterangan) "
            "VALUES (?,?,?,?,?,?,?)", k).lastrowid
        for k in KRITERIA
    ]
    for i, baris in enumerate(NILAI):
        for j, x in enumerate(baris):
            con.execute("INSERT INTO penilaian VALUES (?,?,?)", (id_alt[i], id_krit[j], x))


def inisialisasi():
    con = koneksi()
    with con:
        con.executescript(SKEMA)
        if not con.execute("SELECT 1 FROM users").fetchone():
            con.execute(
                "INSERT INTO users (username,password) VALUES (?,?)",
                ("admin", generate_password_hash("admin123")),
            )
            isi_data_contoh(con)
    con.close()
