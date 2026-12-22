"""Latih pada data pengembangan, uji pada data baru, simpan metrik dan daftar galat.

    python eksperimen.py            # pengujian pada data baru (data/result)
    python eksperimen.py --dev      # hanya memeriksa alur pada data pengembangan (validasi silang)
"""
import argparse
import csv
import json
import random
from difflib import SequenceMatcher
from pathlib import Path

import metode
from data import ATRIBUT, DEV_DIR, TEST_DIR, muat, semua_id

KELUAR = Path(__file__).resolve().parents[1] / "hasil"
NAMA = {"R": "Aturan", "RN": "Aturan + normalisasi", "C": "NER (CRF)", "CN": "NER (CRF) + normalisasi", "H": "Hybrid"}


def hitung(dok, pred, atribut):
    tp = sum(1 for d, p in zip(dok, pred) if d["emas"][atribut] and p[atribut] == d["emas"][atribut])
    n_pred = sum(1 for d, p in zip(dok, pred) if d["emas"][atribut] and p[atribut] is not None)
    n_emas = sum(1 for d in dok if d["emas"][atribut])
    P = tp / n_pred if n_pred else 0.0
    R = tp / n_emas if n_emas else 0.0
    return {"tp": tp, "prediksi": n_pred, "acuan": n_emas, "P": P, "R": R, "F1": 2 * P * R / (P + R) if P + R else 0.0}


def rangkum(dok, pred):
    m = {a: hitung(dok, pred, a) for a in ATRIBUT}
    tp, np_, ne = (sum(m[a][k] for a in ATRIBUT) for k in ("tp", "prediksi", "acuan"))
    P, R = tp / np_ if np_ else 0, tp / ne if ne else 0
    lengkap = sum(1 for d, p in zip(dok, pred)
                  if all(p[a] == d["emas"][a] for a in ATRIBUT if d["emas"][a])) / len(dok)
    # ukuran tambahan untuk judul: kemiripan karakter minimal 0,95 terhadap acuan
    punya = [(d, p) for d, p in zip(dok, pred) if d["emas"]["tentang"]]
    mirip = sum(1 for d, p in punya if p["tentang"] and SequenceMatcher(
        None, p["tentang"], d["emas"]["tentang"], autojunk=False).ratio() >= 0.95)
    return {"atribut": m, "mikro": {"P": P, "R": R, "F1": 2 * P * R / (P + R) if P + R else 0},
            "judul_mirip95": mirip / len(punya) if punya else 0,
            "makro_F1": sum(m[a]["F1"] for a in ATRIBUT) / len(ATRIBUT), "dokumen_benar_semua": lengkap}


def selang_bootstrap(dok, pred_a, pred_b=None, ulang=2000, benih=2026):
    """Selang kepercayaan 95% untuk makro-F1 (atau selisih A - B), diambil ulang per dokumen."""
    acak = random.Random(benih)
    n = len(dok)

    # hitungan per dokumen disiapkan sekali agar pengambilan ulang cepat
    def hitungan(pred):
        return [[(int(bool(d["emas"][a]) and p[a] == d["emas"][a]), int(bool(d["emas"][a]) and p[a] is not None),
                  int(bool(d["emas"][a]))) for a in ATRIBUT] for d, p in zip(dok, pred)]

    def makro(baris, idx):
        total = 0.0
        for k in range(len(ATRIBUT)):
            tp = pr = em = 0
            for i in idx:
                x = baris[i][k]
                tp += x[0]
                pr += x[1]
                em += x[2]
            total += 2 * tp / (pr + em) if pr + em else 0.0   # F1 = 2TP / (prediksi + acuan)
        return total / len(ATRIBUT)

    a = hitungan(pred_a)
    b = hitungan(pred_b) if pred_b is not None else None
    assert abs(makro(a, range(n)) - rangkum(dok, pred_a)["makro_F1"]) < 1e-9
    nilai = []
    for _ in range(ulang):
        idx = [acak.randrange(n) for _ in range(n)]
        nilai.append(makro(a, idx) - (makro(b, idx) if b is not None else 0.0))
    nilai.sort()
    return [nilai[int(.025 * ulang)], nilai[int(.975 * ulang) - 1]]


def prediksi(dok, tagger):
    return {"R": [metode.aturan(d) for d in dok], "RN": [metode.aturan(d, True) for d in dok],
            "C": [metode.ner(d, tagger) for d in dok], "CN": [metode.ner(d, tagger, True) for d in dok],
            "H": [metode.hybrid(d, tagger) for d in dok]}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dev", action="store_true")
    ap.add_argument("--ulang", type=int, default=2000)
    arg = ap.parse_args()
    KELUAR.mkdir(exist_ok=True)
    dev, cat_dev = muat(DEV_DIR)
    print("pengembangan:", len(dev), cat_dev)
    label = {a: sum(1 for d in dev if any(f"B-{a}" in l for _, _, l in metode.label_jauh(d))) for a in ATRIBUT}
    print("cakupan label otomatis:", label)

    if arg.dev:
        acak = random.Random(1)
        urut = dev[:]
        acak.shuffle(urut)
        uji, pred = [], {k: [] for k in NAMA}
        for f in range(5):
            ts = urut[f::5]
            tr = [d for d in urut if d not in ts]
            model = KELUAR / "model_dev.crfsuite"
            metode.latih(tr, model)
            p = prediksi(ts, metode.muat_model(model))
            uji += ts
            for k in NAMA:
                pred[k] += p[k]
        for k in NAMA:
            r = rangkum(uji, pred[k])
            print(f"{NAMA[k]:26} mikro-F1 {r['mikro']['F1']:.3f} makro-F1 {r['makro_F1']:.3f} judul~ {r['judul_mirip95']:.2f} | "
                  + " ".join(f"{a}:{r['atribut'][a]['F1']:.2f}" for a in ATRIBUT))
        return

    uji, cat_uji = muat(TEST_DIR, kecuali=semua_id(DEV_DIR))
    print("pengujian:", len(uji), cat_uji)
    model = KELUAR / "model_ner.crfsuite"
    metode.latih(dev, model)
    pred = prediksi(uji, metode.muat_model(model))
    hasil = {"n_dev": len(dev), "n_uji": len(uji), "catatan_dev": cat_dev, "catatan_uji": cat_uji,
             "cakupan_label": label, "metode": {k: rangkum(uji, pred[k]) for k in NAMA},
             "ci_makro": {k: selang_bootstrap(uji, pred[k], ulang=arg.ulang) for k in NAMA},
             "ci_selisih": {f"H-{k}": selang_bootstrap(uji, pred["H"], pred[k], ulang=arg.ulang)
                            for k in ("R", "RN", "C", "CN")}}
    bentuk, tahun = {}, {}
    for d in uji:
        bentuk[d["bentuk"]] = bentuk.get(d["bentuk"], 0) + 1
        tahun[d["tahun_dok"]] = tahun.get(d["tahun_dok"], 0) + 1
    hasil["bentuk"] = dict(sorted(bentuk.items(), key=lambda x: -x[1]))
    hasil["tahun"] = dict(sorted(tahun.items()))
    hasil["halaman_total"] = sum(d["halaman"] for d in uji)
    # menurut periode tahun peraturan
    hasil["periode"] = {}
    for nama, syarat in (("sebelum 2000", lambda t: t < 2000), ("2000-2014", lambda t: 2000 <= t <= 2014),
                         ("2015 ke atas", lambda t: t >= 2015)):
        idx = [i for i, d in enumerate(uji) if str(d["tahun_dok"]).isdigit() and syarat(int(d["tahun_dok"]))]
        if idx:
            sub = [uji[i] for i in idx]
            hasil["periode"][nama] = {"n": len(idx), **{k: rangkum(sub, [pred[k][i] for i in idx])["makro_F1"] for k in NAMA}}
    (KELUAR / "metrik.json").write_text(json.dumps(hasil, indent=1, ensure_ascii=False), encoding="utf-8")

    with open(KELUAR / "galat_hybrid.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["id", "link", "atribut", "acuan_portal", "hasil_hybrid", "penyebab (diisi manual)"])
        for d, p in zip(uji, pred["H"]):
            for a in ATRIBUT:
                if d["emas"][a] and p[a] != d["emas"][a]:
                    w.writerow([d["id"], f"https://peraturan.bpk.go.id/Details/{d['id']}", a,
                                d["mentah"][a], p[a] or "", ""])
    contoh = random.Random(7).sample(uji, min(30, len(uji)))
    with open(KELUAR / "verifikasi_acuan.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(["id", "link", *ATRIBUT, "acuan sesuai PDF? (Y/T)", "catatan"])
        for d in contoh:
            w.writerow([d["id"], f"https://peraturan.bpk.go.id/Details/{d['id']}",
                        *[d["mentah"][a] for a in ATRIBUT], "", ""])
    for k in NAMA:
        r = hasil["metode"][k]
        print(f"{NAMA[k]:26} P {r['mikro']['P']:.3f} R {r['mikro']['R']:.3f} mikro-F1 {r['mikro']['F1']:.3f} "
              f"makro-F1 {r['makro_F1']:.3f} {hasil['ci_makro'][k]} semua-benar {r['dokumen_benar_semua']:.3f}")
        print("   " + " ".join(f"{a}:{r['atribut'][a]['F1']:.3f}" for a in ATRIBUT))
    print("selisih:", hasil["ci_selisih"])


if __name__ == "__main__":
    main()
