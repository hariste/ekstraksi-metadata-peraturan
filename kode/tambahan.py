"""Analisis tambahan untuk naskah JITIKA. Data uji hanya dipakai untuk mengukur, bukan menyetel.

    python tambahan.py        # hasil di ../hasil/tambahan.json
Isi: (1) reproduksi angka utama, (2) urutan hybrid dibalik, (3) asal nilai pada hybrid, (4) selang kepercayaan per
atribut, (5) pengaruh jumlah data latih, (6) waktu latih dan waktu per dokumen.
"""
import json
import random
import tempfile
import time
from pathlib import Path

import metode
from data import ATRIBUT, DEV_DIR, TEST_DIR, muat, semua_id
from eksperimen import hitung, prediksi, rangkum, selang_bootstrap

KELUAR = Path(__file__).resolve().parents[1] / "hasil"


def hybrid_balik(doc, tagger):
    """Pembanding: CRF ternormalisasi lebih dulu, aturan ternormalisasi sebagai cadangan."""
    r, n = metode.aturan(doc, True), metode.ner(doc, tagger, True)
    h = {k: n[k] if metode.valid(k, n[k]) else (r[k] if metode.valid(k, r[k]) else None) for k in ATRIBUT}
    if h["tahun"] is None and h["tgl_penetapan"]:
        h["tahun"] = h["tgl_penetapan"][:4]
    return h


def asal_hybrid(doc, tagger):
    """Dari mana setiap nilai hybrid berasal: aturan, CRF, tahun dari tanggal, atau kosong."""
    r, n = metode.aturan(doc, True), metode.ner(doc, tagger, True)
    asal = {}
    tgl_ada = metode.valid("tgl_penetapan", r["tgl_penetapan"]) or metode.valid("tgl_penetapan", n["tgl_penetapan"])
    for k in ATRIBUT:
        if metode.valid(k, r[k]):
            asal[k] = "aturan"
        elif metode.valid(k, n[k]):
            asal[k] = "crf"
        elif k == "tahun" and tgl_ada:
            asal[k] = "turunan"      # tanggal penetapan akhir hybrid (aturan atau CRF) dipakai, sama dengan metode.hybrid
        else:
            asal[k] = "kosong"
    return asal


def ci_atribut(dok, pred, ulang=2000, benih=2026):
    acak = random.Random(benih)
    n = len(dok)
    cuplik = {a: [(int(bool(d["emas"][a]) and p[a] == d["emas"][a]), int(bool(d["emas"][a]) and p[a] is not None),
                   int(bool(d["emas"][a]))) for d, p in zip(dok, pred)] for a in ATRIBUT}
    hasil = {}
    for a in ATRIBUT:
        nilai = []
        for _ in range(ulang):
            tp = pr = em = 0
            for i in (acak.randrange(n) for _ in range(n)):
                x = cuplik[a][i]
                tp, pr, em = tp + x[0], pr + x[1], em + x[2]
            nilai.append(2 * tp / (pr + em) if pr + em else 0.0)
        nilai.sort()
        hasil[a] = [nilai[int(.025 * ulang)], nilai[int(.975 * ulang) - 1]]
    return hasil


def main():
    dev, _ = muat(DEV_DIR)
    uji, _ = muat(TEST_DIR, kecuali=semua_id(DEV_DIR))
    lama = json.loads((KELUAR / "metrik.json").read_text(encoding="utf-8"))
    assert len(dev) == lama["n_dev"] and len(uji) == lama["n_uji"], (len(dev), len(uji))
    out = {"n_dev": len(dev), "n_uji": len(uji)}
    tmp = Path(tempfile.mkdtemp())

    # (6) waktu latih, sekaligus model untuk semua analisis
    model = tmp / "m.crfsuite"
    t = time.perf_counter()
    metode.latih(dev, model)
    out["waktu_latih_detik"] = time.perf_counter() - t
    tg = metode.muat_model(model)

    # (1) reproduksi
    pred = prediksi(uji, tg)
    ulang = {k: rangkum(uji, pred[k])["makro_F1"] for k in pred}
    for k, v in ulang.items():
        assert abs(v - lama["metode"][k]["makro_F1"]) < 1e-9, (k, v, lama["metode"][k]["makro_F1"])
    out["reproduksi_cocok"] = True

    # (6) waktu per dokumen, tanpa pembacaan PDF (teks sudah dimuat)
    waktu = {}
    for nama, f in (("aturan", lambda d: metode.aturan(d, True)), ("crf", lambda d: metode.ner(d, tg, True)),
                    ("hybrid", lambda d: metode.hybrid(d, tg))):
        t = time.perf_counter()
        for d in uji:
            f(d)
        waktu[nama] = (time.perf_counter() - t) / len(uji) * 1000
    out["ms_per_dokumen"] = waktu

    # (2) urutan dibalik
    balik = [hybrid_balik(d, tg) for d in uji]
    rb = rangkum(uji, balik)
    out["hybrid_balik"] = {"makro_F1": rb["makro_F1"], "mikro": rb["mikro"], "semua_benar": rb["dokumen_benar_semua"],
                           "per_atribut": {a: rb["atribut"][a]["F1"] for a in ATRIBUT},
                           "selisih_ci": selang_bootstrap(uji, pred["H"], balik)}

    # (3) asal nilai
    cacah = {a: {"aturan": 0, "crf": 0, "turunan": 0, "kosong": 0} for a in ATRIBUT}
    benar = {a: {"aturan": 0, "crf": 0, "turunan": 0} for a in ATRIBUT}
    for d, p in zip(uji, pred["H"]):
        for a, s in asal_hybrid(d, tg).items():
            cacah[a][s] += 1
            if s != "kosong" and d["emas"][a] and p[a] == d["emas"][a]:
                benar[a][s] += 1
    out["asal_nilai"] = {"jumlah": cacah, "benar": benar}

    # (4) selang per atribut (hybrid dan aturan ternormalisasi)
    out["ci_atribut_hybrid"] = ci_atribut(uji, pred["H"])
    out["ci_atribut_aturan_norm"] = ci_atribut(uji, pred["RN"])

    # (5) jumlah data latih (diambil acak, tiga ulangan; hanya CRF dan hybrid berubah)
    kurva = {}
    for persen in (10, 25, 50, 75, 100):
        n = max(1, round(len(dev) * persen / 100))
        nilai = {"CN": [], "H": []}
        for ulangan in range(1 if persen == 100 else 3):
            sampel = random.Random(100 + ulangan).sample(dev, n)
            m = tmp / f"k{persen}_{ulangan}.crfsuite"
            metode.latih(sampel, m)
            t2 = metode.muat_model(m)
            nilai["CN"].append(rangkum(uji, [metode.ner(d, t2, True) for d in uji])["makro_F1"])
            nilai["H"].append(rangkum(uji, [metode.hybrid(d, t2) for d in uji])["makro_F1"])
        kurva[persen] = {"n_dokumen": n, **{k: {"rerata": sum(v) / len(v), "min": min(v), "maks": max(v)}
                                            for k, v in nilai.items()}}
    out["kurva_data_latih"] = kurva

    (KELUAR / "tambahan.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(out, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
