"""Potong orthomosaic GeoTIFF menjadi tile JPG untuk anotasi dataset.

Setiap tile dicatat di tiles_index.json beserta posisi piksel dan koordinatnya,
sehingga anotasi bisa dikembalikan ke peta dan pembagian train/val/test bisa per area.

Contoh:
    python scripts/tile_orthomosaic.py data/orthomosaic/blok_A.tif --tile 1024 --overlap 0.25
"""
import argparse
import json
from pathlib import Path

import rasterio
from PIL import Image

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from geo_utils import iter_windows, read_rgb  # noqa: E402

parser = argparse.ArgumentParser()
parser.add_argument("raster", type=Path, help="orthomosaic GeoTIFF")
parser.add_argument("--out", type=Path, default=Path("data/tiles"))
parser.add_argument("--tile", type=int, default=1024, help="ukuran tile (piksel)")
parser.add_argument("--overlap", type=float, default=0.25, help="tumpang tindih antartile (0-0.9)")
parser.add_argument("--min-valid", type=float, default=0.5,
                    help="lewati tile yang piksel validnya (bukan nodata) di bawah rasio ini")
parser.add_argument("--quality", type=int, default=95)
args = parser.parse_args()

out_dir = args.out / args.raster.stem
out_dir.mkdir(parents=True, exist_ok=True)

with rasterio.open(args.raster) as src:
    gsd_x, gsd_y = src.res
    print(f"Raster : {src.width} x {src.height} piksel, {src.count} band, CRS {src.crs}")
    print(f"GSD    : {gsd_x:.4f} x {gsd_y:.4f} (satuan CRS)")

    tiles, skipped = [], 0
    for row, col, window in iter_windows(src.width, src.height, args.tile, args.overlap):
        rgb, mask = read_rgb(src, window)
        valid = mask.mean()
        if valid < args.min_valid:
            skipped += 1
            continue
        name = f"{args.raster.stem}_r{row:06d}_c{col:06d}.jpg"
        Image.fromarray(rgb).save(out_dir / name, quality=args.quality)
        left, bottom, right, top = rasterio.windows.bounds(window, src.transform)
        tiles.append({
            "file": name,
            "row": row,
            "col": col,
            "width": int(window.width),
            "height": int(window.height),
            "valid_ratio": round(float(valid), 3),
            "bounds": [left, bottom, right, top],
        })

    index = {
        "raster": str(args.raster.resolve()),
        "crs": src.crs.to_string() if src.crs else None,
        "transform": list(src.transform)[:6],
        "tile": args.tile,
        "overlap": args.overlap,
        "tiles": tiles,
    }

(out_dir / "tiles_index.json").write_text(json.dumps(index, indent=2))
print(f"Tile   : {len(tiles)} disimpan, {skipped} dilewati (nodata) -> {out_dir}")
