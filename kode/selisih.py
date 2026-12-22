"""Selisih berpasangan (bootstrap per dokumen) untuk pengaruh normalisasi dan hybrid. Memakai model_ner.crfsuite yang sudah ada."""
import json
from pathlib import Path
import metode
from data import DEV_DIR, TEST_DIR, muat, semua_id
from eksperimen import prediksi, rangkum, selang_bootstrap
H = Path("../hasil")
uji, _ = muat(TEST_DIR, kecuali=semua_id(DEV_DIR))
lama = json.loads((H / "metrik.json").read_text(encoding="utf-8"))
tg = metode.muat_model(H / "model_ner.crfsuite")
p = prediksi(uji, tg)
for k in p:
    assert abs(rangkum(uji, p[k])["makro_F1"] - lama["metode"][k]["makro_F1"]) < 1e-9, k
out = {"RN-R": selang_bootstrap(uji, p["RN"], p["R"]), "CN-C": selang_bootstrap(uji, p["CN"], p["C"]),
       "RN-CN": selang_bootstrap(uji, p["RN"], p["CN"]),
       "titik": {"RN-R": rangkum(uji, p["RN"])["makro_F1"] - rangkum(uji, p["R"])["makro_F1"],
                 "CN-C": rangkum(uji, p["CN"])["makro_F1"] - rangkum(uji, p["C"])["makro_F1"],
                 "H-RN": rangkum(uji, p["H"])["makro_F1"] - rangkum(uji, p["RN"])["makro_F1"],
                 "H-CN": rangkum(uji, p["H"])["makro_F1"] - rangkum(uji, p["CN"])["makro_F1"]}}
(H / "selisih.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
print(json.dumps(out, indent=1))
