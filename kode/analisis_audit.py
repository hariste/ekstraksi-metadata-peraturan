"""Hasil pemeriksaan awal citra halaman atas semua galat berisi pada atribut selain judul (30 November 2026).

Dipakai oleh analisis.py dan lembar_verifikasi.py. Ubah di sini bila hasil verifikasi penulis berbeda.
"""
AUDIT = {("37575", "nomor"): "ekstraksi", ("72791", "nomor"): "ekstraksi", ("72791", "tahun"): "ekstraksi",
         ("82689", "nomor"): "ekstraksi", ("82689", "tahun"): "ekstraksi", ("121709", "nomor"): "ekstraksi",
         ("121709", "tahun"): "ekstraksi", ("196146", "nomor"): "ekstraksi", ("51959", "tgl_pengundangan"): "ekstraksi",
         ("37580", "tgl_penetapan"): "salah ketik dokumen",
         **{(i, "tempat"): "portal" for i in ("38118", "38121")},
         **{(i, a): "portal" for i in ("37599", "38589", "38846", "184578") for a in ("tgl_penetapan", "tgl_pengundangan")},
         ("43015", "tgl_penetapan"): "portal", ("232726", "tgl_pengundangan"): "portal"}
