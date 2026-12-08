"""Metode SAW (Simple Additive Weighting).

Modul ini murni berisi perhitungan (tanpa Flask / database) agar mudah
diperiksa dan dicocokkan dengan perhitungan manual.

    Benefit : r_ij = x_ij / max(x_j)
    Cost    : r_ij = min(x_j) / x_ij
    V_i     = jumlah (w_j * r_ij)
"""


def hitung_saw(alternatif, kriteria, nilai):
    """Hitung SAW.

    alternatif : list dict {id, kode, nama}
    kriteria   : list dict {id, kode, nama, jenis, bobot}  (bobot dalam persen)
    nilai      : dict {(alternatif_id, kriteria_id): angka > 0}
    """
    if len(alternatif) < 2:
        raise ValueError("Minimal harus ada 2 alternatif.")
    if not kriteria:
        raise ValueError("Data kriteria masih kosong.")

    total_bobot = sum(k["bobot"] for k in kriteria)
    if abs(total_bobot - 100) > 1e-6:
        raise ValueError(
            f"Total bobot harus 100%, saat ini {total_bobot:g}%. "
            "Perbaiki di menu Bobot Kriteria."
        )

    kosong = [
        f'{a["kode"]}-{k["kode"]}'
        for a in alternatif
        for k in kriteria
        if (a["id"], k["id"]) not in nilai
    ]
    if kosong:
        raise ValueError("Penilaian belum lengkap: " + ", ".join(kosong))

    # Langkah 1: nilai pembagi tiap kriteria (max untuk benefit, min untuk cost)
    pembagi = {}
    for k in kriteria:
        kolom = [nilai[(a["id"], k["id"])] for a in alternatif]
        if min(kolom) <= 0:
            raise ValueError(f'Semua nilai {k["kode"]} harus lebih dari 0.')
        pembagi[k["id"]] = max(kolom) if k["jenis"] == "benefit" else min(kolom)

    # Langkah 2 dan 3: normalisasi, pembobotan, dan nilai preferensi
    normal, terbobot, hasil = {}, {}, []
    for a in alternatif:
        total = 0.0
        for k in kriteria:
            kunci = (a["id"], k["id"])
            x = nilai[kunci]
            if k["jenis"] == "benefit":
                r = x / pembagi[k["id"]]
            else:
                r = pembagi[k["id"]] / x
            normal[kunci] = r
            terbobot[kunci] = (k["bobot"] / 100) * r
            total += terbobot[kunci]
        hasil.append({**a, "v": total})

    # Langkah 4: perankingan (nilai V sama mendapat peringkat sama)
    hasil.sort(key=lambda h: (-round(h["v"], 10), h["id"]))
    for i, h in enumerate(hasil):
        sama = i > 0 and round(h["v"], 10) == round(hasil[i - 1]["v"], 10)
        h["rank"] = hasil[i - 1]["rank"] if sama else i + 1

    return {"pembagi": pembagi, "normal": normal, "terbobot": terbobot, "ranking": hasil}
