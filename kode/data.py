"""Pemuatan dokumen, pemilihan wilayah teks, data acuan dari portal, dan normalisasi."""
import re
import sqlite3
from difflib import SequenceMatcher
from pathlib import Path

import pymupdf

pymupdf.TOOLS.mupdf_display_errors(False)

import os
# Folder hasil pengambilan data (berisi result.db dan files/main/<id>_0.pdf). Atur lewat variabel lingkungan.
DEV_DIR = Path(os.environ.get("DEV_DIR", "data/dev")).resolve()      # penyusunan aturan dan pelatihan
TEST_DIR = Path(os.environ.get("TEST_DIR", "data/test")).resolve()   # hanya untuk pengujian

ATRIBUT = ["nomor", "tahun", "tentang", "tempat", "tgl_penetapan", "tgl_pengundangan"]
BULAN = ["januari", "februari", "maret", "april", "mei", "juni", "juli", "agustus",
         "september", "oktober", "november", "desember"]

# ---------------- normalisasi ----------------
MIRIP_ANGKA = str.maketrans({"O": "0", "o": "0", "Q": "0", "D": "0", "I": "1", "l": "1", "|": "1", "i": "1",
                             "Z": "2", "z": "2", "S": "5", "s": "5", "B": "8"})


def ke_angka(s):
    """Perbaiki huruf yang tertukar dengan angka, hanya pada token yang tampak numerik."""
    s = s.strip(" .,:;-'\"")
    if not s or not any(c.isdigit() for c in s) and not re.fullmatch(r"[Il|]{1,2}", s):
        return None
    t = s.translate(MIRIP_ANGKA)
    return t if t.isdigit() else None


def bulan_ke(s):
    s = re.sub(r"[^a-z]", "", s.lower())
    if not s:
        return None
    skor, idx = max((SequenceMatcher(None, s, b).ratio(), i) for i, b in enumerate(BULAN))
    return idx + 1 if skor >= 0.75 else None


def tanggal_iso(teks):
    """'2 November 2O2O' -> '2020-11-02'; None bila tidak bisa dibaca."""
    tok = re.findall(r"\S+", teks or "")
    for i in range(len(tok) - 2):
        h, b, t = ke_angka(tok[i]), bulan_ke(tok[i + 1]), ke_angka(tok[i + 2])
        if h and b and t and 1 <= int(h) <= 31 and len(t) == 4:
            return f"{t}-{b:02d}-{int(h):02d}"
    return None


def teks_baku(s):
    return re.sub(r"[^A-Z0-9]", "", (s or "").upper())


def kanonik(atribut, nilai):
    """Bentuk pembanding untuk nilai hasil ekstraksi maupun data acuan."""
    if not nilai:
        return None
    if atribut.startswith("tgl_"):
        return tanggal_iso(nilai)
    if atribut in ("nomor", "tahun"):
        s = nilai.strip(" .,:;")
        return (s.lstrip("0") or "0") if s.isdigit() else (teks_baku(s) or None)
    return teks_baku(nilai) or None


# ---------------- wilayah teks ----------------
# "Disahkan di Jakarta", bukan "ditetapkan dengan ..." pada batang tubuh
POLA_TTD = re.compile(r"(?i:\b(?:d[il1]sahkan|d[il1]tetapkan|d[il1]undangkan)\s+d[il1])\s+[A-Z]")


def baris_halaman(hal):
    return [re.sub(r"\s+", " ", l).strip() for l in hal.get_text().splitlines() if l.strip()]


def wilayah(pdf):
    """Dua wilayah yang sama untuk semua metode: kepala dokumen dan blok penetapan/pengundangan."""
    with pymupdf.open(pdf) as d:
        awal = [l for i in range(min(2, len(d))) for l in baris_halaman(d[i])][:60]
        ttd = []
        for i in range(len(d)):
            baris = baris_halaman(d[i])
            if i + 1 < len(d):
                lanjut = baris_halaman(d[i + 1])[:15]
            else:
                lanjut = []
            kena = [k for k, l in enumerate(baris) if POLA_TTD.search(l)]
            if kena:
                ttd = (baris + lanjut)[max(kena[0] - 3, 0):kena[0] + 30]
                break
        if not ttd:
            ttd = [l for i in range(max(len(d) - 3, 0), len(d)) for l in baris_halaman(d[i])][-40:]
        berteks = sum(1 for i in range(min(5, len(d))) if len(d[i].get_text().strip()) >= 100)
        return awal, ttd, berteks > 0, len(d)


def acuan(meta, about):
    judul = ""
    if about and "\n" in about:
        judul = " ".join(about.split("\n")[1:]).strip().rstrip(";").strip()
    return {"nomor": meta["nomor"], "tahun": meta["tahun"], "tentang": judul, "tempat": meta["tempat_penetapan"],
            "tgl_penetapan": meta["tanggal_penetapan"], "tgl_pengundangan": meta["tanggal_pengundangan"]}


def muat(folder, kecuali=()):
    db = sqlite3.connect((folder / "result.db").resolve().as_uri() + "?mode=ro", uri=True)
    db.row_factory = sqlite3.Row
    hasil, catatan = [], {"total": 0, "tanpa_berkas": 0, "tanpa_teks": 0, "dikecualikan": 0}
    for r in db.execute("SELECT d.id, d.about, m.* , d.id AS doc FROM documents d "
                        "JOIN metadata_table m ON m.document_id = d.id ORDER BY d.id"):
        catatan["total"] += 1
        i = r["doc"]
        if str(i) in kecuali:
            catatan["dikecualikan"] += 1
            continue
        pdf = folder / "files" / "main" / f"{i}_0.pdf"
        if not pdf.is_file():
            catatan["tanpa_berkas"] += 1
            continue
        try:
            awal, ttd, berteks, n = wilayah(pdf)
        except Exception:
            catatan["tanpa_berkas"] += 1
            continue
        if not berteks:
            catatan["tanpa_teks"] += 1
            continue
        emas = {k: kanonik(k, v) for k, v in acuan(r, r["about"]).items()}
        hasil.append({"id": str(i), "bentuk": r["bentuk_singkat"], "tahun_dok": r["tahun"], "halaman": n,
                      "awal": awal, "ttd": ttd, "emas": emas, "mentah": acuan(r, r["about"])})
    return hasil, catatan


def semua_id(folder):
    db = sqlite3.connect((folder / "result.db").resolve().as_uri() + "?mode=ro", uri=True)
    return {str(r[0]) for r in db.execute("SELECT id FROM documents")}
