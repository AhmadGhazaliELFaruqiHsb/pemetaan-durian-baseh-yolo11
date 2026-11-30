"""Siapkan foto drone biasa (bukan orthomosaic) sebagai "tile" dataset: diperkecil ke GSD target + tiles_index.json.

Dipakai untuk dataset luar (mis. InterDuPa-UAV) atau foto uji terbang sebelum ada orthomosaic.
GSD foto asli dihitung dari tinggi terbang dan focal length di metadata DJI, lalu foto diperkecil supaya
GSD-nya sama dengan rencana survei Baseh (default 3,2 cm). Dengan begitu ukuran tajuk dalam piksel
mirip dengan data Baseh nanti. Batas jejak foto di tanah (UTM) disimpan di tiles_index.json sehingga
split_by_area.py bisa membagi train/val/test per area dan membuang foto yang tumpang tindih antar-split.

Contoh:
    python scripts/siapkan_foto_dataset.py "data/raw/interdupa_uav/30 meter/4 year" --nama idp_30m_4th
"""
import argparse
import json
from pathlib import Path

import sys

from PIL import Image
from rasterio.warp import transform as reproject_points

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from photo_meta import corners, footprint_size, read_photo  # noqa: E402

parser = argparse.ArgumentParser()
parser.add_argument("folder", type=Path, help="folder foto JPG drone")
parser.add_argument("--nama", required=True, help="nama kelompok/area, menjadi folder data/tiles/<nama>")
parser.add_argument("--gsd", type=float, default=3.2, help="GSD target (cm/piksel)")
parser.add_argument("--out", type=Path, default=Path("data/tiles"))
parser.add_argument("--quality", type=int, default=95)
args = parser.parse_args()

# "._*" = file metadata macOS (AppleDouble), bukan foto
files = sorted(p for p in args.folder.iterdir() if p.suffix.lower() in (".jpg", ".jpeg") and not p.name.startswith("._"))
if not files:
    raise SystemExit(f"Tidak ada foto JPG di {args.folder}")
out = args.out / args.nama
out.mkdir(parents=True, exist_ok=True)

tiles, crs, skipped = [], None, 0
for f in files:
    p = read_photo(f, sharpness=False)
    size = footprint_size(p)
    if "lat" not in p or not size:
        skipped += 1
        continue
    p["fw"], p["fh"] = size
    if crs is None:
        crs = f"EPSG:{(32600 if p['lat'] >= 0 else 32700) + int((p['lon'] + 180) // 6) + 1}"
    (p["x"],), (p["y"],) = reproject_points("EPSG:4326", crs, [p["lon"]], [p["lat"]])
    gsd_cm = p["fw"] / p["width"] * 100
    scale = min(1.0, gsd_cm / args.gsd)  # hanya memperkecil, tidak memperbesar
    w, h = round(p["width"] * scale), round(p["height"] * scale)
    with Image.open(f) as im:
        im.convert("RGB").resize((w, h), Image.LANCZOS).save(out / f"{args.nama}_{f.stem}.jpg", quality=args.quality)
    c = corners(p)
    tiles.append({"file": f"{args.nama}_{f.stem}.jpg", "row": 0, "col": 0, "width": w, "height": h,
                  "valid_ratio": 1.0, "bounds": [float(c[:, 0].min()), float(c[:, 1].min()),
                                                 float(c[:, 0].max()), float(c[:, 1].max())],
                  "sumber": str(f), "gsd_asli_cm": round(gsd_cm, 2), "gsd_cm": round(gsd_cm / scale, 2)})

index = {"raster": str(args.folder.resolve()), "crs": crs, "transform": None, "tile": None, "overlap": None,
         "jenis": "foto", "tiles": tiles}
(out / "tiles_index.json").write_text(json.dumps(index, indent=2))
if tiles:
    print(f"{len(tiles)} foto -> {out} | GSD asli {tiles[0]['gsd_asli_cm']} cm -> {tiles[0]['gsd_cm']} cm, "
          f"ukuran {tiles[0]['width']}x{tiles[0]['height']} px" + (f" | {skipped} dilewati (tanpa GPS/tinggi)" if skipped else ""))
