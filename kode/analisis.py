"""Analisis tambahan: derau OCR, kesalahan judul, dan audit galat. Menulis hasil/analisis.json."""
import csv
from pathlib import Path
import json
import re
from collections import Counter
from difflib import SequenceMatcher

import data
from data import DEV_DIR, TEST_DIR, muat, semua_id, ke_angka, kanonik

HASIL = Path(__file__).resolve().parents[1] / "hasil"
uji, cat = muat(TEST_DIR, kecuali=semua_id(DEV_DIR))
dev, _ = muat(DEV_DIR)


def berderau(doc):
    """Ada token berbentuk angka yang memuat huruf mirip angka, misalnya '2O2O' atau 'l7'."""
    for w in re.findall(r"[A-Za-z0-9|]+", " ".join(doc["awal"] + doc["ttd"])):
        if any(c.isdigit() for c in w) and re.search(r"[OolIiZzSsB|]", w) and ke_angka(w):
            return True
    return False


def periode(t):
    t = int(t)
    return "sebelum 2000" if t < 2000 else ("2000-2014" if t <= 2014 else "2015 ke atas")


out = {"derau": {"uji": sum(map(berderau, uji)), "n_uji": len(uji)}, "derau_periode": {}}
for p in ("sebelum 2000", "2000-2014", "2015 ke atas"):
    s = [d for d in uji if periode(d["tahun_dok"]) == p]
    out["derau_periode"][p] = {"n": len(s), "berderau": sum(map(berderau, s))}
out["dev_periode"] = dict(Counter(periode(d["tahun_dok"]) for d in dev))
out["dev_bentuk"] = dict(Counter(d["bentuk"] for d in dev))
emas = {d["id"]: d["emas"] for d in uji}
galat = list(csv.DictReader(open(HASIL / "galat_hybrid.csv", encoding="utf-8-sig")))
judul = [g for g in galat if g["atribut"] == "tentang"]
rasio = [SequenceMatcher(None, g["hasil_hybrid"], emas[g["id"]]["tentang"], autojunk=False).ratio()
         for g in judul if g["hasil_hybrid"]]
out["judul"] = {"galat": len(judul), "kosong": sum(1 for g in judul if not g["hasil_hybrid"]),
                "mirip_ge95": sum(r >= .95 for r in rasio), "mirip_80_95": sum(.8 <= r < .95 for r in rasio),
                "di_bawah_80": sum(r < .8 for r in rasio)}
out["galat_total"] = len(galat)
out["galat_kosong"] = sum(1 for g in galat if not g["hasil_hybrid"])

# Hasil pemeriksaan citra halaman atas SEMUA galat berisi pada atribut selain judul
from analisis_audit import AUDIT

berisi = {(g["id"], g["atribut"]) for g in galat if g["hasil_hybrid"] and g["atribut"] != "tentang"}
assert berisi == set(AUDIT), (berisi - set(AUDIT), set(AUDIT) - berisi)
out["audit"] = dict(Counter(AUDIT.values()))
m = json.loads((HASIL / "metrik.json").read_text(encoding="utf-8"))["metode"]["H"]["atribut"]
tp = sum(v["tp"] for a, v in m.items() if a != "tentang")
pr = sum(v["prediksi"] for a, v in m.items() if a != "tentang")
sesuai_teks = out["audit"]["portal"] + out["audit"]["salah ketik dokumen"]
out["presisi_non_judul"] = {"terhadap_portal": tp / pr, "setelah_audit": (tp + sesuai_teks) / pr, "tp": tp, "prediksi": pr}
(HASIL / "analisis.json").write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
print(json.dumps(out, indent=1, ensure_ascii=False))
