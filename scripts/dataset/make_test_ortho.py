"""Buat orthomosaic SINTETIS (GeoTIFF, UTM 49S sekitar Desa Baseh) untuk menguji pipeline.

Gambar bus ditempel di posisi yang diketahui, sebagian sengaja melintasi batas tile,
supaya penggabungan deteksi ganda dan konversi koordinat bisa dicek. Hasil yang benar:
jumlah 'bus' terdeteksi = jumlah bus yang ditempel, dan koordinatnya cocok dengan ground_truth.csv.
"""
import csv
from pathlib import Path

import numpy as np
import rasterio
from PIL import Image
from rasterio.transform import from_origin
from rasterio.warp import transform as reproject_points

SIZE = 3000  # piksel
GSD = 0.03   # 3 cm/piksel, sesuai rencana CD-1
OBJ_W, OBJ_H = 300, 400
# posisi kiri-atas tiap objek; dengan tile 1024 & overlap 0.25 batas tile ada di x/y = 768, 1024, 1536, 1792, ...
POSITIONS = [(100, 100), (650, 150), (900, 900), (1450, 700), (2100, 300),
             (300, 1600), (1700, 1650), (2400, 2400), (1000, 2300)]

out = Path("data/orthomosaic")
out.mkdir(parents=True, exist_ok=True)
rng = np.random.default_rng(0)
canvas = (rng.normal(0, 8, (SIZE, SIZE, 3)) + [70, 110, 60]).clip(0, 255).astype(np.uint8)
bus = Path("data/raw/bus.jpg")
if not bus.exists():  # clone baru dari GitHub: pakai gambar contoh bawaan paket Ultralytics
    from ultralytics.utils import ASSETS
    bus = ASSETS / "bus.jpg"
obj = np.asarray(Image.open(bus).convert("RGB").resize((OBJ_W, OBJ_H)))
for x, y in POSITIONS:
    canvas[y:y + OBJ_H, x:x + OBJ_W] = obj

# sudut kanan atas dibuat nodata, mirip tepi orthomosaic
alpha = np.full((SIZE, SIZE), 255, np.uint8)
alpha[:700, 2600:] = 0
canvas[alpha == 0] = 0

# titik kiri-atas raster di sekitar Desa Baseh (lon 109.19, lat -7.33) dalam UTM 49S
(x0,), (y0,) = reproject_points("EPSG:4326", "EPSG:32749", [109.19], [-7.33])
tf = from_origin(x0, y0, GSD, GSD)
path = out / "uji_sintetis.tif"
with rasterio.open(path, "w", driver="GTiff", width=SIZE, height=SIZE, count=4, dtype="uint8",
                   crs="EPSG:32749", transform=tf, photometric="RGB", compress="deflate") as dst:
    dst.write(np.transpose(canvas, (2, 0, 1)), [1, 2, 3])
    dst.write(alpha, 4)
    dst.colorinterp = [rasterio.enums.ColorInterp.red, rasterio.enums.ColorInterp.green,
                       rasterio.enums.ColorInterp.blue, rasterio.enums.ColorInterp.alpha]

with open(out / "uji_sintetis_ground_truth.csv", "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["id", "x", "y"])
    for i, (x, y) in enumerate(POSITIONS, 1):
        mx, my = tf * (x + OBJ_W / 2, y + OBJ_H / 2)
        w.writerow([i, round(mx, 3), round(my, 3)])
print(f"{path} dibuat: {len(POSITIONS)} objek, GSD {GSD} m")
