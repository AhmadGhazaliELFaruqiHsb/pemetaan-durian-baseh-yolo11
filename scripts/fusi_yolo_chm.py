"""Fusi deteksi YOLO11 (RGB) dengan puncak pohon dari CHM (ketinggian) untuk penghitungan yang lebih presisi.

Masalah YOLO saja (lihat kelompok capstone sebelumnya: presisi 82,7%): pohon lain ikut terhitung,
satu pohon terhitung dua kali di tepi tile, dan tajuk yang menyatu terhitung satu. Aturan fusi:
  1. puncak CHM di dalam box durian       -> 1 pohon di posisi puncak (lebih dekat ke batang)    [cocok]
  2. box durian berisi >= 2 puncak terpisah -> dipecah menjadi beberapa pohon                    [dipecah]
  3. dua box berbagi satu puncak            -> dihitung 1 (box tanpa puncak sendiri dibuang)      [gabung]
  4. box tanpa puncak, CHM maks < min tinggi -> bukan pohon (semak, pisang, bayangan)              [terlalu_pendek]
  5. box tanpa puncak, CHM cukup tinggi      -> tetap 1 pohon di tengah box                          [tanpa_puncak]
  6. puncak di dalam box 'pohon_lain'        -> bukan durian, tidak dihitung
  7. puncak tinggi tanpa box apa pun         -> kandidat terlewat, disimpan terpisah untuk diperiksa

Masukan:
  box   : <orthomosaic>_tajuk_box.geojson dari detect_to_geojson.py --save-boxes
  puncak: <chm>_puncak.geojson dari puncak_pohon.py
  chm   : CHM GeoTIFF dari chm.py
Keluaran: titik pohon hasil fusi berformat sama dengan detect_to_geojson.py, sehingga bisa langsung
dipakai evaluasi_lapangan.py dan rekap_peta.py.

Contoh:
    python scripts/fusi_yolo_chm.py outputs/blok_A_tajuk_box.geojson \
        data/orthomosaic/blok_A_dsm_chm_puncak.geojson data/orthomosaic/blok_A_dsm_chm.tif
"""
import argparse
import csv
import json
from collections import Counter
from pathlib import Path

import numpy as np
import rasterio
from matplotlib.path import Path as MplPath
from rasterio.warp import transform as reproject_points
from rasterio.windows import from_bounds

parser = argparse.ArgumentParser()
parser.add_argument("box", type=Path, help="GeoJSON poligon box YOLO (detect_to_geojson.py --save-boxes)")
parser.add_argument("puncak", type=Path, help="GeoJSON puncak pohon (puncak_pohon.py)")
parser.add_argument("chm", type=Path, help="CHM GeoTIFF (chm.py)")
parser.add_argument("--kelas-durian", default="durian")
parser.add_argument("--min-conf", type=float, default=0.25)
parser.add_argument("--min-tinggi", type=float, default=5.0, help="tinggi minimum pohon durian (m)")
parser.add_argument("--jarak-pecah", type=float, default=4.0,
                    help="dua puncak dalam satu box dipecah jika berjarak >= nilai ini (m)")
parser.add_argument("--hitung-kandidat", action="store_true", help="ikut hitung puncak tanpa box (tidak disarankan)")
parser.add_argument("--out", type=Path, default=Path("outputs"))
args = parser.parse_args()

with rasterio.open(args.chm) as chm_src:
    crs = chm_src.crs
    chm_tf = chm_src.transform

# puncak dalam CRS CHM
pk = json.loads(args.puncak.read_text())["features"]
pk_xy = np.array([[f["properties"]["x"], f["properties"]["y"]] for f in pk]) if pk else np.zeros((0, 2))
pk_h = np.array([f["properties"]["tinggi_m"] for f in pk])
pk_d = np.array([f["properties"].get("diameter_tajuk_chm_m") or np.nan for f in pk])

# box YOLO -> poligon dalam CRS CHM
boxes = []
for f in json.loads(args.box.read_text())["features"]:
    if f["geometry"]["type"] != "Polygon":
        continue
    p = f["properties"]
    if (p.get("confidence") or 0) < args.min_conf:
        continue
    ring = np.array(f["geometry"]["coordinates"][0])
    x, y = reproject_points("EPSG:4326", crs, list(ring[:, 0]), list(ring[:, 1]))
    poly = np.column_stack([x, y])
    boxes.append({"kelas": p.get("kelas", args.kelas_durian), "conf": p.get("confidence") or 0, "poly": poly,
                  "center": poly[:-1].mean(axis=0), "path": MplPath(poly)})
durian = [b for b in boxes if b["kelas"] == args.kelas_durian]
other = [b for b in boxes if b["kelas"] != args.kelas_durian]
print(f"Box YOLO: {len(durian)} durian, {len(other)} kelas lain | puncak CHM: {len(pk_xy)}")

# setiap puncak diberikan ke box durian yang memuatnya dengan pusat terdekat
inside = np.array([b["path"].contains_points(pk_xy) for b in durian]).reshape(len(durian), len(pk_xy))
owner = np.full(len(pk_xy), -1)
for j in np.where(inside.any(axis=0))[0]:
    cands = np.where(inside[:, j])[0]
    dist = [np.hypot(*(durian[i]["center"] - pk_xy[j])) for i in cands]
    owner[j] = cands[int(np.argmin(dist))]


def chm_max(poly):
    x0, y0 = poly.min(axis=0)
    x1, y1 = poly.max(axis=0)
    with rasterio.open(args.chm) as src:
        win = from_bounds(x0, y0, x1, y1, src.transform).round_offsets().round_lengths()
        a = src.read(1, window=win, boundless=True, fill_value=np.nan)
    return float(np.nanmax(a)) if np.isfinite(a).any() else 0.0


trees, log = [], Counter()
for i, b in enumerate(durian):
    mine = np.where(owner == i)[0]
    if len(mine) == 0:
        if inside[i].any():
            log["gabung"] += 1  # puncaknya milik box lain -> deteksi ganda
            continue
        hmax = chm_max(b["poly"])
        if hmax < args.min_tinggi:
            log["terlalu_pendek"] += 1
            continue
        w = np.ptp(b["poly"][:, 0])
        trees.append({"xy": b["center"], "conf": b["conf"], "keputusan": "tanpa_puncak", "tinggi_m": hmax,
                      "diam": (w + np.ptp(b["poly"][:, 1])) / 2})
        log["tanpa_puncak"] += 1
        continue
    # kelompokkan puncak yang terlalu dekat (cabang pada tajuk yang sama), ambil yang tertinggi
    mine = mine[np.argsort(-pk_h[mine])]
    groups = []
    for j in mine:
        if all(np.hypot(*(pk_xy[j] - pk_xy[g])) >= args.jarak_pecah for g in groups):
            groups.append(j)
    status = "dipecah" if len(groups) > 1 else "cocok"
    log[status] += len(groups)
    for j in groups:
        trees.append({"xy": pk_xy[j], "conf": b["conf"], "keputusan": status, "tinggi_m": float(pk_h[j]),
                      "diam": float(pk_d[j]) if np.isfinite(pk_d[j]) else None})

# puncak tanpa box durian: pohon lain atau kandidat terlewat
free = np.where(owner == -1)[0]
in_other = np.zeros(len(pk_xy), bool)
for b in other:
    in_other |= b["path"].contains_points(pk_xy)
kandidat = [j for j in free if not in_other[j] and pk_h[j] >= args.min_tinggi]
log["puncak_pohon_lain"] = int(in_other[free].sum())
if args.hitung_kandidat:
    for j in kandidat:
        trees.append({"xy": pk_xy[j], "conf": 0.0, "keputusan": "kandidat", "tinggi_m": float(pk_h[j]),
                      "diam": float(pk_d[j]) if np.isfinite(pk_d[j]) else None})


def to_features(items):
    if not items:
        return []
    xy = np.array([t["xy"] for t in items])
    lon, lat = reproject_points(crs, "EPSG:4326", list(xy[:, 0]), list(xy[:, 1]))
    feats = []
    for k, t in enumerate(items):
        props = {"id": k + 1, "kelas": args.kelas_durian, "confidence": round(float(t["conf"]), 3),
                 "keputusan": t["keputusan"], "tinggi_m": round(t["tinggi_m"], 2),
                 "diameter_tajuk_m": round(t["diam"], 2) if t.get("diam") else None,
                 "x": round(float(t["xy"][0]), 3), "y": round(float(t["xy"][1]), 3)}
        feats.append({"type": "Feature", "properties": props,
                      "geometry": {"type": "Point", "coordinates": [round(lon[k], 8), round(lat[k], 8)]}})
    return feats


args.out.mkdir(parents=True, exist_ok=True)
stem = args.box.stem.replace("_tajuk_box", "")
meta = {"metode": "fusi YOLO11 + CHM", "box": str(args.box), "chm": str(args.chm), "crs_xy": crs.to_string()}
feats = to_features(trees)
(args.out / f"{stem}_pohon_fusi.geojson").write_text(
    json.dumps({"type": "FeatureCollection", "metadata": meta, "features": feats}))
kand_items = [{"xy": pk_xy[j], "conf": 0.0, "keputusan": "kandidat", "tinggi_m": float(pk_h[j]),
               "diam": float(pk_d[j]) if np.isfinite(pk_d[j]) else None} for j in kandidat]
(args.out / f"{stem}_kandidat_terlewat.geojson").write_text(
    json.dumps({"type": "FeatureCollection", "metadata": meta, "features": to_features(kand_items)}))
if feats:
    with open(args.out / f"{stem}_pohon_fusi.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(feats[0]["properties"]) + ["lon", "lat"])
        w.writeheader()
        for ft in feats:
            w.writerow({**ft["properties"], "lon": ft["geometry"]["coordinates"][0],
                        "lat": ft["geometry"]["coordinates"][1]})

print(f"\n=== Hasil fusi ===")
print(f"YOLO saja  : {len(durian)} box durian")
print(f"Fusi       : {len(trees)} pohon")
for k, label in [("cocok", "cocok dengan puncak CHM"), ("dipecah", "hasil pemecahan tajuk menyatu"),
                 ("tanpa_puncak", "box tanpa puncak (CHM cukup tinggi)"), ("gabung", "box ganda digabung"),
                 ("terlalu_pendek", "box dibuang: terlalu pendek"),
                 ("puncak_pohon_lain", "puncak di box pohon_lain (tidak dihitung)")]:
    if log[k]:
        print(f"  {label:40s}: {log[k]}")
print(f"  {'kandidat terlewat (perlu dicek)':40s}: {len(kandidat)}"
      + (" -> ikut dihitung" if args.hitung_kandidat else ""))
print(f"Keluaran: {args.out / (stem + '_pohon_fusi.geojson')}, {args.out / (stem + '_kandidat_terlewat.geojson')}")
