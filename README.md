# Indeks Wasbang & Kamtibmas Surabaya 2026

- `notebook/Indeks_Wasbang_2026.ipynb` – Colab notebook: cleaning, scoring, export `results.json` (aggregates only).
- `notebook/build_notebook.py` – regenerates the notebook.
- `dashboard/` – static site (Vercel). Data: `dashboard/data/results.json`.
- `data/` – raw export (gitignored, contains respondent-level rows; do not publish).

Deploy: `cd dashboard && vercel` (or import the folder from GitHub, root = `dashboard`).
Update: rerun the notebook in Colab, replace `dashboard/data/results.json`, redeploy.

## Peta
- `geo/source/*.geojson` – batas kecamatan/kelurahan (berkas 2025).
- `python geo/build_geo.py` – menyederhanakan + menyamakan nama dengan kuesioner -> `dashboard/data/{kecamatan,kelurahan,wilayah}.geojson`.
- Peta di `dashboard/index.html` (Leaflet) menggabungkan geometri dengan `results.json` lewat nama kecamatan/kelurahan.

## Publikasi (GitHub Pages)
Push ke `main` memicu `.github/workflows/pages.yml`, yang menerbitkan folder `dashboard/`.
Perbarui hasil: jalankan notebook di Colab -> ganti `dashboard/data/results.json` -> commit & push.
Situs: https://<username>.github.io/indeks-wasbang-surabaya-2026/
