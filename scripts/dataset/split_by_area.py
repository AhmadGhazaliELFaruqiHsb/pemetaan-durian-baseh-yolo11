"""Bagi tile beranotasi menjadi train/val/test BERDASARKAN AREA, lalu salin ke datasets/durian.

Tile yang bertetangga saling tumpang tindih dan berisi pohon yang sama. Kalau dibagi acak per tile,
data uji "bocor" ke data latih dan kinerja yang dilaporkan terlalu tinggi (CD-1 subbab 1.2).
Karena itu tile dikelompokkan per area, lalu seluruh area masuk ke satu split yang sama.

Struktur masukan:
    data/tiles/<orthomosaic>/tiles_index.json + *.jpg   (dari tile_orthomosaic.py)
    data/labels/<orthomosaic>/*.txt                     (ekspor YOLO dari alat anotasi)
Tile tanpa file .txt dianggap belum dianotasi dan dilewati; .txt kosong = tile tanpa pohon.

Contoh:
    python scripts/split_by_area.py --group grid --cell 100
    python scripts/split_by_area.py --group raster --test-areas blok_C
"""
import argparse
import json
import random
import shutil
from collections import defaultdict
from pathlib import Path

import numpy as np

SPLITS = ("train", "val", "test")

parser = argparse.ArgumentParser()
parser.add_argument("--tiles", type=Path, default=Path("data/tiles"))
parser.add_argument("--labels", type=Path, default=Path("data/labels"))
parser.add_argument("--out", type=Path, default=Path("datasets/durian"))
parser.add_argument("--ratios", type=float, nargs=3, default=(0.7, 0.15, 0.15), metavar=("TRAIN", "VAL", "TEST"))
parser.add_argument("--group", choices=("grid", "raster"), default="grid",
                    help="grid: area = sel grid berukuran --cell; raster: area = satu orthomosaic/blok misi")
parser.add_argument("--cell", type=float, default=100, help="ukuran sel grid dalam satuan CRS (meter untuk UTM)")
parser.add_argument("--test-areas", nargs="*", default=[],
                    help="area yang dipaksa masuk test, mis. kebun sampel cacah lapangan (nama orthomosaic "
                         "atau id sel '<orthomosaic>:<gx>_<gy>')")
parser.add_argument("--no-buffer", action="store_true",
                    help="jangan buang tile yang tumpang tindih dengan tile dari split lain")
parser.add_argument("--seed", type=int, default=0)
args = parser.parse_args()


def read_labels(path):
    boxes = []
    for n, line in enumerate(path.read_text().splitlines(), 1):
        if not line.strip():
            continue
        parts = line.split()
        if len(parts) != 5:
            raise ValueError(f"{path}:{n} bukan format YOLO (kelas xc yc w h): {line!r}")
        boxes.append(parts)
    return len(boxes)


# 1. kumpulkan tile yang sudah dianotasi
tiles = []
for index_file in sorted(args.tiles.glob("*/tiles_index.json")):
    index = json.loads(index_file.read_text())
    raster = index_file.parent.name
    if args.group == "grid" and index["crs"] and index["crs"].upper() in ("EPSG:4326", "OGC:CRS84"):
        print(f"PERINGATAN: {raster} memakai CRS derajat, --cell {args.cell} dibaca dalam derajat")
    min_x = min(t["bounds"][0] for t in index["tiles"])
    max_y = max(t["bounds"][3] for t in index["tiles"])
    for t in index["tiles"]:
        label = args.labels / raster / (Path(t["file"]).stem + ".txt")
        if not label.exists():
            continue
        left, bottom, right, top = t["bounds"]
        if args.group == "raster":
            area = raster
        else:
            gx = int(((left + right) / 2 - min_x) // args.cell)
            gy = int((max_y - (bottom + top) / 2) // args.cell)
            area = f"{raster}:{gx}_{gy}"
        tiles.append({"raster": raster, "area": area, "bounds": t["bounds"],
                      "image": index_file.parent / t["file"], "label": label, "n": read_labels(label)})

if not tiles:
    raise SystemExit(f"Tidak ada tile beranotasi. Cek folder {args.labels}/<orthomosaic>/*.txt")

# 2. bagi area ke split: area dipaksa -> test, sisanya greedy agar jumlah pohon mendekati rasio
area_n = defaultdict(int)
area_tiles = defaultdict(int)
for t in tiles:
    area_n[t["area"]] += t["n"]
    area_tiles[t["area"]] += 1
forced = {a for a in area_n if a in args.test_areas or a.split(":")[0] in args.test_areas}
unknown = set(args.test_areas) - {a for a in area_n} - {a.split(":")[0] for a in area_n}
if unknown:
    print(f"PERINGATAN: --test-areas tidak ditemukan: {sorted(unknown)}")

assign = {a: "test" for a in forced}
total = sum(area_n.values()) or 1
target = dict(zip(SPLITS, args.ratios))
got = {s: sum(area_n[a] for a in forced) if s == "test" else 0 for s in SPLITS}
rest = [a for a in area_n if a not in forced]
random.Random(args.seed).shuffle(rest)
rest.sort(key=lambda a: -area_n[a])  # area besar dulu agar sisa kecil bisa menyeimbangkan
for a in rest:
    s = max(SPLITS, key=lambda s: target[s] - got[s] / total)
    assign[a] = s
    got[s] += area_n[a]
for t in tiles:
    t["split"] = assign[t["area"]]

# 3. buang tile di perbatasan yang tumpang tindih dengan tile dari split lain (mencegah kebocoran)
dropped = 0
if not args.no_buffer:
    by_raster = defaultdict(list)
    for t in tiles:
        by_raster[t["raster"]].append(t)
    for group in by_raster.values():
        b = np.array([t["bounds"] for t in group])
        # prioritas test > val > train: yang dibuang selalu tile dari split berprioritas lebih rendah
        rank = np.array([SPLITS.index(t["split"]) for t in group])
        for i, t in enumerate(group):
            overlap = ((np.minimum(b[i, 2], b[:, 2]) > np.maximum(b[i, 0], b[:, 0])) &
                       (np.minimum(b[i, 3], b[:, 3]) > np.maximum(b[i, 1], b[:, 1])))
            if (overlap & (rank > rank[i])).any():
                t["split"] = None
                dropped += 1

# 4. salin ke datasets/durian/{images,labels}/{split}
for s in SPLITS:
    for kind in ("images", "labels"):
        d = args.out / kind / s
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True)
stats = {s: {"area": 0, "tile": 0, "tile_kosong": 0, "pohon": 0} for s in SPLITS}
for a, s in assign.items():
    stats[s]["area"] += 1
for t in tiles:
    s = t["split"]
    if s is None:
        continue
    shutil.copy2(t["image"], args.out / "images" / s / t["image"].name)
    shutil.copy2(t["label"], args.out / "labels" / s / t["label"].name)
    stats[s]["tile"] += 1
    stats[s]["pohon"] += t["n"]
    stats[s]["tile_kosong"] += t["n"] == 0

report = {
    "group": args.group, "cell": args.cell if args.group == "grid" else None, "seed": args.seed,
    "rasio_target": target, "tile_dibuang_buffer": dropped, "statistik": stats,
    "area": {a: {"split": s, "tile": area_tiles[a], "pohon": area_n[a]} for a, s in sorted(assign.items())},
}
(args.out / "split_report.json").write_text(json.dumps(report, indent=2))

total_kept = sum(v["pohon"] for v in stats.values()) or 1
print(f"{len(tiles)} tile beranotasi, {len(area_n)} area, {dropped} tile perbatasan dibuang")
print(f"{'split':6} {'area':>5} {'tile':>6} {'kosong':>7} {'pohon':>7} {'porsi':>7}")
for s in SPLITS:
    v = stats[s]
    print(f"{s:6} {v['area']:>5} {v['tile']:>6} {v['tile_kosong']:>7} {v['pohon']:>7} {v['pohon'] / total_kept:>7.1%}")
print(f"Laporan: {args.out / 'split_report.json'}")
