"""Cari puncak pohon (treetop) dan batas tajuk dari CHM: local maxima berjendela variabel + watershed.

Prinsip: puncak pohon adalah titik tertinggi di sekitarnya. Jendela pencarian membesar sesuai tinggi
pohon (pohon tinggi bertajuk lebar), sehingga cabang besar pada satu tajuk tidak terhitung sebagai
pohon terpisah, sedangkan pohon pendek yang berdekatan tetap terpisah. Batas tajuk didapat dengan
watershed dari setiap puncak.

Contoh:
    python scripts/puncak_pohon.py data/orthomosaic/blok_A_dsm_chm.tif --min-tinggi 5
"""
import argparse
import json
from pathlib import Path

import numpy as np
import rasterio
from rasterio.warp import transform as reproject_points
from scipy.spatial import cKDTree
from skimage.feature import peak_local_max
from skimage.segmentation import watershed

parser = argparse.ArgumentParser()
parser.add_argument("chm", type=Path, help="CHM GeoTIFF (keluaran chm.py)")
parser.add_argument("--min-tinggi", type=float, default=5.0,
                    help="puncak lebih rendah dari ini diabaikan (pisang, kopi, semak)")
parser.add_argument("--rasio-tajuk", type=float, default=0.4,
                    help="perkiraan diameter tajuk / tinggi pohon; menentukan jendela pencarian puncak")
parser.add_argument("--min-jarak", type=float, default=2.0, help="jarak minimum antarpuncak (m)")
parser.add_argument("--out", type=Path, default=None, help="default: <chm>_puncak.geojson")
args = parser.parse_args()

with rasterio.open(args.chm) as src:
    chm = src.read(1).astype(np.float32)
    tf, crs = src.transform, src.crs
res = abs(tf.a)
valid = np.isfinite(chm)
chm0 = np.where(valid, chm, 0)

# 1. kandidat: semua maksimum lokal dengan jendela terkecil
# batas bawah 0,5 m: di bawahnya permukaan tanah yang datar menghasilkan jutaan "puncak" palsu
cand = peak_local_max(chm0, min_distance=max(1, int(args.min_jarak / res)),
                      threshold_abs=max(args.min_tinggi, 0.5), exclude_border=False)
h = chm0[cand[:, 0], cand[:, 1]]

# 2. jendela variabel: puncak yang lebih rendah dibuang jika berada dalam radius tajuk puncak yang lebih tinggi
order = np.argsort(-h)
cand, h = cand[order], h[order]
xy = cand[:, ::-1] * res  # (kolom, baris) dalam meter, cukup untuk jarak relatif
tree = cKDTree(xy)
keep = np.ones(len(cand), bool)
for i in range(len(cand)):
    if not keep[i]:
        continue
    radius = max(args.min_jarak, 0.5 * args.rasio_tajuk * h[i])
    for j in tree.query_ball_point(xy[i], radius):
        if j > i:
            keep[j] = False
peaks, heights = cand[keep], h[keep]
print(f"Puncak: {len(cand)} kandidat -> {len(peaks)} puncak pohon (tinggi >= {args.min_tinggi:g} m)")

# 3. batas tajuk dengan watershed dari setiap puncak
markers = np.zeros(chm.shape, np.int32)
markers[peaks[:, 0], peaks[:, 1]] = np.arange(1, len(peaks) + 1)
crowns = watershed(-chm0, markers, mask=valid & (chm0 >= 0.5 * args.min_tinggi))
area = np.bincount(crowns.ravel(), minlength=len(peaks) + 1)[1:] * res * res
diam = 2 * np.sqrt(area / np.pi)

# 4. simpan titik puncak (GeoJSON WGS84) + raster tajuk
mx, my = tf * (peaks[:, 1] + 0.5, peaks[:, 0] + 0.5)
lon, lat = reproject_points(crs, "EPSG:4326", list(mx), list(my))
feats = [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [round(lon[i], 8), round(lat[i], 8)]},
          "properties": {"id": i + 1, "tinggi_m": round(float(heights[i]), 2),
                         "diameter_tajuk_chm_m": round(float(diam[i]), 2),
                         "x": round(float(mx[i]), 3), "y": round(float(my[i]), 3)}}
         for i in range(len(peaks))]
out = args.out or args.chm.with_name(args.chm.stem + "_puncak.geojson")
out.write_text(json.dumps({"type": "FeatureCollection", "metadata": {"crs_xy": crs.to_string(),
                                                                    "chm": str(args.chm)}, "features": feats}))
with rasterio.open(out.with_suffix(".tajuk.tif"), "w", driver="GTiff", width=chm.shape[1], height=chm.shape[0],
                   count=1, dtype="int32", crs=crs, transform=tf, nodata=0, compress="deflate") as dst:
    dst.write(crowns.astype(np.int32), 1)
if len(peaks):
    print(f"Tinggi puncak: median {np.median(heights):.1f} m; diameter tajuk median {np.median(diam):.1f} m")
print(f"Keluaran: {out} (+ {out.with_suffix('.tajuk.tif').name})")
