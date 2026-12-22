"""Statistik deskriptif data untuk naskah: derau pada data pengembangan, halaman, token latih. Menulis ../hasil/statistik.json."""
import json, re
from pathlib import Path
import data, metode
from data import DEV_DIR, TEST_DIR, muat, semua_id, ke_angka
import analisis_audit  # noqa: F401

def berderau(doc):
    for w in re.findall(r"[A-Za-z0-9|]+", " ".join(doc["awal"] + doc["ttd"])):
        if any(c.isdigit() for c in w) and re.search(r"[OolIiZzSsB|]", w) and ke_angka(w):
            return True
    return False

dev, _ = muat(DEV_DIR)
uji, _ = muat(TEST_DIR, kecuali=semua_id(DEV_DIR))
tok = sum(len(t) for d in dev for t, _, _ in metode.label_jauh(d))
lab = sum(1 for d in dev for t, _, l in metode.label_jauh(d) for x in l if x != "O")
out = {"dev_derau": sum(map(berderau, dev)), "n_dev": len(dev), "dev_halaman": sum(d["halaman"] for d in dev),
       "uji_halaman": sum(d["halaman"] for d in uji), "token_latih": tok, "token_berlabel": lab,
       "uji_derau": sum(map(berderau, uji)),
       "uji_derau_tipe": {b: sum(berderau(d) for d in uji if d["bentuk"] == b) for b in {d["bentuk"] for d in uji}},
       "uji_rentang_tahun": [min(int(d["tahun_dok"]) for d in uji), max(int(d["tahun_dok"]) for d in uji)],
       "dev_rentang_tahun": [min(int(d["tahun_dok"]) for d in dev), max(int(d["tahun_dok"]) for d in dev)],
       "uji_hal_median": sorted(d["halaman"] for d in uji)[len(uji) // 2], "dev_hal_median": sorted(d["halaman"] for d in dev)[len(dev) // 2]}
Path("../hasil/statistik.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
print(out)
