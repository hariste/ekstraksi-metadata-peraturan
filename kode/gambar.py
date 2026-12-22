"""Gambar untuk naskah JITIKA: alur (Gambar 1), F1 per atribut (Gambar 2), per periode dan kurva data latih (Gambar 3)."""
import json
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
import os
for f in ("PTF55F", "PTF56F", "PTF75F", "PTF76F"):      # PT Serif dari TeX Live bila ada; jika tidak, huruf bawaan dipakai
    p = f"D:/texlive/2026/texmf-dist/fonts/truetype/paratype/ptserif/{f}.ttf"
    if os.path.exists(p):
        font_manager.fontManager.addfont(p)
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch

H = Path(__file__).resolve().parents[1] / "hasil"
OUT = H / "gambar"
OUT.mkdir(exist_ok=True)
plt.rcParams.update({"font.family": "PT Serif", "font.size": 9, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.edgecolor": "#606060", "axes.linewidth": 0.7, "svg.fonttype": "none"})
WARNA = {"R": "#9aa5b1", "RN": "#3d6f9e", "C": "#d9b38c", "CN": "#c4752f", "H": "#1f4e3d"}
NAMA = {"R": "Rules", "RN": "Rules + norm.", "C": "CRF", "CN": "CRF + norm.", "H": "Hybrid"}
ATR = [("nomor", "Number"), ("tahun", "Year"), ("tentang", "Title"), ("tempat", "Place"),
       ("tgl_penetapan", "Enactment\ndate"), ("tgl_pengundangan", "Promulgation\ndate")]
m = json.load(open(H / "metrik.json", encoding="utf-8"))


def kotak(ax, x, y, w, h, teks, fc="#eef2f6", ec="#606060", bold=False, fs=8.2):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.01,rounding_size=0.015", fc=fc, ec=ec, lw=0.8))
    ax.text(x + w / 2, y + h / 2, teks, ha="center", va="center", fontsize=fs, fontweight="bold" if bold else "normal",
            linespacing=1.25)


def panah(ax, x1, y1, x2, y2):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>", mutation_scale=9, lw=0.9, color="#404040"))


def alur():
    fig, ax = plt.subplots(figsize=(6.3, 3.1))
    ax.set_xlim(-0.01, 1.01); ax.set_ylim(0, 1); ax.axis("off")
    w, g = 0.165, 0.0425
    xs = [i * (w + g) for i in range(5)]
    kotak(ax, xs[0], 0.52, w, 0.30, "Regulation\nPDFs\n(OCR text\nlayer)", fc="#f4f5fa", fs=7.8)
    kotak(ax, xs[1], 0.52, w, 0.30, "Text regions:\nfirst two pages\n+ signature\nblock", fc="#f4f5fa", fs=7.8)
    kotak(ax, xs[2], 0.70, w, 0.22, "Regular-\nexpression\nrules", fs=7.8)
    kotak(ax, xs[2], 0.40, w, 0.22, "CRF tagger\n(BIO labels)", fs=7.8)
    kotak(ax, xs[3], 0.52, w, 0.30, "Character\nnormalization\n(context-\nrestricted)", fc="#fbeede", bold=True, fs=7.8)
    kotak(ax, xs[4], 0.52, w, 0.30, "Hybrid\nselection\n(Algorithm 2)", fc="#e3efe9", bold=True, fs=7.8)
    kotak(ax, xs[4], 0.10, w, 0.22, "Six metadata\nattributes", fc="#f4f5fa", fs=7.8)
    kotak(ax, xs[1], 0.04, 0.33, 0.20, "Portal metadata of the development\nset gives distant labels (training\nonly); test values only for scoring", fc="#ffffff", ec="#9aa5b1", fs=7.0)
    panah(ax, xs[0] + w, 0.67, xs[1], 0.67)
    panah(ax, xs[1] + w, 0.72, xs[2], 0.81); panah(ax, xs[1] + w, 0.62, xs[2], 0.51)
    panah(ax, xs[2] + w, 0.81, xs[3], 0.72); panah(ax, xs[2] + w, 0.51, xs[3], 0.62)
    panah(ax, xs[3] + w, 0.67, xs[4], 0.67)
    panah(ax, xs[4] + w / 2, 0.52, xs[4] + w / 2, 0.32)
    ax.add_patch(FancyArrowPatch((xs[1] + 0.33 - 0.02, 0.18), (xs[2] + w / 2, 0.40), arrowstyle="-|>", mutation_scale=9,
                                 lw=0.9, color="#8a949f", ls="--", connectionstyle="arc3,rad=0"))
    ax.text(xs[2] + 0.002, 0.30, "train", fontsize=7, color="#404040", va="center")
    fig.savefig(OUT / "alur.png", dpi=300, bbox_inches="tight", pad_inches=0.03); plt.close(fig)


def per_atribut():
    fig, ax = plt.subplots(figsize=(6.3, 2.8))
    n = len(NAMA); lebar = 0.15
    for j, k in enumerate(NAMA):
        xs = [i + (j - (n - 1) / 2) * lebar for i in range(len(ATR))]
        ys = [m["metode"][k]["atribut"][a]["F1"] for a, _ in ATR]
        ax.bar(xs, ys, lebar * 0.92, color=WARNA[k], label=NAMA[k], lw=0)
    ax.set_xticks(range(len(ATR))); ax.set_xticklabels([t for _, t in ATR])
    ax.set_ylim(0.5, 1.0); ax.set_ylabel("F1 (test set, n = 190)"); ax.yaxis.grid(True, color="#e4e7eb", lw=0.6); ax.set_axisbelow(True)
    ax.legend(ncol=5, frameon=False, loc="upper center", bbox_to_anchor=(0.5, 1.16), fontsize=8, handlelength=1.1, columnspacing=1.1)
    fig.savefig(OUT / "per_atribut.png", dpi=300, bbox_inches="tight"); plt.close(fig)


def per_periode_dan_kurva():
    t = H / "tambahan.json"
    kurva = json.load(open(t, encoding="utf-8"))["kurva_data_latih"] if t.exists() else None
    fig, axs = plt.subplots(1, 2 if kurva else 1, figsize=(6.3, 2.7), gridspec_kw={"width_ratios": [1.25, 1]} if kurva else None)
    ax = axs[0] if kurva else axs
    pr = m["periode"]; nama = list(pr)
    lab = {"sebelum 2000": "Before 2000", "2000-2014": "2000–2014", "2015 ke atas": "2015 onward"}
    n = len(NAMA); lebar = 0.15
    for j, k in enumerate(NAMA):
        xs = [i + (j - (n - 1) / 2) * lebar for i in range(len(nama))]
        ax.bar(xs, [pr[p][k] for p in nama], lebar * 0.92, color=WARNA[k], label=NAMA[k], lw=0)
    ax.set_xticks(range(len(nama))); ax.set_xticklabels([f"{lab[p]}\n(n = {pr[p]['n']})" for p in nama])
    ax.set_ylim(0.6, 1.0); ax.set_ylabel("Macro-F1"); ax.yaxis.grid(True, color="#e4e7eb", lw=0.6); ax.set_axisbelow(True)
    ax.set_title("(a) By issue period", fontsize=9, loc="left")
    if kurva:
        a2 = axs[1]
        xs = [int(k) for k in kurva]
        for k, nm in (("CN", "CRF + norm."), ("H", "Hybrid")):
            r = [kurva[str(x)][k]["rerata"] for x in xs]
            lo = [kurva[str(x)][k]["min"] for x in xs]; hi = [kurva[str(x)][k]["maks"] for x in xs]
            a2.plot([kurva[str(x)]["n_dokumen"] for x in xs], r, "-o", color=WARNA[k], ms=3.5, lw=1.4, label=nm)
            a2.fill_between([kurva[str(x)]["n_dokumen"] for x in xs], lo, hi, color=WARNA[k], alpha=0.18, lw=0)
        a2.axhline(m["metode"]["RN"]["makro_F1"], color=WARNA["RN"], ls="--", lw=1, label="Rules + norm. (no training)")
        a2.set_xlabel("Training documents"); a2.set_ylabel("Macro-F1"); a2.yaxis.grid(True, color="#e4e7eb", lw=0.6)
        a2.set_ylim(0.80, 0.92); a2.set_title("(b) Training-set size", fontsize=9, loc="left"); a2.legend(frameon=False, fontsize=7.2, loc="lower right")
    h, l = ax.get_legend_handles_labels()
    fig.legend(h, l, ncol=5, frameon=False, loc="upper center", bbox_to_anchor=(0.5, 1.08), fontsize=8, handlelength=1.1, columnspacing=1.1)
    fig.tight_layout()
    fig.savefig(OUT / "periode_kurva.png", dpi=300, bbox_inches="tight"); plt.close(fig)


if __name__ == "__main__":
    alur(); per_atribut(); per_periode_dan_kurva()
    print("ok", sorted(p.name for p in OUT.iterdir()))
