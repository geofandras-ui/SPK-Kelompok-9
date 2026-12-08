# SPK Pemilihan Lokasi Usaha (Metode SAW)

## Cara menjalankan
Syarat: Python 3.10 atau lebih baru (saat instal di Windows, centang "Add Python to PATH").

Windows: klik dua kali `jalankan.bat`.

Manual (semua sistem operasi):

    pip install -r requirements.txt
    python app.py

Buka http://127.0.0.1:5000 lalu login: **admin** / **admin123**.

Internet hanya diperlukan sekali, saat memasang Flask. Pasang sebelum hari demo.

## Struktur
| Berkas | Isi |
|---|---|
| `saw.py` | Perhitungan metode SAW |
| `app.py` | Rute web, login, validasi input |
| `database.py` | Struktur tabel dan data contoh |
| `spk.db` | Database SQLite |
| `templates/`, `static/` | Tampilan |
| `test_app.py` | Pengujian otomatis: `python -m unittest -v` |

Data yang digunakan adalah **data simulasi**, bukan hasil survei.
