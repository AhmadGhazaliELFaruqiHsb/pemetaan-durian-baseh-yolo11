"""Buat Canopy Height Model (CHM) = DSM - DTM, yaitu tinggi tajuk di atas tanah, dari hasil fotogrametri.

DSM (permukaan, termasuk puncak pohon) dan DTM (tanah) dihasilkan WebODM/ODM dengan opsi --dsm --dtm
(file odm_dem/dsm.tif dan odm_dem/dtm.tif) atau Metashape (DEM dari dense cloud, dengan klasifikasi ground).

Kalau DTM tidak ada atau buruk (kebun sangat rapat sehingga tanah jarang terlihat), pakai --tanpa-dtm:
tanah diperkirakan dari DSM dengan morphological opening berjendela lebih besar dari tajuk terbesar
(perkiraan kasar; makin curam lereng, makin besar galatnya).

Contoh:
    python scripts/chm.py data/orthomosaic/blok_A_dsm.tif --dtm data/orthomosaic/blok_A_dtm.tif
    python scripts/chm.py data/orthomosaic/blok_A_dsm.tif --tanpa-dtm --jendela-tanah 25
"""
import argparse
from pathlib import Path

import numpy as np
import rasterio
from rasterio.warp import Resampling, reproject
from scipy import ndimage

parser = argparse.ArgumentParser()
parser.add_argument("dsm", type=Path, help="DSM GeoTIFF (meter)")
parser.add_argument("--dtm", type=Path, default=None, help="DTM GeoTIFF (meter); diselaraskan ke grid DSM")
parser.add_argument("--tanpa-dtm", action="store_true", help="perkirakan tanah dari DSM (morphological opening)")
parser.add_argument("--jendela-tanah", type=float, default=25.0,
                    help="lebar jendela (m) untuk --tanpa-dtm; harus > diameter tajuk terbesar")
parser.add_argument("--res", type=float, default=0.25,
                    help="resolusi CHM (m/piksel); DSM 3 cm terlalu detail dan berisik untuk mencari puncak pohon")
parser.add_argument("--smooth", type=float, default=0.5, help="sigma Gaussian (m) untuk meredam derau DSM")
parser.add_argument("--max-tinggi", type=float, default=50.0, help="nilai CHM di atas ini dianggap derau")
parser.add_argument("--out", type=Path, default=None, help="default: <dsm>_chm.tif")
args = parser.parse_args()
if not args.dtm and not args.tanpa_dtm:
    parser.error("berikan --dtm atau --tanpa-dtm")

with rasterio.open(args.dsm) as src:
    if not src.crs or not src.crs.is_projected:
        raise SystemExit("DSM harus memakai CRS proyeksi bermeter (mis. UTM 49S, EPSG:32749)")
    factor = max(1, round(args.res / abs(src.res[0])))
    width, height = src.width // factor, src.height // factor
    transform = src.transform * src.transform.scale(src.width / width, src.height / height)
    dsm = np.full((height, width), np.nan, np.float32)
    reproject(rasterio.band(src, 1), dsm, src_transform=src.transform, src_crs=src.crs, dst_transform=transform,
              dst_crs=src.crs, src_nodata=src.nodata, dst_nodata=np.nan, resampling=Resampling.average)
    crs = src.crs
res = abs(transform.a)
print(f"DSM : {args.dsm.name}, diresampel ke {res:.2f} m/piksel ({width} x {height})")

valid = np.isfinite(dsm)
if args.tanpa_dtm:
    # tanah ~ nilai minimum di jendela besar, lalu dihaluskan (opening = erosi lalu dilasi)
    win = max(3, int(round(args.jendela_tanah / res)) | 1)
    filled = np.where(valid, dsm, np.nanmax(dsm))
    ground = ndimage.grey_opening(filled, size=(win, win))
    ground = ndimage.uniform_filter(ground, size=win)
    print(f"DTM : diperkirakan dari DSM (opening {args.jendela_tanah:g} m) - hasil kasar, cek di lereng curam")
else:
    with rasterio.open(args.dtm) as src:
        ground = np.full((height, width), np.nan, np.float32)
        reproject(rasterio.band(src, 1), ground, src_transform=src.transform, src_crs=src.crs,
                  dst_transform=transform, dst_crs=crs, src_nodata=src.nodata, dst_nodata=np.nan,
                  resampling=Resampling.bilinear)
    valid &= np.isfinite(ground)
    print(f"DTM : {args.dtm.name}")

chm = dsm - ground
if args.smooth > 0:
    sigma = args.smooth / res
    # Gaussian yang menghormati nodata: rata-rata berbobot dengan mask valid
    num = ndimage.gaussian_filter(np.where(valid, chm, 0), sigma)
    den = ndimage.gaussian_filter(valid.astype(np.float32), sigma)
    chm = np.where(den > 0, num / np.maximum(den, 1e-6), np.nan)
chm = np.clip(chm, 0, None)
chm[(chm > args.max_tinggi) | ~valid] = np.nan

out = args.out or args.dsm.with_name(args.dsm.stem + "_chm.tif")
with rasterio.open(out, "w", driver="GTiff", width=width, height=height, count=1, dtype="float32", crs=crs,
                   transform=transform, nodata=np.nan, compress="deflate") as dst:
    dst.write(chm.astype(np.float32), 1)

v = chm[np.isfinite(chm)]
print(f"CHM : tinggi median {np.median(v):.1f} m, persentil 95 {np.percentile(v, 95):.1f} m, "
      f"maks {v.max():.1f} m; {np.mean(v > 5):.0%} area > 5 m")
print(f"Keluaran: {out}")
