# Metadata extraction from noisy Indonesian regulation PDFs

Code, result files and document lists for the article *Hybrid rule-based and CRF extraction of metadata from noisy
Indonesian regulation PDFs: the effect of character normalization* (submitted to Jurnal Ilmiah Teknologi Informasi Asia).

## Contents

| Path | Purpose |
|---|---|
| `kode/data.py` | Loading documents, text regions, reference values, character normalization |
| `kode/metode.py` | Rule extractor, CRF tagger (distant supervision, features) and hybrid |
| `kode/eksperimen.py` | Train on the development set, score on the test set, bootstrap intervals (`hasil/metrik.json`) |
| `kode/analisis.py`, `kode/analisis_audit.py` | Noise, title errors and error audit (`hasil/analisis.json`) |
| `kode/tambahan.py` | Hybrid-order ablation, value sources, runtime, training-size curve (`hasil/tambahan.json`) |
| `kode/selisih.py` | Paired bootstrap differences (`hasil/selisih.json`) |
| `kode/statistik_data.py`, `kode/gambar.py` | Dataset statistics and figures |
| `daftar_dokumen.csv` | Portal identifiers, type, pages and reference values of every development and test document |
| `hasil/` | Result files, the trained CRF model and the list of hybrid mismatches |

## Running

The regulation PDFs are public documents of peraturan.bpk.go.id and are **not** included. Download the files listed in
`daftar_dokumen.csv` into two folders that each hold `result.db` (tables `documents` and `metadata_table`) and
`files/main/<id>_0.pdf`, then point the scripts at them:

```
set DEV_DIR=path\to\dev
set TEST_DIR=path\to\test
cd kode
python eksperimen.py        # main experiment
python analisis.py
python tambahan.py
python selisih.py
```

Documents of the test folder that are also in the development folder are excluded automatically. Python 3.14,
PyMuPDF 2.2, python-crfsuite 0.9.12, matplotlib 3.11 (see `requirements.txt`). The test set must not be used to tune rules or
hyperparameters.

Only the paths in `data.py` and `analisis.py` differ from the working copy used for the article.

## License

<!-- the authors choose a license before publication -->
