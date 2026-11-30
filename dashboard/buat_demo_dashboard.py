"""Buat dashboard CONTOH dari data sintetis untuk melihat tampilan lapisan pohon sebelum ada hasil survei.

Hasil: outputs/dashboard/dashboard_contoh.html (diberi tanda "Contoh data sintetis" di judul peta).
Data: lereng 30% berisi 16 durian, pisang, dan nangka (tests/data_sintetis.chm_kebun), foto udara semu
dari model tinggi, dua kebun dengan cacah lapangan, lalu chm -> puncak -> fusi -> evaluasi seperti aslinya.

    python dashboard/buat_demo_dashboard.py
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "common"))
sys.path.insert(0, str(ROOT / "tests"))

import numpy as np  # noqa: E402
import rasterio  # noqa: E402

import data_sintetis as ds  # noqa: E402

PY = sys.executable
PIPE = ROOT / "scripts" / "pipeline"
EVAL = ROOT / "scripts" / "evaluasi"
DASH = ROOT / "dashboard"
W = ROOT / "outputs" / "contoh_dashboard"
shutil.rmtree(W, ignore_errors=True)
(W / "kebun").mkdir(parents=True)


def run(script_path, *a):
    subprocess.run([PY, str(script_path), *map(str, a)], cwd=ROOT, check=True, capture_output=True)


info = ds.chm_kebun(W / "data")
run(PIPE / "chm.py", W / "data/uji_dsm.tif", "--dtm", W / "data/uji_dtm.tif", "--out", W / "blok_contoh_dsm_chm.tif")
run(PIPE / "puncak_pohon.py", W / "blok_contoh_dsm_chm.tif", "--out", W / "blok_contoh_dsm_chm_puncak.geojson")
shutil.copy(W / "data/uji_tajuk_box.geojson", W / "blok_contoh_tajuk_box.geojson")
run(PIPE / "fusi_yolo_chm.py", W / "blok_contoh_tajuk_box.geojson", W / "blok_contoh_dsm_chm_puncak.geojson",
    W / "blok_contoh_dsm_chm.tif", "--out", W)

# "YOLO saja" = titik tengah setiap box durian (cara pendekatan YOLO tanpa tinggi tajuk)
box = json.loads((W / "blok_contoh_tajuk_box.geojson").read_text())["features"]
pts = [{"type": "Feature", "properties": {"kelas": f["properties"]["kelas"], "confidence": f["properties"]["confidence"]},
        "geometry": {"type": "Point", "coordinates": list(np.mean(f["geometry"]["coordinates"][0][:4], axis=0))}}
       for f in box]
(W / "blok_contoh_pohon.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": pts}))

# foto udara semu: warna dari tinggi tajuk + bayangan lereng
with rasterio.open(W / "data/uji_dsm.tif") as s:
    dsm, prof = s.read(1)[::4, ::4], s.profile
    tf = s.transform * s.transform.scale(4, 4)
with rasterio.open(W / "blok_contoh_dsm_chm.tif") as s:
    chm = np.nan_to_num(s.read(1, out_shape=dsm.shape))
gy, gx = np.gradient(dsm, 0.2)
shade = np.clip(0.55 + 0.45 * (-gx - gy) / np.hypot(gx, gy).clip(1e-3).max() * 4, 0.35, 1.15)[..., None]
tanah, rumput, tajuk = np.array([150, 128, 96]), np.array([118, 150, 88]), np.array([52, 92, 48])
t = np.clip(chm / 20, 0, 1)[..., None]
rgb = np.where(chm[..., None] < 1, rumput, tajuk * (1 - 0.3 * t) + rumput * 0.3 * t)
rgb = (rgb * shade + np.random.default_rng(1).normal(0, 6, rgb.shape)).clip(0, 255).astype(np.uint8)
prof.update(count=3, dtype="uint8", width=dsm.shape[1], height=dsm.shape[0], transform=tf, nodata=None)
with rasterio.open(W / "blok_contoh_ortho.tif", "w", **prof) as d:
    d.write(np.transpose(rgb, (2, 0, 1)))

# dua kebun + cacah lapangan + evaluasi
x0, y0 = ds.origin_utm()
ds.kml(W / "kebun/kebun_contoh.kml", [
    ("Kebun Pak A", ds.to_lonlat([x0, x0 + 60, x0 + 60, x0, x0], [y0, y0, y0 - 120, y0 - 120, y0])),
    ("Kebun Bu B", ds.to_lonlat([x0 + 60, x0 + 120, x0 + 120, x0 + 60, x0 + 60], [y0, y0, y0 - 120, y0 - 120, y0]))])
ds.kml(W / "kebun/Kebun Pak A.kml", [("Kebun Pak A", ds.to_lonlat([x0, x0 + 60, x0 + 60, x0, x0], [y0, y0, y0 - 120, y0 - 120, y0]))])
ds.kml(W / "kebun/Kebun Bu B.kml", [("Kebun Bu B", ds.to_lonlat([x0 + 60, x0 + 120, x0 + 120, x0 + 60, x0 + 60], [y0, y0, y0 - 120, y0 - 120, y0]))])
pk = json.loads((W / "blok_contoh_dsm_chm_puncak.geojson").read_text())["features"][:6]
acuan = []
for i, f in enumerate(pk, 1):
    (lon, lat), = ds.to_lonlat([f["properties"]["x"] + 0.7], [f["properties"]["y"] - 0.7])
    acuan.append([f"A{i:03d}", "2026-11-07", "contoh", lat, lon, 4, "durian", "", "", 8, round(f["properties"]["tinggi_m"] - 0.8, 1)])
ds.isi_formulir(ROOT / "data/lapangan/formulir_lapangan.xlsx", W / "formulir_contoh.xlsx", {
    "Titik_Acuan": acuan,
    "Cacah_Kebun": [["Kebun Pak A", "", "", "", "Kebun Pak A.kml", 7200, 7, 0, 0, "", "", "cadangan", ""],
                    ["Kebun Bu B", "", "", "", "Kebun Bu B.kml", 7200, 9, 0, 0, "", "", "test", ""]]})
for m, f in (("fusi", "blok_contoh_pohon_fusi.geojson"), ("yolo", "blok_contoh_pohon.geojson")):
    run(EVAL / "evaluasi_lapangan.py", W / f, "--formulir", W / "formulir_contoh.xlsx", "--batas-dir", W / "kebun",
        "--chm", W / "blok_contoh_dsm_chm.tif", "--out", W / f"evaluasi_{m}")
# "contoh": true -> dilewati saat buat_dashboard.py mencari hasil asli di outputs/*/info_blok.json
(W / "info_blok.json").write_text(json.dumps({"nama": "Blok contoh", "ortho": str(W / "blok_contoh_ortho.tif"), "contoh": True}))

subprocess.run([PY, str(DASH / "buat_dashboard.py"), "--hasil", W, "--wilayah", W / "kebun/kebun_contoh.kml",
                "--formulir", W / "formulir_contoh.xlsx", "--contoh", "--judul", "Sebaran Durian Desa Baseh",
                "--out", ROOT / "outputs/dashboard/dashboard_contoh.html"], cwd=ROOT, check=True)
print(f"Durian sebenarnya {info['durian_asli']}, box YOLO {info['box_yolo_durian']}, harapan fusi {info['fusi_harapan']}")
