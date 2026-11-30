"""Deteksi pohon pada orthomosaic GeoTIFF dengan YOLO11, lalu simpan lokasinya sebagai GeoJSON.

Alur:
  1. orthomosaic dibaca per tile (tidak dimuat utuh ke memori),
  2. tiap tile dideteksi YOLO11,
  3. koordinat box dikembalikan ke piksel orthomosaic,
  4. deteksi ganda dari tile yang bertumpang tindih digabung,
  5. titik tengah box diubah ke koordinat peta -> GeoJSON (WGS84) + CSV.

Contoh:
    python scripts/detect_to_geojson.py data/orthomosaic/blok_A.tif --model runs/train/durian/weights/best.pt
"""
import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np
import rasterio
import torch
from rasterio.warp import transform as reproject_points
from ultralytics import YOLO

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from geo_utils import iter_windows, read_rgb  # noqa: E402

parser = argparse.ArgumentParser()
parser.add_argument("raster", type=Path, help="orthomosaic GeoTIFF")
parser.add_argument("--model", default="models/yolo11n.pt", help="bobot hasil training (best.pt)")
parser.add_argument("--tile", type=int, default=1024)
parser.add_argument("--overlap", type=float, default=0.25)
parser.add_argument("--imgsz", type=int, default=None, help="ukuran input model (default = --tile)")
parser.add_argument("--conf", type=float, default=0.25, help="ambang confidence")
parser.add_argument("--boleh-tumpuk", action="store_true",
                    help="matikan NMS lintas kelas (bawaan: satu pohon hanya boleh punya satu kotak)")
parser.add_argument("--merge-ios", type=float, default=0.5,
                    help="gabungkan box dari tile berbeda jika irisan/luas box terkecil > nilai ini")
parser.add_argument("--classes", type=int, nargs="*", default=None, help="hanya kelas tertentu (default semua)")
parser.add_argument("--min-valid", type=float, default=0.2, help="lewati tile yang sebagian besar nodata")
parser.add_argument("--batch", type=int, default=8)
parser.add_argument("--out", type=Path, default=Path("outputs"))
parser.add_argument("--save-boxes", action="store_true", help="simpan juga poligon box (GeoJSON terpisah)")
args = parser.parse_args()
imgsz = args.imgsz or args.tile


def merge_duplicates(boxes, scores, tile_ids, cls, ios_thr, cell):
    """Gabungkan deteksi ganda dari tile yang berbeda (greedy, urut confidence).

    Box yang terpotong di tepi tile punya IoU kecil terhadap box utuh di tile tetangga,
    jadi dipakai IoS (intersection over smaller). Box hasil gabungan = gabungan (union) keduanya.
    Hanya pasangan dari tile berbeda dan kelas yang sama yang digabung; duplikat dalam satu tile
    sudah ditangani NMS YOLO.
    """
    order = np.argsort(-scores)
    boxes, scores, tile_ids, cls = boxes[order].copy(), scores[order], tile_ids[order], cls[order]
    centers = (boxes[:, :2] + boxes[:, 2:]) / 2
    # grid spasial agar tiap box hanya dibandingkan dengan tetangga dekat
    grid = defaultdict(list)
    cells = np.floor(centers / cell).astype(int)
    for i, (cx, cy) in enumerate(cells):
        grid[(cx, cy)].append(i)

    alive = np.ones(len(boxes), bool)
    for i in range(len(boxes)):
        if not alive[i]:
            continue
        cx, cy = cells[i]
        cand = [j for dx in (-1, 0, 1) for dy in (-1, 0, 1) for j in grid[(cx + dx, cy + dy)]
                if j > i and alive[j] and tile_ids[j] != tile_ids[i] and cls[j] == cls[i]]
        if not cand:
            continue
        cand = np.array(cand)
        b, c = boxes[i], boxes[cand]
        iw = np.clip(np.minimum(b[2], c[:, 2]) - np.maximum(b[0], c[:, 0]), 0, None)
        ih = np.clip(np.minimum(b[3], c[:, 3]) - np.maximum(b[1], c[:, 1]), 0, None)
        area_b = (b[2] - b[0]) * (b[3] - b[1])
        area_c = (c[:, 2] - c[:, 0]) * (c[:, 3] - c[:, 1])
        ios = iw * ih / np.minimum(area_b, area_c)
        dup = cand[ios > ios_thr]
        if len(dup):
            boxes[i, :2] = np.minimum(b[:2], boxes[dup, :2].min(axis=0))
            boxes[i, 2:] = np.maximum(b[2:], boxes[dup, 2:].max(axis=0))
            alive[dup] = False
    return order[alive], boxes[alive], scores[alive]


model = YOLO(args.model)
names = model.names
device = 0 if torch.cuda.is_available() else "cpu"

all_boxes, all_scores, all_cls, all_tile = [], [], [], []
with rasterio.open(args.raster) as src:
    crs, tf = src.crs, src.transform
    windows = list(iter_windows(src.width, src.height, args.tile, args.overlap))
    print(f"Raster : {src.width} x {src.height} piksel, CRS {crs}, {len(windows)} tile")

    def flush(batch):
        imgs = [img for _, img in batch]
        results = model.predict(imgs, imgsz=imgsz, conf=args.conf, classes=args.classes,
                                agnostic_nms=not args.boleh_tumpuk,
                                device=device, verbose=False)
        for (tile_id, _), r in zip(batch, results):
            if not len(r.boxes):
                continue
            row, col = windows[tile_id][:2]
            xyxy = r.boxes.xyxy.cpu().numpy() + np.array([col, row, col, row])
            all_boxes.append(xyxy)
            all_scores.append(r.boxes.conf.cpu().numpy())
            all_cls.append(r.boxes.cls.cpu().numpy().astype(int))
            all_tile.append(np.full(len(xyxy), tile_id))

    batch, skipped = [], 0
    for tile_id, (row, col, window) in enumerate(windows):
        rgb, mask = read_rgb(src, window)
        if mask.mean() < args.min_valid:
            skipped += 1
            continue
        batch.append((tile_id, np.ascontiguousarray(rgb[..., ::-1])))  # Ultralytics: numpy = BGR
        if len(batch) == args.batch:
            flush(batch)
            batch = []
        print(f"\rDeteksi: tile {tile_id + 1}/{len(windows)}", end="")
    if batch:
        flush(batch)
    print(f"\nDilewati (nodata): {skipped} tile")

if not all_boxes:
    print("Tidak ada pohon terdeteksi.")
    raise SystemExit

boxes = np.concatenate(all_boxes)
scores = np.concatenate(all_scores)
cls = np.concatenate(all_cls)
tiles = np.concatenate(all_tile)
raw = len(boxes)
idx, boxes, scores = merge_duplicates(boxes, scores, tiles, cls, args.merge_ios, cell=args.tile)
cls = cls[idx]
print(f"Deteksi mentah {raw} -> setelah gabung duplikat tepi tile: {len(boxes)}")

# titik tengah box (piksel) -> koordinat CRS orthomosaic -> WGS84 untuk GeoJSON
cx, cy = (boxes[:, 0] + boxes[:, 2]) / 2, (boxes[:, 1] + boxes[:, 3]) / 2
mx, my = tf * (cx, cy)
lon, lat = reproject_points(crs, "EPSG:4326", mx, my)
projected = crs is not None and crs.is_projected
gsd = abs(tf.a)

features, box_features, rows = [], [], []
for i in range(len(boxes)):
    w_px, h_px = boxes[i, 2] - boxes[i, 0], boxes[i, 3] - boxes[i, 1]
    props = {
        "id": i + 1,
        "kelas": names[int(cls[i])],
        "confidence": round(float(scores[i]), 3),
        "x": round(float(mx[i]), 3),
        "y": round(float(my[i]), 3),
        # diameter tajuk perkiraan dari rata-rata lebar & tinggi box
        "diameter_tajuk_m": round(float((w_px + h_px) / 2 * gsd), 2) if projected else None,
    }
    features.append({"type": "Feature", "properties": props,
                     "geometry": {"type": "Point", "coordinates": [round(lon[i], 8), round(lat[i], 8)]}})
    rows.append({**props, "lon": round(lon[i], 8), "lat": round(lat[i], 8)})
    if args.save_boxes:
        x0, y0, x1, y1 = boxes[i]
        bx, by = tf * (np.array([x0, x1, x1, x0, x0]), np.array([y0, y0, y1, y1, y0]))
        blon, blat = reproject_points(crs, "EPSG:4326", bx, by)
        box_features.append({"type": "Feature", "properties": props,
                             "geometry": {"type": "Polygon", "coordinates": [[list(p) for p in zip(blon, blat)]]}})

args.out.mkdir(parents=True, exist_ok=True)
stem = args.raster.stem
meta = {"sumber": str(args.raster), "model": str(args.model), "crs_xy": crs.to_string() if crs else None}
(args.out / f"{stem}_pohon.geojson").write_text(
    json.dumps({"type": "FeatureCollection", "metadata": meta, "features": features}))
if args.save_boxes:
    (args.out / f"{stem}_tajuk_box.geojson").write_text(
        json.dumps({"type": "FeatureCollection", "metadata": meta, "features": box_features}))
with open(args.out / f"{stem}_pohon.csv", "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)

print(f"Rekap  : {len(features)} objek")
for k, v in zip(*np.unique([names[int(c)] for c in cls], return_counts=True)):
    print(f"  {k}: {v}")
print(f"Output : {args.out / (stem + '_pohon.geojson')}, {args.out / (stem + '_pohon.csv')}")
