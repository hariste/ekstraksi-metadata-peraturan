"""Tiga pendekatan: aturan (regex), NER berbasis CRF, dan hybrid."""
import re
from difflib import SequenceMatcher

import pycrfsuite

from data import ATRIBUT, BULAN, bulan_ke, kanonik, ke_angka, tanggal_iso, teks_baku

def angka_dalam_teks(s):
    """Perbaiki token judul yang mengandung angka, misalnya '2OO9' menjadi '2009'."""
    if not s:
        return s
    return " ".join(ke_angka(t) or t if any(c.isdigit() for c in t) else t for t in s.split())


# ======================= 1. Aturan =======================
# Jabatan penetap hanya dianggap batas judul bila berbentuk "BUPATI NAMA DAERAH,"
AKHIR_JUDUL = r"(?=\s(?:DENGAN RAHMAT|PRESIDEN REPUBLIK|MENTERI [A-Z ,]+REPUBLIK|(?:GUBERNUR|BUPATI|WALI ?KOTA) [A-Z ]+,))"
BLN = "|".join(b.capitalize() for b in BULAN)


def aturan(doc, normalisasi=False):
    """Regex untuk format baku. Dengan normalisasi=True, huruf mirip angka diperbaiki pada konteks numerik."""
    awal, ttd = " ".join(doc["awal"]), " ".join(doc["ttd"])
    angka = r"[0-9OoIl|]+" if normalisasi else r"\d+"
    thn = r"[0-9OoIl|ZSB]{4}" if normalisasi else r"\d{4}"
    baca = (lambda s: ke_angka(s) or s) if normalisasi else (lambda s: s)
    h = {}
    m = re.search(rf"\bNOMOR\s*:?\s*({angka})\s+TAHUN\s+({thn})\b", awal)
    if m:
        h["nomor"], h["tahun"] = baca(m[1]), baca(m[2])
    m = re.search(rf"\bTENTANG\s+(.+?){AKHIR_JUDUL}", awal)
    if m:
        h["tentang"] = m[1]
    tgl = rf"({angka})\s+({'[A-Za-z]{3,10}' if normalisasi else BLN})\s+({thn})"
    m = re.search(rf"(?:Disahkan|Ditetapkan)\s+di\s+([A-Z][A-Za-z]+)\s*,?\s+[Pp]ada\s+tanggal\s+{tgl}", ttd)
    if m:
        h["tempat"], h["tgl_penetapan"] = m[1], f"{m[2]} {m[3]} {m[4]}"
    m = re.search(rf"Diundangkan\s+di\s+[A-Z][A-Za-z]+\s*,?\s+[Pp]ada\s+tanggal\s+{tgl}", ttd)
    if m:
        h["tgl_pengundangan"] = f"{m[1]} {m[2]} {m[3]}"
    if normalisasi:
        h["tentang"] = angka_dalam_teks(h.get("tentang"))
    else:
        for k in ("tgl_penetapan", "tgl_pengundangan"):
            if k in h:
                a, b, c = h[k].split()
                h[k] = f"{a} {b} {c}" if b.lower() in BULAN else None
    return {k: kanonik(k, h.get(k)) for k in ATRIBUT}


# ======================= 2. NER (CRF) =======================
def token(baris):
    """Token beserta penanda awal baris."""
    t = []
    for l in baris:
        for j, w in enumerate(re.findall(r"[^\s,.:;()]+|[,.:;()]", l)):
            t.append((w, j == 0))
    return t


def bentuk(w):
    s = re.sub(r"[A-Z]", "A", re.sub(r"[a-z]", "a", re.sub(r"\d", "9", w)))
    return re.sub(r"(.)\1{2,}", r"\1\1", s)


def fitur(tok, wilayah):
    dasar = []
    for w, awal in tok:
        dasar.append({"w": w.lower(), "bentuk": bentuk(w), "p3": w[:3].lower(), "s3": w[-3:].lower(),
                      "angka": w.isdigit(), "mirip_angka": ke_angka(w) is not None,
                      "bulan": bulan_ke(w) is not None if len(w) > 2 else False,
                      "kapital": w.isupper(), "awal_baris": awal})
    hasil, terakhir = [], "-"
    for i, f in enumerate(dasar):
        w = f["w"]
        # kata kunci terdekat di kiri sebagai konteks jauh
        for kunci in ("nomor", "tahun", "tentang", "rahmat", "disahkan", "ditetapkan", "diundangkan", "tanggal", "presiden"):
            if SequenceMatcher(None, w, kunci).ratio() >= 0.8:
                terakhir = kunci
        x = [f"{k}={v}" for k, v in f.items()] + [f"wil={wilayah}", f"kunci={terakhir}", f"pos={min(i // 10, 12)}"]
        for geser in (-3, -2, -1, 1, 2, 3):
            j = i + geser
            if 0 <= j < len(dasar):
                x += [f"{geser}:w={dasar[j]['w']}", f"{geser}:bentuk={dasar[j]['bentuk']}"]
            else:
                x.append(f"{geser}:batas")
        hasil.append(x)
    return hasil


def tandai(label, mulai, panjang, nama):
    for k in range(mulai, mulai + panjang):
        label[k] = ("B-" if k == mulai else "I-") + nama


def label_jauh(doc):
    """Label otomatis (distant supervision): cari nilai data acuan pada token, toleran terhadap salah OCR."""
    emas = doc["emas"]
    ta, tt = token(doc["awal"]), token(doc["ttd"])
    la, lt = ["O"] * len(ta), ["O"] * len(tt)
    kata = [w for w, _ in ta]
    baku = [teks_baku(w) for w in kata]
    for i in range(len(kata) - 1):
        if SequenceMatcher(None, baku[i], "NOMOR").ratio() >= 0.8:
            for j in range(i + 1, min(i + 4, len(kata))):
                v = ke_angka(kata[j])
                if v and emas["nomor"] == (v.lstrip("0") or "0"):
                    la[j] = "B-nomor"
                    for k in range(j + 1, min(j + 5, len(kata))):
                        if ke_angka(kata[k]) == emas["tahun"]:
                            la[k] = "B-tahun"
                            break
                    break
            if "B-nomor" in la:
                break
    if emas["tentang"]:
        awal_j = next((i + 1 for i, b in enumerate(baku) if SequenceMatcher(None, b, "TENTANG").ratio() >= 0.8), None)
        if awal_j is not None:
            terbaik = (0, 0)
            gab = ""
            for j in range(awal_j, min(awal_j + 80, len(kata))):
                gab += baku[j]
                if not baku[j]:
                    continue
                r = SequenceMatcher(None, gab, emas["tentang"], autojunk=False).ratio()
                if r > terbaik[0]:
                    terbaik = (r, j)
            if terbaik[0] >= 0.85:
                tandai(la, awal_j, terbaik[1] - awal_j + 1, "tentang")
    kt = [w for w, _ in tt]
    fase = None
    for i, w in enumerate(kt):
        b = w.lower()
        if max(SequenceMatcher(None, b, k).ratio() for k in ("disahkan", "ditetapkan")) >= 0.8:
            fase = "tgl_penetapan"
        elif SequenceMatcher(None, b, "diundangkan").ratio() >= 0.8:
            fase = "tgl_pengundangan"
        if fase and i + 2 < len(kt) and tanggal_iso(" ".join(kt[i:i + 3])) == emas[fase] and emas[fase]:
            if f"B-{fase}" not in lt:
                tandai(lt, i, 3, fase)
        if fase == "tgl_penetapan" and "B-tempat" not in lt and emas["tempat"] and teks_baku(w) \
                and SequenceMatcher(None, teks_baku(w), emas["tempat"]).ratio() >= 0.8:
            lt[i] = "B-tempat"
    return [(ta, "awal", la), (tt, "ttd", lt)]


def latih(dokumen, model, c1=0.05, c2=0.01, iterasi=150):
    tr = pycrfsuite.Trainer(verbose=False)
    for d in dokumen:
        for tok, wil, lab in label_jauh(d):
            if tok:
                tr.append(fitur(tok, wil), lab)
    tr.set_params({"c1": c1, "c2": c2, "max_iterations": iterasi, "feature.possible_transitions": True})
    tr.train(str(model))


def muat_model(model):
    tg = pycrfsuite.Tagger()
    tg.open(str(model))
    return tg


def ner(doc, tagger, normalisasi=False):
    """Ambil rentang berprobabilitas tertinggi per atribut. Tanpa normalisasi, token dipakai apa adanya."""
    calon = {}
    for nama_wil in ("awal", "ttd"):
        tok = token(doc[nama_wil])
        if not tok:
            continue
        lab = tagger.tag(fitur(tok, nama_wil))
        i = 0
        while i < len(lab):
            if lab[i] == "O":
                i += 1
                continue
            nama = lab[i][2:]
            j = i + 1
            while j < len(lab) and lab[j] == "I-" + nama:
                j += 1
            p = min(tagger.marginal(lab[k], k) for k in range(i, j))
            if p > calon.get(nama, (0, ""))[0]:
                calon[nama] = (p, " ".join(w for w, _ in tok[i:j]))
            i = j
    h = {k: v for k, (_, v) in calon.items()}
    if normalisasi:
        for k in ("nomor", "tahun"):
            if k in h:
                h[k] = ke_angka(h[k]) or h[k]
        h["tentang"] = angka_dalam_teks(h.get("tentang"))
        return {k: kanonik(k, h.get(k)) for k in ATRIBUT}
    # tanpa normalisasi: angka dan nama bulan harus sudah benar pada teks
    for k in ("tgl_penetapan", "tgl_pengundangan"):
        if k in h:
            b = h[k].split()
            if len(b) != 3 or not (b[0].isdigit() and b[1].lower() in BULAN and b[2].isdigit()):
                h[k] = None
    return {k: kanonik(k, h.get(k)) for k in ATRIBUT}


# ======================= 3. Hybrid =======================
def valid(k, v):
    if v is None:
        return False
    if k == "tahun":
        return v.isdigit() and 1945 <= int(v) <= 2026
    if k == "nomor":
        return v.isdigit() and int(v) < 2000
    if k.startswith("tgl_"):
        return 1945 <= int(v[:4]) <= 2026
    if k == "tempat":
        return v.isalpha() and 3 <= len(v) <= 20
    return len(v) >= 5


def hybrid(doc, tagger):
    """Aturan ternormalisasi lebih dulu; NER ternormalisasi mengisi atribut yang kosong atau tidak valid."""
    r, n = aturan(doc, True), ner(doc, tagger, True)
    h = {k: r[k] if valid(k, r[k]) else (n[k] if valid(k, n[k]) else None) for k in ATRIBUT}
    # tahun penetapan membantu memeriksa tahun peraturan
    if h["tahun"] is None and h["tgl_penetapan"]:
        h["tahun"] = h["tgl_penetapan"][:4]
    return h
