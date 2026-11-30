"""Uji ketelitian posisi orthomosaic dengan titik cek independen (CP), metode Perka BIG No. 15/2014.

Koordinat benar  : sheet GCP formulir lapangan, baris bertipe "CP" (diukur GNSS di lapangan).
Koordinat peta   : posisi tengah marka CP yang dibaca di orthomosaic, misalnya dengan QGIS
                   (buat layer titik, klik tengah setiap marka, isi kolom id, lalu ekspor ke CSV
                   berkolom id,x,y dalam CRS orthomosaic atau id,lat,lon).
CE90 = 1,5175 x RMSE_r (horizontal) dan LE90 = 1,6499 x RMSE_z (vertikal, jika ada --dsm).
Kelas ketelitian horizontal Perka BIG 15/2014: kelas 1/2/3 = 0,2/0,3/0,5 mm x penyebut skala.
CP tidak boleh dipakai sebagai GCP saat georeferensi, supaya hasilnya tidak terlalu optimistis.

Contoh:
    python scripts/uji_ketelitian.py data/lapangan/cp_di_orthomosaic.csv --crs EPSG:32749 --dsm data/orthomosaic/blok_A_dsm.tif
"""
import argparse
import csv
from pathlib import Path

import numpy as np
import rasterio
from openpyxl import load_workbook
from rasterio.warp import transform as reproject_points

parser = argparse.ArgumentParser()
parser.add_argument("cp_peta", type=Path, help="CSV posisi CP yang dibaca di orthomosaic (id,x,y atau id,lat,lon)")
parser.add_argument("--crs", default=None, help="CRS kolom x,y di CSV (mis. EPSG:32749); tidak perlu jika lat,lon")
parser.add_argument("--formulir", type=Path, default=Path("data/lapangan/formulir_lapangan.xlsx"))
parser.add_argument("--dsm", type=Path, default=None, help="DSM/DEM GeoTIFF dari fotogrametri, untuk uji vertikal")
parser.add_argument("--out", type=Path, default=Path("outputs/evaluasi"))
args = parser.parse_args()

SCALES = [1000, 2500, 5000, 10000, 25000]
CLASS_MM = {"kelas 1": 0.2, "kelas 2": 0.3, "kelas 3": 0.5}

# koordinat benar dari formulir (lewati baris contoh abu-abu)
ws = load_workbook(args.formulir)["GCP"]
header = [c.value for c in ws[1]]
truth = {}
for r in ws.iter_rows(min_row=2):
    if r[0].font and r[0].font.i and r[0].font.color is not None and r[0].font.color.rgb == "00808080":
        continue
    row = dict(zip(header, (c.value for c in r)))
    if str(row.get("tipe") or "").upper() == "CP" and row.get("lat") not in (None, ""):
        truth[str(row["id"])] = row
if not truth:
    raise SystemExit("Tidak ada titik bertipe CP di sheet GCP formulir.")

with open(args.cp_peta, newline="", encoding="utf-8-sig") as f:
    peta = {str(r["id"]): r for r in csv.DictReader(f)}

ids = sorted(set(truth) & set(peta))
missing = sorted(set(truth) - set(peta))
if missing:
    print(f"CP belum dibaca di orthomosaic: {', '.join(missing)}")
if not ids:
    raise SystemExit("Tidak ada id CP yang sama antara formulir dan CSV.")

# semua koordinat dihitung dalam UTM (meter)
lon_t = [float(truth[i]["lon"]) for i in ids]
lat_t = [float(truth[i]["lat"]) for i in ids]
zone = int((np.mean(lon_t) + 180) // 6) + 1
utm = f"EPSG:{(32600 if np.mean(lat_t) >= 0 else 32700) + zone}"
xt, yt = map(np.array, reproject_points("EPSG:4326", utm, lon_t, lat_t))
first = peta[ids[0]]
if "x" in first and "y" in first:
    if not args.crs:
        raise SystemExit("CSV berkolom x,y: berikan --crs (CRS orthomosaic, mis. EPSG:32749)")
    xm, ym = map(np.array, reproject_points(args.crs, utm, [float(peta[i]["x"]) for i in ids],
                                            [float(peta[i]["y"]) for i in ids]))
else:
    xm, ym = map(np.array, reproject_points("EPSG:4326", utm, [float(peta[i]["lon"]) for i in ids],
                                            [float(peta[i]["lat"]) for i in ids]))

dx, dy = xm - xt, ym - yt
dr = np.hypot(dx, dy)
rmse_x, rmse_y = np.sqrt(np.mean(dx ** 2)), np.sqrt(np.mean(dy ** 2))
rmse_r = np.sqrt(np.mean(dr ** 2))
ce90 = 1.5175 * rmse_r

dz = None
if args.dsm:
    with rasterio.open(args.dsm) as dsm:
        sx, sy = reproject_points(utm, dsm.crs, list(xt), list(yt))
        z_peta = np.array([v[0] for v in dsm.sample(zip(sx, sy))], float)
    z_true = np.array([float(truth[i].get("elevasi_m") or np.nan) for i in ids])
    dz = z_peta - z_true

print(f"=== Uji ketelitian posisi ({len(ids)} titik cek, {utm}) ===")
print(f"{'id':6} {'dx (m)':>8} {'dy (m)':>8} {'dr (m)':>8}" + (f" {'dz (m)':>8}" if dz is not None else ""))
for k, i in enumerate(ids):
    print(f"{i:6} {dx[k]:>8.3f} {dy[k]:>8.3f} {dr[k]:>8.3f}" + (f" {dz[k]:>8.3f}" if dz is not None else ""))
print(f"\nRMSE x = {rmse_x:.3f} m, RMSE y = {rmse_y:.3f} m, RMSE r = {rmse_r:.3f} m")
print(f"CE90 (horizontal, 90%) = {ce90:.3f} m")
if dz is not None and np.isfinite(dz).any():
    rmse_z = np.sqrt(np.nanmean(dz ** 2))
    print(f"RMSE z = {rmse_z:.3f} m -> LE90 (vertikal, 90%) = {1.6499 * rmse_z:.3f} m")
print(f"Rata-rata pergeseran: dx {dx.mean():+.3f} m, dy {dy.mean():+.3f} m "
      "(kalau besar dan searah, kemungkinan ada kesalahan sistematis georeferensi)")

print("\nKelas ketelitian horizontal (Perka BIG 15/2014) yang terpenuhi:")
for s in SCALES:
    ok = [k for k, mm in CLASS_MM.items() if ce90 <= mm / 1000 * s]
    batas = ", ".join(f"{k} <= {mm / 1000 * s:g} m" for k, mm in CLASS_MM.items())
    print(f"  1:{s:<6} {ok[0] if ok else 'tidak memenuhi':16} ({batas})")
if len(ids) < 5:
    print("\nCatatan: titik cek sedikit, sehingga statistiknya lemah. Tambah CP yang tersebar merata.")

args.out.mkdir(parents=True, exist_ok=True)
with open(args.out / "uji_ketelitian.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f)
    w.writerow(["id", "dx_m", "dy_m", "dr_m", "dz_m"])
    for k, i in enumerate(ids):
        w.writerow([i, round(dx[k], 4), round(dy[k], 4), round(dr[k], 4),
                    round(float(dz[k]), 4) if dz is not None else ""])
    w.writerow([])
    w.writerow(["RMSE_r", round(rmse_r, 4), "CE90", round(ce90, 4)])
print(f"Keluaran: {args.out / 'uji_ketelitian.csv'}")
