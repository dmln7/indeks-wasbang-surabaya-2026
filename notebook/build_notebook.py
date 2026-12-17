"""Generate Indeks_Wasbang_2026.ipynb (run once; the .ipynb is the deliverable)."""
import nbformat as nbf

nb = nbf.v4.new_notebook()
md = lambda s: nbf.v4.new_markdown_cell(s.strip("\n"))
code = lambda s: nbf.v4.new_code_cell(s.strip("\n"))

cells = []

cells.append(md("""
# Indeks Wawasan Kebangsaan & Kamtibmas Kota Surabaya 2026

Notebook ini: (1) membaca ekspor respons Microsoft Forms (boleh beberapa berkas, mis. 1-5000, 5001-10000, ...), (2) membersihkan data (duplikasi, waktu pengisian terlalu singkat, jawaban seragam),
(3) memeriksa kelengkapan per RW, (4) menghitung skor 1-4 dan indeks 0-100 untuk enam dimensi, dan
(5) mengekspor **agregat saja** ke `results.json` untuk dashboard (tanpa data individu).

**Metode (mengikuti LAPORAN SURVEI 2025):** Sangat Tidak Setuju = 1 ... Sangat Setuju = 4; butir negatif dibalik;
skor dimensi per responden = rata-rata butir; indeks = (rata-rata skor - 1) / (4 - 1) x 100.

**Penyesuaian 2026:** (a) butir "pernah melaporkan atau membantu..." (Narkoba) dikeluarkan dari skor karena mengukur pengalaman
dengan skala frekuensi, tidak setara dengan butir 2025; (b) butir "tingginya angka kriminalitas membuat masyarakat tidak percaya
kepada hukum" dibalik seperti pada 2025. Tanpa kedua penyesuaian ini, indeks rata-rata adalah 3,364.
(c) responden yang menjawab sama persis pada semua 50 butir berskala setuju, termasuk butir negatif, dibuang (569 responden;
indeks 3,416 menjadi 3,422).

**Cara pakai di Colab:** jalankan sel pertama, lalu unggah **semua** berkas `.xlsx` ekspor Forms sekaligus saat diminta.
"""))

cells.append(code(r"""
import io, json, re, warnings
import numpy as np
import pandas as pd
warnings.filterwarnings("ignore")

# ---------------- PARAMETER (ubah di sini) ----------------
MIN_DURATION_RATIO = 0.40      # buang respons dengan durasi < 40% median
MIN_DURATION_FIXED = None      # atau isi detik tetap, mis. 218 (= 3 menit 38 detik); None = pakai rasio median
MIN_N_TOLERANSI = 30           # skor Toleransi kelurahan disembunyikan jika respondennya di bawah ini
TARGET_PER_RW = 20             # target responden per RW (LAPORAN SURVEI 2025)
# -----------------------------------------------------------

def load_parts(sources):
    # Gabungkan satu atau beberapa berkas ekspor Forms (mis. 1-5000, 5001-10000, ...)
    parts = []
    for name, src in sources:
        d = pd.read_excel(src).rename(columns={"ID": "Id"})
        d["_berkas"] = name
        parts.append(d)
        print(f"{name}: {len(d)} baris")
    base = list(parts[0].columns)
    assert all(list(p.columns) == base for p in parts), "Struktur kolom antar-berkas berbeda"
    return pd.concat(parts, ignore_index=True)

try:
    from google.colab import files        # Colab: unggah SEMUA berkas ekspor sekaligus
    up = files.upload()
    sources = [(n, io.BytesIO(b)) for n, b in sorted(up.items())]
except ImportError:                        # lokal
    import glob
    sources = [(f.split("/")[-1], f) for f in sorted(glob.glob("../data/parts/*.xlsx"),
               key=lambda f: int(re.search(r"\((\d+)-", f).group(1)))]

raw = load_parts(sources)
print("Baris mentah:", len(raw), "| Kolom:", raw.shape[1])
"""))

cells.append(code("""
# ---- Definisi butir: kolom Likert berada setelah 'Lama Tinggal di Domisili Saat ini' dan sebelum pernyataan deklarasi
cols = list(raw.columns)
first = cols.index("Lama Tinggal di Domisili Saat ini") + 1
last = next(i for i, c in enumerate(cols) if c.startswith("Dengan ini saya menyatakan"))   # kolom deklarasi
LIK = cols[first:last]
assert len(LIK) == 53, f"Jumlah butir {len(LIK)} != 53; periksa struktur kolom"

# Rentang butir per dimensi (urutan sama dengan kuesioner)
DIMS = {
    "Narkoba":          LIK[0:6],
    "Toleransi":        LIK[6:15],
    "Wawasan Kebangsaan": LIK[15:27],
    "HAM":              LIK[27:35],
    "Kriminalitas":     LIK[35:47],
    "Kelompok Rentan":  LIK[47:53],
}
# Butir negatif (skor dibalik). Frekuensi 'Pengalaman kejahatan' & 'pencurian' juga dibalik (makin sering = makin buruk).
REVERSE_KEYWORDS = [
    "merasa tidak perlu peduli terhadap masalah narkoba",
    "merasa tidak nyaman jika harus bergaul",
    "merasa wajar jika kelompok yang berbeda keyakinan",
    "merasa tidak perlu menerapkan nilai-nilai Pancasila",
    "merasa tidak perlu mempelajari sejarah",
    "tidak peduli jika ada pelanggaran HAM",
    "merasa tidak perlu ikut campur",
    "saya mengalami tindak kejahatan",
    "pencurian dan perampokan terjadi",
    "membuat masyarakat tidak percaya kepada hukum",   # dibalik seperti pada notebook 2025
]
REVERSE = [c for c in LIK if any(k.lower() in c.lower() for k in REVERSE_KEYWORDS)]
assert len(REVERSE) == len(REVERSE_KEYWORDS), (len(REVERSE), REVERSE)

# Butir yang dikeluarkan dari skor. Alasan: pada 2025 butir ini berupa niat ("Saya akan melaporkan", skala setuju),
# sedangkan pada 2026 berupa pengalaman (skala frekuensi); korelasinya dengan butir Narkoba lain sekitar -0,07.
EXCLUDE_KEYWORDS = ["pernah melaporkan atau membantu seseorang"]
EXCLUDE = [c for c in LIK if any(k.lower() in c.lower() for k in EXCLUDE_KEYWORDS)]
assert len(EXCLUDE) == len(EXCLUDE_KEYWORDS), (len(EXCLUDE), EXCLUDE)
DIMS = {d: [c for c in cs if c not in EXCLUDE] for d, cs in DIMS.items()}
ITEMS = [c for cs in DIMS.values() for c in cs]      # butir yang dihitung dalam indeks

AGREE = {"Sangat Tidak Setuju": 1, "Tidak Setuju": 2, "Setuju": 3, "Sangat Setuju": 4}
# Frekuensi: Q71 (melaporkan/membantu) berlabel 'Pernah'; Q96-97 berlabel 'Jarang'
FREQ = {"Tidak Pernah": 1, "Pernah": 2, "Jarang": 2, "Sering": 3, "Selalu": 4}
SCALE = {**AGREE, **FREQ}

item_rows = [(d, c.strip(), c in REVERSE) for d, cs in DIMS.items() for c in cs]
pd.DataFrame(item_rows, columns=["Dimensi", "Butir", "Dibalik?"])
"""))

cells.append(md("## 1. Pembersihan data"))

cells.append(code("""
df = raw.copy()
df["durasi_detik"] = (df["Completion time"] - df["Start time"]).dt.total_seconds()
funnel = [("Respons mentah", len(df))]

# (a) Duplikasi Id: salinan identik (Id sama)
dup_id = df.duplicated(subset=[c for c in df.columns if c not in ("durasi_detik", "_berkas")], keep="first")  # nama berkas sumber tidak dihitung
n_dup_id = int(dup_id.sum())
df = df[~dup_id]
funnel.append(("Setelah buang salinan identik (Id sama)", len(df)))

# (b) Duplikasi isi: identitas + seluruh jawaban sama persis (selain Id & waktu)
content_cols = [c for c in df.columns if c not in ("Id", "Start time", "Completion time", "durasi_detik", "_berkas")]
dup_content = df.duplicated(subset=content_cols, keep="first")
n_dup_content = int(dup_content.sum())
df = df[~dup_content]
funnel.append(("Setelah buang duplikasi isi jawaban", len(df)))

# (c) Durasi pengisian terlalu singkat
median_dur = float(df["durasi_detik"].median())
cutoff = MIN_DURATION_FIXED if MIN_DURATION_FIXED else MIN_DURATION_RATIO * median_dur
too_fast = df["durasi_detik"] < cutoff
n_fast = int(too_fast.sum())
df = df[~too_fast].copy()
funnel.append((f"Setelah buang durasi < {cutoff:.0f} detik", len(df)))

# (d) Jawaban seragam: semua butir berskala setuju (termasuk butir negatif) dijawab sama persis
AGREE_ITEMS = [c for c in LIK if set(df[c].dropna().unique()) <= set(AGREE)]   # tanpa 3 butir frekuensi
assert len(AGREE_ITEMS) == 50, len(AGREE_ITEMS)
uniform = df[AGREE_ITEMS].nunique(axis=1) == 1
n_uniform = int(uniform.sum())
df = df[~uniform].copy()
funnel.append(("Setelah buang jawaban seragam di semua butir", len(df)))
print(f"Jawaban seragam dibuang: {n_uniform}")

print(f"Median durasi : {median_dur:.0f} detik ({int(median_dur//60)} mnt {int(median_dur%60)} dtk)")
print(f"Batas durasi  : {cutoff:.0f} detik ({int(cutoff//60)} mnt {int(cutoff%60)} dtk)")
print(f"Pembanding 3m38s (218 dtk) akan membuang: {int((raw.assign(d=(raw['Completion time']-raw['Start time']).dt.total_seconds()).d < 218).sum())} baris dari data mentah")
pd.DataFrame(funnel, columns=["Tahap", "N"])
"""))

cells.append(code("""
# Kelurahan tersebar di 31 kolom (satu per kecamatan) -> satukan
kel_cols = [c for c in df.columns if c.startswith("Kelurahan")]
df["Kelurahan_"] = df[kel_cols].bfill(axis=1).iloc[:, 0]

WILAYAH = {
    "Pusat":   ["Bubutan", "Genteng", "Simokerto", "Tegalsari"],
    "Utara":   ["Bulak", "Kenjeran", "Krembangan", "Pabean Cantian", "Semampir"],
    "Timur":   ["Gubeng", "Gunung Anyar", "Mulyorejo", "Rungkut", "Sukolilo", "Tambaksari", "Tenggilis Mejoyo"],
    "Barat":   ["Asemrowo", "Benowo", "Lakarsantri", "Pakal", "Sambikerep", "Sukomanunggal", "Tandes"],
    "Selatan": ["Dukuh Pakis", "Gayungan", "Jambangan", "Karang Pilang", "Sawahan", "Wiyung", "Wonocolo", "Wonokromo"],
}
KEC2WIL = {k: w for w, ks in WILAYAH.items() for k in ks}
df["Wilayah"] = df["Kecamatan"].map(KEC2WIL)
assert df["Wilayah"].notna().all(), df.loc[df["Wilayah"].isna(), "Kecamatan"].unique()

# Kelengkapan per RW
rw = (df.groupby(["Wilayah", "Kecamatan", "Kelurahan_", "RW"]).size().rename("n").reset_index())
rw["status"] = np.where(rw.n >= TARGET_PER_RW, "Lengkap", np.where(rw.n >= TARGET_PER_RW / 2, "Sebagian", "Kurang"))
print("RW terdata:", len(rw), "| Kelurahan:", rw["Kelurahan_"].nunique(), "| Kecamatan:", rw["Kecamatan"].nunique())
print(rw["status"].value_counts().to_string())
rw.sort_values("n").head(15)
"""))

cells.append(md("## 2. Skoring"))

cells.append(code("""
S = df[LIK].apply(lambda s: s.map(SCALE))
unmapped = int(S.isna().sum().sum() - df[LIK].isna().sum().sum())
assert unmapped == 0, f"{unmapped} nilai jawaban tidak dikenali"
for c in REVERSE:
    S[c] = 5 - S[c]

dim_score = pd.DataFrame({d: S[cs].mean(axis=1, skipna=False) for d, cs in DIMS.items()})   # NaN jika butir kosong
to_index = lambda m: (m - 1) / 3 * 100
dim_n = dim_score.notna().sum()
print("N valid per dimensi:\\n", dim_n.to_string())
"""))

cells.append(code("""
def cronbach(X):
    X = X.dropna()
    k = X.shape[1]
    if len(X) < 2 or k < 2: return np.nan
    return float(k / (k - 1) * (1 - X.var(ddof=1).sum() / X.sum(axis=1).var(ddof=1)))

tbl = pd.DataFrame({
    "N": dim_n,
    "Skor (1-4)": dim_score.mean().round(2),
    "Indeks (0-100)": to_index(dim_score.mean()).round(1),
    "Cronbach α": [round(cronbach(S[DIMS[d]]), 2) for d in DIMS],
})
tbl
"""))

cells.append(md("""
> **Catatan Toleransi:** butir Toleransi baru ada di kuesioner mulai 13 Nov 2026, sehingga hanya sebagian responden yang mengisinya.
> Indeks Toleransi dihitung dari responden tersebut saja. Dimensi lain dihitung dari seluruh responden bersih.
"""))

cells.append(md("## 3. Agregasi & ekspor ke dashboard"))

cells.append(code("""
# Komposit mengikuti notebook 2025: Normatif = rata-rata (Narkoba, Toleransi, Wawasan, HAM);
# Empiris = rata-rata (Kriminalitas, Kelompok Rentan); Total = rata-rata enam dimensi
COMPOSITE = {
    "Normatif": ["Narkoba", "Toleransi", "Wawasan Kebangsaan", "HAM"],
    "Empiris":  ["Kriminalitas", "Kelompok Rentan"],
    "Total":    list(DIMS),
}
def composites(scores, n):
    out = {}
    for name, ds in COMPOSITE.items():
        vals = [scores[d] for d in ds if d in scores]
        out[name] = {"skor": round(float(np.mean(vals)), 3), "indeks": round(float(to_index(np.mean(vals))), 1), "n": int(n)} if vals else None
    return out

def agg(by):
    g = pd.concat([df[by], dim_score], axis=1).groupby(by)
    out = []
    for key, sub in g:
        row = {"nama": key if isinstance(key, str) else " / ".join(map(str, key)), "n": int(len(sub))}
        for d in DIMS:
            v = sub[d].dropna()
            row[d] = {"skor": round(float(v.mean()), 3), "indeks": round(float(to_index(v.mean())), 1), "n": int(len(v))} if len(v) else None
        row.update(composites({d: row[d]["skor"] for d in DIMS if row[d]}, len(sub)))
        out.append(row)
    return out

kec = agg("Kecamatan")
for r in kec: r["wilayah"] = KEC2WIL[r["nama"]]
kel_df = df[["Wilayah", "Kecamatan", "Kelurahan_"]].copy()
kel = agg(["Kecamatan", "Kelurahan_"])
for r in kel:
    r["kecamatan"], r["nama"] = r["nama"].split(" / ", 1)
    if r["Toleransi"] and r["Toleransi"]["n"] < MIN_N_TOLERANSI:
        r["Toleransi"] = None      # hanya disembunyikan; rata-rata kelurahan (Total) tidak diubah

age = pd.cut(df["Usia"], [0, 30, 44, 59, 200], labels=["≤30", "31–44", "45–59", "60+"])
df["Kelompok Usia"] = age.astype(str)

PENDIDIKAN = {"Tidak/belum tamat SD": "SD ke bawah", "SD": "SD ke bawah", "SMP": "SMP", "SMA": "SMA/SMK", "SMK": "SMA/SMK",
              "D1": "D1–D3", "D2": "D1–D3", "D3": "D1–D3", "D4/Sarjana Terapan": "D4/S1", "S1": "D4/S1", "S2": "S2/S3", "S3": "S2/S3"}
df["Pendidikan"] = df["Tingkat Pendidikan Tertinggi"].map(PENDIDIKAN)
assert df["Pendidikan"].notna().all(), df.loc[df["Pendidikan"].isna(), "Tingkat Pendidikan Tertinggi"].unique()
urut_pendidikan = list(dict.fromkeys(PENDIDIKAN.values()))      # rendah ke tinggi

# Konghucu dan Aliran Kepercayaan digabung karena respondennya sangat sedikit
AGAMA = {"Islam": "Islam", "Kristen": "Kristen", "Katolik": "Katolik", "Hindu": "Hindu", "Budha": "Buddha",
         "Konghuchu": "Lainnya", "Aliran Kepercayaan": "Lainnya"}
df["Agama_"] = df["Agama"].map(AGAMA)
assert df["Agama_"].notna().all(), df.loc[df["Agama_"].isna(), "Agama"].unique()

cov_kec = (rw.groupby("Kecamatan").agg(rw=("RW", "size"), lengkap=("status", lambda s: int((s == "Lengkap").sum())),
                                       sebagian=("status", lambda s: int((s == "Sebagian").sum())),
                                       kurang=("status", lambda s: int((s == "Kurang").sum()))).reset_index())
cov_kec["wilayah"] = cov_kec["Kecamatan"].map(KEC2WIL)

results = {
    "meta": {
        "judul": "Indeks Wawasan Kebangsaan & Kamtibmas Kota Surabaya 2026",
        "n_bersih": int(len(df)),
        "n_mentah": int(len(raw)),
        "median_durasi_detik": round(median_dur),
        "batas_durasi_detik": round(cutoff),
        "target_per_rw": TARGET_PER_RW,
        "periode": [str(raw["Start time"].min().date()), str(raw["Start time"].max().date())],
        "metode": "Skor 1-4, butir negatif dibalik; indeks = (skor-1)/3*100",
        "butir_dikeluarkan": [c.strip() for c in EXCLUDE],
    },
    "cleaning": [{"tahap": t, "n": int(n)} for t, n in funnel],
    "dimensi": {d: {"skor": float(tbl.loc[d, "Skor (1-4)"]), "indeks": float(tbl.loc[d, "Indeks (0-100)"]),
                   "alpha": None if pd.isna(tbl.loc[d, "Cronbach α"]) else float(tbl.loc[d, "Cronbach α"]),
                   "n": int(tbl.loc[d, "N"])} for d in DIMS},
    "komposit": composites({d: float(dim_score[d].mean()) for d in DIMS}, len(df)),   # dari skor yang belum dibulatkan
    "wilayah": agg("Wilayah"),
    "kecamatan": kec,
    "kelurahan": kel,
    "unsur": agg("Unsur Masyarakat"),
    "gender": agg("Jenis Kelamin"),
    "usia": sorted(agg("Kelompok Usia"), key=lambda r: ["≤30", "31–44", "45–59", "60+"].index(r["nama"])),
    "pendidikan": sorted(agg("Pendidikan"), key=lambda r: urut_pendidikan.index(r["nama"])),
    # hanya jumlah: skor per agama sengaja tidak diekspor ke situs publik
    "agama": sorted(({"nama": k, "n": int(v)} for k, v in df["Agama_"].value_counts().items()), key=lambda r: (r["nama"] == "Lainnya", -r["n"])),
    "kelengkapan_rw": {
        "ringkasan": {k: int(v) for k, v in rw["status"].value_counts().items()},
        "kecamatan": cov_kec.rename(columns={"Kecamatan": "nama"}).to_dict("records"),
    },
    "butir": [{"dimensi": d, "butir": t, "dibalik": r, "skor": round(float(S[c].mean()), 2)}
              for (d, t, r), c in zip(item_rows, ITEMS)],
}
with open("results.json", "w") as f:
    json.dump(results, f, ensure_ascii=False, indent=1)
print("results.json ditulis:", len(json.dumps(results)) // 1024, "KB (hanya agregat)")
try:
    files.download("results.json")      # Colab
except NameError:
    pass
"""))

cells.append(code("""
import matplotlib.pyplot as plt
fig, ax = plt.subplots(1, 2, figsize=(13, 4.5))
tbl.loc[list(DIMS), "Indeks (0-100)"].plot.barh(ax=ax[0], color="#2f6f9f"); ax[0].set_title("Indeks per dimensi (0-100)")
ax[0].invert_yaxis(); ax[0].set_xlim(0, 100)
heat = pd.DataFrame({d: {r["nama"]: (r[d] or {}).get("indeks", np.nan) for r in results["wilayah"]} for d in DIMS})
im = ax[1].imshow(heat.values, cmap="YlGnBu", vmin=40, vmax=100, aspect="auto")
ax[1].set_xticks(range(len(DIMS)), list(DIMS), rotation=35, ha="right"); ax[1].set_yticks(range(len(heat)), heat.index)
for i in range(heat.shape[0]):
    for j in range(heat.shape[1]): ax[1].text(j, i, f"{heat.values[i,j]:.0f}", ha="center", va="center", fontsize=8)
ax[1].set_title("Indeks per wilayah"); plt.tight_layout(); plt.show()
"""))

nb["cells"] = cells
nb["metadata"] = {"kernelspec": {"display_name": "Python 3", "language": "python", "name": "python3"}}
nbf.write(nb, "Indeks_Wasbang_2026.ipynb")
print("ok")
