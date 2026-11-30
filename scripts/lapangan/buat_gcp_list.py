"""Siapkan gcp_list.txt untuk WebODM dari formulir lapangan (sheet GCP) dan foto drone satu blok.

Keluaran (data/lapangan/gcp/):
  <blok>_gcp_list_PERKIRAAN.txt  format gcp_list WebODM; posisi piksel (im_x im_y) masih PERKIRAAN dari GPS
                                  foto, sehingga bisa meleset puluhan sampai ratusan piksel
  <blok>_gcp_foto.csv            daftar foto yang memuat setiap GCP (untuk dicek satu per satu)
  <blok>_gcp_pratinjau/          potongan foto di sekitar perkiraan posisi marka (untuk menemukan marka cepat)

Langkah berikutnya (WAJIB): buka setiap foto, cari tengah marka di sekitar posisi perkiraan, perbaiki
im_x im_y, hapus baris foto yang markanya tidak terlihat, lalu simpan sebagai gcp_list.txt dan unggah
bersama foto ke WebODM. GCP Interface WebODM juga bisa memuat file ini untuk dikoreksi dengan klik.
Titik bertipe CP diberi label CHK-<id> sehingga hanya menjadi titik cek, bukan pengikat georeferensi.

Contoh:
    python scripts/buat_gcp_list.py data/raw/20261106/blok_A --blok blok_A
"""
import argparse
import csv
import sys
from pathlib import Path

import cv2
from openpyxl import load_workbook
from rasterio.warp import transform as reproject_points

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from photo_meta import footprint_size, ground_to_pixel, read_photo  # noqa: E402

parser = argparse.ArgumentParser()
parser.add_argument("foto", type=Path, help="folder foto drone satu blok")
parser.add_argument("--blok", default=None, help="hanya GCP dengan kolom blok ini (default: semua)")
parser.add_argument("--formulir", type=Path, default=Path("data/lapangan/formulir_lapangan.xlsx"))
parser.add_argument("--crs", default=None, help="CRS keluaran, default zona UTM otomatis (Baseh: EPSG:32749)")
parser.add_argument("--margin", type=float, default=0.05, help="abaikan foto yang posisi markanya terlalu di tepi")
parser.add_argument("--max-foto", type=int, default=8, help="maksimum foto per GCP (yang paling dekat ke tengah)")
parser.add_argument("--out", type=Path, default=Path("data/lapangan/gcp"))
args = parser.parse_args()

# 1. GCP dari formulir (baris contoh abu-abu dilewati)
ws = load_workbook(args.formulir)["GCP"]
header = [c.value for c in ws[1]]
gcps = []
for r in ws.iter_rows(min_row=2):
    if r[0].font and r[0].font.i and r[0].font.color is not None and r[0].font.color.rgb == "00808080":
        continue
    row = dict(zip(header, (c.value for c in r)))
    if row.get("lat") in (None, "") or (args.blok and str(row.get("blok")) != args.blok):
        continue
    label = f"CHK-{row['id']}" if str(row.get("tipe") or "").upper() == "CP" else str(row["id"])
    gcps.append({"label": label, "lat": float(row["lat"]), "lon": float(row["lon"]),
                 "z": float(row.get("elevasi_m") or 0.0)})  # WebODM: hindari NaN, pakai 0.0
if not gcps:
    raise SystemExit("Tidak ada GCP di formulir" + (f" untuk blok {args.blok}" if args.blok else ""))

lon0 = sum(g["lon"] for g in gcps) / len(gcps)
lat0 = sum(g["lat"] for g in gcps) / len(gcps)
crs = args.crs or f"EPSG:{(32600 if lat0 >= 0 else 32700) + int((lon0 + 180) // 6) + 1}"
gx, gy = reproject_points("EPSG:4326", crs, [g["lon"] for g in gcps], [g["lat"] for g in gcps])
for g, x, y in zip(gcps, gx, gy):
    g["x"], g["y"] = x, y

# 2. foto dan jejaknya
photos = []
for f in sorted(p for p in args.foto.rglob("*") if p.suffix.lower() in (".jpg", ".jpeg") and not p.name.startswith("._")):
    p = read_photo(f, sharpness=False)
    size = footprint_size(p)
    if "lat" in p and size:
        p["fw"], p["fh"] = size
        (p["x"],), (p["y"],) = reproject_points("EPSG:4326", crs, [p["lon"]], [p["lat"]])
        photos.append(p)
print(f"{len(gcps)} GCP/CP dari formulir, {len(photos)} foto bergeotag di {args.foto} ({crs})")

# 3. foto yang memuat setiap GCP + perkiraan piksel
args.out.mkdir(parents=True, exist_ok=True)
stem = args.blok or args.foto.name
prev_dir = args.out / f"{stem}_gcp_pratinjau"
prev_dir.mkdir(exist_ok=True)
lines, rows = [crs], []
for g in gcps:
    hits = []
    for p in photos:
        col, row = ground_to_pixel(p, g["x"], g["y"])
        mx, my = args.margin * p["width"], args.margin * p["height"]
        if mx <= col <= p["width"] - mx and my <= row <= p["height"] - my:
            off = abs(col / p["width"] - 0.5) + abs(row / p["height"] - 0.5)
            hits.append((off, p, col, row))
    hits = sorted(hits, key=lambda h: h[0])[:args.max_foto]
    status = "OK" if len(hits) >= 3 else "KURANG (< 3 foto)"
    print(f"  {g['label']:10s}: {len(hits)} foto {status}")
    for _, p, col, row in hits:
        lines.append(f"{g['x']:.3f} {g['y']:.3f} {g['z']:.3f} {col:.0f} {row:.0f} {p['file'].replace(' ', '%20')} "
                     f"{g['label']}")
        rows.append({"label": g["label"], "foto": p["file"], "im_x_perkiraan": round(col), "im_y_perkiraan": round(row)})
        # potongan 600 px di sekitar perkiraan posisi marka, dengan tanda silang
        img = cv2.imread(str(p["path"]))
        if img is not None:
            c, r_ = int(col), int(row)
            x0, y0 = max(0, c - 300), max(0, r_ - 300)
            crop = img[y0:r_ + 300, x0:c + 300].copy()
            cv2.drawMarker(crop, (c - x0, r_ - y0), (0, 0, 255), cv2.MARKER_CROSS, 40, 2)
            cv2.imwrite(str(prev_dir / f"{g['label']}_{p['path'].stem}.jpg"), crop)

(args.out / f"{stem}_gcp_list_PERKIRAAN.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
with open(args.out / f"{stem}_gcp_foto.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=["label", "foto", "im_x_perkiraan", "im_y_perkiraan"])
    w.writeheader()
    w.writerows(rows)
print(f"\nKeluaran: {args.out / (stem + '_gcp_list_PERKIRAAN.txt')} (+ CSV dan pratinjau)")
print("PENTING: perbaiki im_x im_y ke tengah marka yang sebenarnya sebelum disimpan sebagai gcp_list.txt.")
