"""Simplify + harmonise boundary files for the web dashboard.

Input : geo/source/kecamatan.geojson, geo/source/kelurahan.geojson (2025 files)
Output: dashboard/data/{kecamatan,kelurahan,wilayah}.geojson  (names match the questionnaire)
"""
import json, re, sys
from shapely.geometry import shape, mapping
from shapely.ops import unary_union

KEC = {"001":"Karang Pilang","002":"Wonocolo","003":"Rungkut","004":"Wonokromo","005":"Tegalsari","006":"Sawahan","007":"Genteng","008":"Gubeng","009":"Sukolilo","010":"Tambaksari","011":"Simokerto","012":"Pabean Cantian","013":"Bubutan","014":"Tandes","015":"Krembangan","016":"Semampir","017":"Kenjeran","018":"Lakarsantri","019":"Benowo","020":"Wiyung","021":"Dukuh Pakis","022":"Gayungan","023":"Jambangan","024":"Tenggilis Mejoyo","025":"Gunung Anyar","026":"Mulyorejo","027":"Sukomanunggal","028":"Asemrowo","029":"Bulak","030":"Pakal","031":"Sambikerep"}
WILAYAH = {
 "Pusat":["Bubutan","Genteng","Simokerto","Tegalsari"],
 "Utara":["Bulak","Kenjeran","Krembangan","Pabean Cantian","Semampir"],
 "Timur":["Gubeng","Gunung Anyar","Mulyorejo","Rungkut","Sukolilo","Tambaksari","Tenggilis Mejoyo"],
 "Barat":["Asemrowo","Benowo","Lakarsantri","Pakal","Sambikerep","Sukomanunggal","Tandes"],
 "Selatan":["Dukuh Pakis","Gayungan","Jambangan","Karang Pilang","Sawahan","Wiyung","Wonocolo","Wonokromo"]}
KEC2W = {k:w for w,ks in WILAYAH.items() for k in ks}
# geojson name -> questionnaire name (same fixes as the 2025 notebook; key = (kecamatan, geo name))
FIX = {("Mulyorejo","Kejawaan Putih Tambak"):"Kejawan Putih Tambak",
       ("Pabean Cantian","Perak Timur"):"Tanjung Perak", ("Pabean Cantian","Perak Utara"):"Tanjung Perak",
       ("Tenggilis Mejoyo","Tengilis Mejoyo"):"Tenggilis Mejoyo", ("Tegalsari","DR. Soetomo"):"Dr. Sutomo",
       ("Sambikerep","Beringin"):"Bringin", ("Benowo","Tambak Oso Wilangun"):"Tambak Osowilangon",
       ("Rungkut","Wonorejo"):"Wonorejo Rungkut"}
R = 5
norm = lambda x: re.sub(r"[^a-z0-9]", "", x.lower())
# nama kelurahan sesuai kuesioner (dari hasil notebook) -> {kecamatan: {nama_ternormalisasi: nama}}
SURVEY = {}
try:
    for k in json.load(open("dashboard/data/results.json"))["kelurahan"]:
        SURVEY.setdefault(k["kecamatan"], {})[norm(k["nama"])] = k["nama"]
except FileNotFoundError:
    pass
def rnd(c):
    return [rnd(x) for x in c] if isinstance(c[0], (list, tuple)) else [round(c[0], R), round(c[1], R)]
def out(geom, tol):
    g = geom.buffer(0).simplify(tol, preserve_topology=True)
    m = mapping(g); m["coordinates"] = rnd(m["coordinates"]); return m
def fc(feats): return {"type":"FeatureCollection","features":feats}

src = sys.argv[1] if len(sys.argv) > 1 else "geo/source"
kg = json.load(open(f"{src}/kelurahan.geojson")); kc = json.load(open(f"{src}/kecamatan.geojson"))

# kelurahan (merge polygons that map to the same questionnaire name)
groups = {}
for f in kg["features"]:
    p = f["properties"]; kec = KEC[p["kd_kecamatan"]]; nm = FIX.get((kec, p["nm_kelurahan"]), p["nm_kelurahan"])
    nm = SURVEY.get(kec, {}).get(norm(nm), nm)      # samakan ejaan dengan nama di kuesioner
    groups.setdefault((kec, nm), []).append(shape(f["geometry"]))
kel = [{"type":"Feature","properties":{"nama":nm,"kecamatan":kec,"wilayah":KEC2W[kec]},
        "geometry":out(unary_union(gs), 0.00025)} for (kec,nm),gs in sorted(groups.items())]

# kecamatan (geo uses "Asem Rowo")
kecs = []; kg_by = {}
for f in kc["features"]:
    nm = KEC[f["properties"]["kd_kecamatan"]]; g = shape(f["geometry"]); kg_by[nm] = g
    kecs.append({"type":"Feature","properties":{"nama":nm,"wilayah":KEC2W[nm]},"geometry":out(g, 0.0003)})
kecs.sort(key=lambda x:x["properties"]["nama"])
# wilayah outlines
wil = [{"type":"Feature","properties":{"nama":w},"geometry":out(unary_union([kg_by[k] for k in ks]), 0.0004)} for w,ks in WILAYAH.items()]

for name, feats in (("kecamatan",kecs),("kelurahan",kel),("wilayah",wil)):
    s = json.dumps(fc(feats), ensure_ascii=False, separators=(",",":"))
    open(f"dashboard/data/{name}.geojson","w").write(s); print(name, len(feats), round(len(s)/1024), "KB")
