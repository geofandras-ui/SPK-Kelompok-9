"""Aplikasi web SPK Pemilihan Lokasi Usaha - metode SAW."""
import csv
import io
import math
import os
import secrets
import sqlite3
from functools import wraps

from flask import (Flask, Response, abort, flash, g, redirect, render_template,
                   request, session, url_for)
from werkzeug.security import check_password_hash, generate_password_hash

import database
from saw import hitung_saw

app = Flask(__name__)
app.secret_key = os.environ.get("SPK_SECRET") or secrets.token_hex(32)
database.inisialisasi()


# ---------------------------------------------------------------- utilitas
def db():
    if "db" not in g:
        g.db = database.koneksi()
    return g.db


@app.teardown_appcontext
def tutup_db(_exc):
    con = g.pop("db", None)
    if con is not None:
        con.close()


def semua(sql, args=()):
    return [dict(r) for r in db().execute(sql, args).fetchall()]


def data_alternatif():
    return semua("SELECT * FROM alternatif ORDER BY LENGTH(kode), kode")


def data_kriteria():
    return semua("SELECT * FROM kriteria ORDER BY LENGTH(kode), kode")


def data_nilai():
    return {(r["alternatif_id"], r["kriteria_id"]): r["nilai"]
            for r in semua("SELECT * FROM penilaian")}


def ke_angka(teks):
    """Ubah input pengguna menjadi angka. Koma diterima sebagai desimal."""
    angka = float(str(teks).strip().replace(",", "."))
    if not math.isfinite(angka):
        raise ValueError
    return angka


@app.template_filter("angka")
def format_angka(x):
    return f"{x:.10f}".rstrip("0").rstrip(".")


@app.template_filter("d4")
def format_d4(x):
    return f"{x:.4f}"


def wajib_login(fungsi):
    @wraps(fungsi)
    def bungkus(*args, **kwargs):
        if "user" not in session:
            return redirect(url_for("login"))
        return fungsi(*args, **kwargs)
    return bungkus


@app.before_request
def cek_csrf():
    if request.method == "POST":
        token = session.get("csrf")
        if not token or not secrets.compare_digest(
                token.encode(), request.form.get("csrf", "").encode()):
            abort(400, "Sesi formulir tidak valid. Muat ulang halaman.")


@app.context_processor
def kirim_csrf():
    if "csrf" not in session:
        session["csrf"] = secrets.token_hex(16)
    return {"csrf": session["csrf"]}


def jalankan_saw():
    alt, krit, nilai = data_alternatif(), data_kriteria(), data_nilai()
    try:
        return alt, krit, nilai, hitung_saw(alt, krit, nilai), None
    except ValueError as e:
        return alt, krit, nilai, None, str(e)


# ---------------------------------------------------------------- autentikasi
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        u = db().execute("SELECT * FROM users WHERE username=?",
                         (request.form.get("username", "").strip(),)).fetchone()
        if u and check_password_hash(u["password"], request.form.get("password", "")):
            session.clear()
            session["user"] = u["username"]
            return redirect(url_for("dashboard"))
        flash("Username atau password salah.", "error")
    return render_template("login.html")


@app.route("/logout", methods=["POST"])
@wajib_login
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/password", methods=["GET", "POST"])
@wajib_login
def password():
    if request.method == "POST":
        u = db().execute("SELECT * FROM users WHERE username=?", (session["user"],)).fetchone()
        baru = request.form.get("baru", "")
        if not check_password_hash(u["password"], request.form.get("lama", "")):
            flash("Password lama salah.", "error")
        elif len(baru) < 6 or baru != request.form.get("ulang", ""):
            flash("Password baru minimal 6 karakter dan konfirmasinya harus sama.", "error")
        else:
            with db():
                db().execute("UPDATE users SET password=? WHERE id=?",
                             (generate_password_hash(baru), u["id"]))
            flash("Password berhasil diganti.", "ok")
            return redirect(url_for("dashboard"))
    return render_template("password.html")


# ---------------------------------------------------------------- dashboard
@app.route("/")
@wajib_login
def dashboard():
    alt, krit, nilai, hasil, galat = jalankan_saw()
    return render_template("dashboard.html", alt=alt, krit=krit, hasil=hasil, galat=galat,
                           terisi=len(nilai), total=len(alt) * len(krit),
                           total_bobot=sum(k["bobot"] for k in krit))


@app.route("/reset", methods=["POST"])
@wajib_login
def reset():
    with db():
        database.isi_data_contoh(db())
    flash("Data dikembalikan ke data contoh.", "ok")
    return redirect(url_for("dashboard"))


# ---------------------------------------------------------------- alternatif
@app.route("/alternatif")
@wajib_login
def alternatif():
    return render_template("alternatif.html", data=data_alternatif())


@app.route("/alternatif/tambah", methods=["GET", "POST"])
@app.route("/alternatif/<int:id_>/ubah", methods=["GET", "POST"])
@wajib_login
def alternatif_form(id_=None):
    item = {"kode": "", "nama": "", "keterangan": ""}
    if id_:
        baris = semua("SELECT * FROM alternatif WHERE id=?", (id_,))
        if not baris:
            abort(404)
        item = baris[0]
    if request.method == "POST":
        item = {k: request.form.get(k, "").strip() for k in ("kode", "nama", "keterangan")}
        item["kode"] = item["kode"].upper()
        if not item["kode"] or not item["nama"]:
            flash("Kode dan nama wajib diisi.", "error")
        else:
            try:
                with db():
                    nilai = (item["kode"], item["nama"], item["keterangan"])
                    if id_:
                        db().execute("UPDATE alternatif SET kode=?,nama=?,keterangan=? "
                                     "WHERE id=?", nilai + (id_,))
                    else:
                        db().execute("INSERT INTO alternatif (kode,nama,keterangan) "
                                     "VALUES (?,?,?)", nilai)
                flash("Alternatif disimpan." + ("" if id_ else " Lengkapi penilaiannya."), "ok")
                return redirect(url_for("alternatif" if id_ else "penilaian"))
            except sqlite3.IntegrityError:
                flash("Kode alternatif sudah digunakan.", "error")
    return render_template("alternatif_form.html", item=item, id_=id_)


@app.route("/alternatif/<int:id_>/hapus", methods=["POST"])
@wajib_login
def alternatif_hapus(id_):
    with db():
        db().execute("DELETE FROM alternatif WHERE id=?", (id_,))
    flash("Alternatif dihapus.", "ok")
    return redirect(url_for("alternatif"))


# ---------------------------------------------------------------- kriteria
@app.route("/kriteria")
@wajib_login
def kriteria():
    return render_template("kriteria.html", data=data_kriteria())


@app.route("/kriteria/tambah", methods=["GET", "POST"])
@app.route("/kriteria/<int:id_>/ubah", methods=["GET", "POST"])
@wajib_login
def kriteria_form(id_=None):
    kolom = ("kode", "nama", "jenis", "tipe", "satuan", "keterangan")
    item = {"kode": "", "nama": "", "jenis": "benefit", "tipe": "angka",
            "satuan": "", "keterangan": ""}
    if id_:
        baris = semua("SELECT * FROM kriteria WHERE id=?", (id_,))
        if not baris:
            abort(404)
        item = baris[0]
    if request.method == "POST":
        item = {k: request.form.get(k, "").strip() for k in kolom}
        item["kode"] = item["kode"].upper()
        galat = None
        if not item["kode"] or not item["nama"]:
            galat = "Kode dan nama wajib diisi."
        elif item["jenis"] not in ("benefit", "cost") or item["tipe"] not in ("angka", "skala"):
            galat = "Jenis atau tipe nilai tidak valid."
        elif id_ and item["tipe"] == "skala":
            lama = semua("SELECT nilai FROM penilaian WHERE kriteria_id=?", (id_,))
            if any(r["nilai"] not in (1, 2, 3, 4, 5) for r in lama):
                galat = "Ada penilaian di luar skala 1-5. Ubah penilaiannya terlebih dahulu."
        if galat:
            flash(galat, "error")
        else:
            try:
                with db():
                    nilai = tuple(item[k] for k in kolom)
                    if id_:
                        db().execute("UPDATE kriteria SET kode=?,nama=?,jenis=?,tipe=?,"
                                     "satuan=?,keterangan=? WHERE id=?", nilai + (id_,))
                    else:
                        db().execute("INSERT INTO kriteria (kode,nama,jenis,tipe,satuan,"
                                     "keterangan) VALUES (?,?,?,?,?,?)", nilai)
                flash("Kriteria disimpan." + ("" if id_ else
                      " Atur bobot (total 100%) lalu isi penilaiannya."), "ok")
                return redirect(url_for("kriteria" if id_ else "bobot"))
            except sqlite3.IntegrityError:
                flash("Kode kriteria sudah digunakan.", "error")
    return render_template("kriteria_form.html", item=item, id_=id_)


@app.route("/kriteria/<int:id_>/hapus", methods=["POST"])
@wajib_login
def kriteria_hapus(id_):
    with db():
        db().execute("DELETE FROM kriteria WHERE id=?", (id_,))
    flash("Kriteria dihapus. Periksa kembali total bobot.", "ok")
    return redirect(url_for("bobot"))


# ---------------------------------------------------------------- bobot
@app.route("/bobot", methods=["GET", "POST"])
@wajib_login
def bobot():
    krit = data_kriteria()
    isian = {k["id"]: format_angka(k["bobot"]) for k in krit}
    if request.method == "POST":
        isian = {k["id"]: request.form.get(f'w{k["id"]}', "") for k in krit}
        try:
            angka = {i: ke_angka(t) for i, t in isian.items()}
        except ValueError:
            flash("Semua bobot harus berupa angka.", "error")
        else:
            total = sum(angka.values())
            if any(w <= 0 for w in angka.values()):
                flash("Setiap bobot harus lebih dari 0.", "error")
            elif abs(total - 100) > 1e-6:
                flash(f"Total bobot harus 100%, saat ini {format_angka(total)}%.", "error")
            else:
                with db():
                    for i, w in angka.items():
                        db().execute("UPDATE kriteria SET bobot=? WHERE id=?", (w, i))
                flash("Bobot disimpan. Hasil ranking otomatis diperbarui.", "ok")
                return redirect(url_for("bobot"))
    return render_template("bobot.html", krit=krit, isian=isian)


# ---------------------------------------------------------------- penilaian
@app.route("/penilaian", methods=["GET", "POST"])
@wajib_login
def penilaian():
    alt, krit = data_alternatif(), data_kriteria()
    isian = {kunci: format_angka(v) for kunci, v in data_nilai().items()}
    if request.method == "POST":
        baru, galat = {}, []
        for a in alt:
            for k in krit:
                kunci = (a["id"], k["id"])
                teks = request.form.get(f'x{a["id"]}_{k["id"]}', "").strip()
                isian[kunci] = teks
                if not teks:
                    galat.append(f'{a["kode"]}-{k["kode"]} belum diisi')
                    continue
                try:
                    x = ke_angka(teks)
                    if x <= 0 or (k["tipe"] == "skala" and x not in (1, 2, 3, 4, 5)):
                        raise ValueError
                    baru[kunci] = x
                except ValueError:
                    galat.append(f'{a["kode"]}-{k["kode"]} tidak valid')
        if galat:
            flash("Tidak disimpan: " + ", ".join(galat) + ".", "error")
        else:
            with db():
                for (i, j), x in baru.items():
                    db().execute("INSERT OR REPLACE INTO penilaian VALUES (?,?,?)", (i, j, x))
            flash("Penilaian disimpan. Hasil ranking otomatis diperbarui.", "ok")
            return redirect(url_for("penilaian"))
    return render_template("penilaian.html", alt=alt, krit=krit, isian=isian)


# ---------------------------------------------------------------- hasil
@app.route("/perhitungan")
@wajib_login
def perhitungan():
    alt, krit, nilai, hasil, galat = jalankan_saw()
    return render_template("perhitungan.html", alt=alt, krit=krit, nilai=nilai,
                           hasil=hasil, galat=galat)


def buat_penjelasan(krit, hasil):
    """Penjelasan otomatis berbasis aturan, hanya membaca hasil SAW."""
    juara = hasil["ranking"][0]
    kontribusi = sorted(
        ((hasil["terbobot"][(juara["id"], k["id"])], k) for k in krit),
        key=lambda t: -t[0])
    return {
        "juara": juara,
        "semua_juara": [h for h in hasil["ranking"] if h["rank"] == 1],
        "kontribusi": kontribusi,
        "unggul": [k for k in krit
                   if abs(hasil["normal"][(juara["id"], k["id"])] - 1) < 1e-10],
        "lemah": min(krit, key=lambda k: hasil["normal"][(juara["id"], k["id"])]),
        "selisih": juara["v"] - hasil["ranking"][1]["v"],
    }


@app.route("/hasil")
@wajib_login
def hasil_ranking():
    _alt, krit, _nilai, hasil, galat = jalankan_saw()
    info = buat_penjelasan(krit, hasil) if hasil else None
    return render_template("hasil.html", krit=krit, hasil=hasil, galat=galat, info=info)


@app.route("/hasil/unduh")
@wajib_login
def unduh_csv():
    _alt, _krit, _nilai, hasil, galat = jalankan_saw()
    if galat:
        flash(galat, "error")
        return redirect(url_for("hasil_ranking"))
    keluaran = io.StringIO()
    tulis = csv.writer(keluaran, delimiter=";")
    tulis.writerow(["Peringkat", "Kode", "Lokasi", "Nilai Preferensi"])
    for h in hasil["ranking"]:
        nama = h["nama"]
        if nama.startswith(("=", "+", "-", "@")):  # cegah formula injection di Excel
            nama = "'" + nama
        tulis.writerow([h["rank"], h["kode"], nama, f'{h["v"]:.4f}'.replace(".", ",")])
    return Response("﻿" + keluaran.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=ranking_saw.csv"})


if __name__ == "__main__":
    app.run(host="127.0.0.1", port=5000, debug=False)
