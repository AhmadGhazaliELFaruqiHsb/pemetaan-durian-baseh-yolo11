"""Buat DEM GeoTIFF (WGS84) dari titik sampel ketinggian cache rencana_blok.py, untuk "Custom DEM" perencana misi.

Dipakai ketika layanan kontur online perencana misi (mis. Open-Elevation di AerialNav) sedang membatasi
permintaan (HTTP 429). Titik sampel SRTM 30 m dari rencana_blok.py diinterpolasi ke grid ±30 m.

Contoh:
    python scripts/dem_dari_sampel.py data/lapangan/batas_desa_baseh.kml
Hasil: data/lapangan/blok/dem_srtm_baseh.tif
"""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.interpolate import griddata
from shapely.geometry import Polygon

from rencana_blok_io import grid_sampel

parser = argparse.ArgumentParser()
parser.add_argument("batas", type=Path, help="batas desa (KML) yang sama dengan rencana_blok.py")
parser.add_argument("--grid", type=float, default=50, help="jarak grid sampel yang dipakai rencana_blok.py (m)")
parser.add_argument("--dem", default="srtm30m")
parser.add_argument("--res", type=float, default=0.0003, help="ukuran piksel DEM (derajat, ±33 m)")
parser.add_argument("--buffer", type=float, default=0.004, help="perluasan batas (derajat, ±450 m) agar jalur di tepi blok tercakup")
parser.add_argument("--out", type=Path, default=Path("data/lapangan/blok/dem_srtm_baseh.tif"))
args = parser.parse_args()

lon, lat = grid_sampel(args.batas, args.grid)
cache = args.out.parent / f"_elev_cache_{args.dem}_{int(args.grid)}m.json"
elev = np.array(json.loads(cache.read_text()), float)
if len(elev) != len(lon):
    raise SystemExit(f"Cache {cache.name} ({len(elev)} titik) tidak cocok dengan grid ({len(lon)} titik); jalankan rencana_blok.py dulu")

x0, x1 = lon.min() - args.buffer, lon.max() + args.buffer
y0, y1 = lat.min() - args.buffer, lat.max() + args.buffer
xs = np.arange(x0, x1, args.res) + args.res / 2
ys = np.arange(y1, y0, -args.res) - args.res / 2
gx, gy = np.meshgrid(xs, ys)
z = griddata((lon, lat), elev, (gx, gy), method="linear")
z_near = griddata((lon, lat), elev, (gx, gy), method="nearest")
z = np.where(np.isfinite(z), z, z_near).astype(np.float32)  # di luar desa: nilai titik terdekat

import rasterio  # noqa: E402  (diimpor di sini: hanya bagian ini yang butuh GDAL)
from rasterio.transform import from_origin  # noqa: E402

args.out.parent.mkdir(parents=True, exist_ok=True)
with rasterio.open(args.out, "w", driver="GTiff", width=len(xs), height=len(ys), count=1, dtype="float32",
                   crs="EPSG:4326", transform=from_origin(x0, y1, args.res, args.res)) as dst:
    dst.write(z, 1)
print(f"DEM {len(xs)} x {len(ys)} piksel, {z.min():.0f}-{z.max():.0f} mdpl -> {args.out} "
      f"({args.out.stat().st_size / 1024:.0f} KB)")
