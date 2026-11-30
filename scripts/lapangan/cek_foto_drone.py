"""Cek kualitas foto drone di lapangan (dijalankan setiap malam, checklist_terbang.md bagian D).

Yang dicek per foto: GPS, tinggi terbang, sudut gimbal (harus tegak lurus = -90 derajat), blur.
Yang dicek per penerbangan: overlap depan antarfoto berurutan dan cakupan (berapa foto menutupi tiap titik).
Keluaran (outputs/cek_foto/<nama folder>/):
    *_foto.csv        ringkasan per foto
    *_jejak_foto.kml  jejak foto untuk Google Earth (lihat area yang bolong)
    *_jejak_foto.geojson  jejak foto untuk QGIS
    *_cakupan.png     peta jumlah foto yang menutupi tiap titik

Contoh:
    python scripts/cek_foto_drone.py data/raw/20261106/blok_A
"""
import argparse
import csv
import json
import math
import sys
from datetime import datetime
from pathlib import Path

import matplotlib
import numpy as np
from rasterio.warp import transform as reproject_points

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from photo_meta import corners, footprint_size, read_photo  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

parser = argparse.ArgumentParser()
parser.add_argument("folder", type=Path, help="folder berisi foto JPG dari drone")
parser.add_argument("--out", type=Path, default=Path("outputs/cek_foto"))
parser.add_argument("--max-alt", type=float, default=120, help="batas tinggi terbang (m), PM 63/2021")
parser.add_argument("--pitch-tol", type=float, default=5, help="toleransi gimbal dari -90 derajat")
parser.add_argument("--min-overlap", type=float, default=0.70, help="overlap depan minimum")
parser.add_argument("--min-cover", type=int, default=5, help="minimal jumlah foto yang menutupi satu titik")
parser.add_argument("--blur-ratio", type=float, default=0.5,
                    help="foto dianggap blur jika ketajamannya < rasio ini x median penerbangan")
parser.add_argument("--flight-gap", type=float, default=60, help="jeda (detik) yang memisahkan dua penerbangan")
args = parser.parse_args()


def write_kml(path, photos, crs):
    colors = ["ff0000ff", "ff00ff00", "ffff0000", "ff00ffff", "ffff00ff", "ffffff00"]
    parts = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<kml xmlns="http://www.opengis.net/kml/2.2"><Document>',
             f"<name>{path.stem}</name>"]
    for i, c in enumerate(colors):
        parts.append(f'<Style id="f{i}"><LineStyle><color>{c}</color><width>1</width></LineStyle>'
                     f'<PolyStyle><color>22{c[2:]}</color></PolyStyle>'  # warna KML: aabbggrr
                     f'<IconStyle><scale>0.4</scale></IconStyle></Style>')
    for p in photos:
        style = f"f{p['flight'] % len(colors)}"
        desc = f"Penerbangan {p['flight'] + 1}, tinggi {p.get('alt', 0):.0f} m, gimbal {p.get('pitch', 0):.0f}"
        if p["warn"]:
            desc += " | " + "; ".join(p["warn"])
        parts.append(f"<Placemark><name>{p['file']}</name><description>{desc}</description>"
                     f"<styleUrl>#{style}</styleUrl><Point><coordinates>{p['lon']},{p['lat']},0</coordinates>"
                     "</Point></Placemark>")
        if "poly_ll" in p:
            ring = " ".join(f"{lon},{lat},0" for lon, lat in p["poly_ll"])
            parts.append(f"<Placemark><name>{p['file']}</name><styleUrl>#{style}</styleUrl><Polygon>"
                         f"<outerBoundaryIs><LinearRing><coordinates>{ring}</coordinates></LinearRing>"
                         "</outerBoundaryIs></Polygon></Placemark>")
    parts.append("</Document></kml>")
    path.write_text("\n".join(parts), encoding="utf-8")


# "._*" = file metadata macOS (AppleDouble), bukan foto
files = sorted(f for f in args.folder.rglob("*") if f.suffix.lower() in (".jpg", ".jpeg") and not f.name.startswith("._"))
if not files:
    raise SystemExit(f"Tidak ada foto JPG di {args.folder}")
print(f"Membaca {len(files)} foto ...")
photos = [read_photo(f) for f in files]
photos.sort(key=lambda p: (p["time"] or datetime.min, p["file"]))

# 1. cek per foto
no_gps = [p for p in photos if "lat" not in p]
geo = [p for p in photos if "lat" in p]
for p in photos:
    p["warn"] = []
    if "lat" not in p:
        p["warn"].append("tanpa GPS")
    # foto tanpa sudut gimbal (mis. frame dari video_ke_frame_geotag.py) dilaporkan sekali di ringkasan
    if "pitch" in p and abs(p["pitch"] + 90) > args.pitch_tol:
        p["warn"].append(f"kamera miring (gimbal {p['pitch']:.0f})")
    if p.get("alt") is not None and p["alt"] > args.max_alt:
        p["warn"].append(f"tinggi {p['alt']:.0f} m > {args.max_alt:.0f} m")

# 2. pisahkan penerbangan berdasarkan jeda waktu
flight = 0
for prev, p in zip([None] + photos[:-1], photos):
    if prev and prev["time"] and p["time"] and (p["time"] - prev["time"]).total_seconds() > args.flight_gap:
        flight += 1
    p["flight"] = flight
n_flights = flight + 1

# blur: dibandingkan dengan median ketajaman penerbangan yang sama (pemandangan berbeda-beda antarblok)
for f in range(n_flights):
    group = [p for p in photos if p["flight"] == f and p["sharpness"] is not None]
    if group:
        med = np.median([p["sharpness"] for p in group])
        for p in group:
            p["sharp_rel"] = p["sharpness"] / med
            if p["sharp_rel"] < args.blur_ratio:
                p["warn"].append(f"kemungkinan blur ({p['sharp_rel']:.0%} dari median)")

# 3. koordinat UTM, jejak foto, overlap depan
if geo:
    lon0 = np.mean([p["lon"] for p in geo])
    lat0 = np.mean([p["lat"] for p in geo])
    utm = f"EPSG:{32600 + int((lon0 + 180) // 6) + 1 if lat0 >= 0 else 32700 + int((lon0 + 180) // 6) + 1}"
    xs, ys = reproject_points("EPSG:4326", utm, [p["lon"] for p in geo], [p["lat"] for p in geo])
    for p, x, y in zip(geo, xs, ys):
        p["x"], p["y"] = x, y
        size = footprint_size(p)
        if size:
            p["fw"], p["fh"] = size
            p["gsd_cm"] = p["fw"] / p["width"] * 100
            c = corners(p)
            lon, lat = reproject_points(utm, "EPSG:4326", list(c[:, 0]) + [c[0, 0]], list(c[:, 1]) + [c[0, 1]])
            p["poly_utm"] = c
            p["poly_ll"] = list(zip(lon, lat))
    for prev, p in zip(geo[:-1], geo[1:]):
        if prev["flight"] != p["flight"] or "fw" not in p:
            continue
        # foto pertama di jalur baru (drone berbalik arah) bukan pasangan overlap depan
        turn = abs((p.get("yaw", 0.0) - prev.get("yaw", 0.0) + 180) % 360 - 180)
        if turn > 45:
            continue
        # perpindahan antarfoto diproyeksikan ke sumbu foto -> porsi luas yang tumpang tindih
        yaw = math.radians(p.get("yaw", 0.0))
        dx, dy = p["x"] - prev["x"], p["y"] - prev["y"]
        across = abs(dx * math.cos(yaw) - dy * math.sin(yaw))
        along = abs(dx * math.sin(yaw) + dy * math.cos(yaw))
        p["overlap"] = max(0, 1 - across / p["fw"]) * max(0, 1 - along / p["fh"])

# 4. cakupan: jumlah foto yang menutupi tiap sel grid
cover = None
with_fp = [p for p in geo if "poly_utm" in p]
if with_fp:
    allc = np.concatenate([p["poly_utm"] for p in with_fp])
    (x0, y0), (x1, y1) = allc.min(axis=0), allc.max(axis=0)
    cell = max(1.0, min(p["fw"] for p in with_fp) / 40)
    gx, gy = np.meshgrid(np.arange(x0, x1, cell) + cell / 2, np.arange(y1, y0, -cell) - cell / 2)
    cover = np.zeros(gx.shape, np.int32)
    for p in with_fp:
        yaw = math.radians(p.get("yaw", 0.0))
        dx, dy = gx - p["x"], gy - p["y"]
        u = dx * math.cos(yaw) - dy * math.sin(yaw)
        v = dx * math.sin(yaw) + dy * math.cos(yaw)
        cover += (np.abs(u) <= p["fw"] / 2) & (np.abs(v) <= p["fh"] / 2)

# 5. keluaran
out = args.out / args.folder.name
out.mkdir(parents=True, exist_ok=True)
stem = args.folder.name
fields = ["file", "flight", "time", "lat", "lon", "alt", "pitch", "yaw", "gsd_cm", "overlap", "sharp_rel",
          "shutter", "iso", "model", "warn"]
with open(out / f"{stem}_foto.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
    w.writeheader()
    for p in photos:
        row = dict(p, flight=p["flight"] + 1, warn="; ".join(p["warn"]))
        for k in ("lat", "lon"):
            if k in row:
                row[k] = f"{row[k]:.7f}"
        for k, nd in (("alt", 1), ("pitch", 1), ("yaw", 1), ("gsd_cm", 2), ("overlap", 2), ("sharp_rel", 2)):
            if row.get(k) is not None:
                row[k] = round(row[k], nd)
        w.writerow(row)

if geo:
    feats = []
    for p in geo:
        props = {"file": p["file"], "penerbangan": p["flight"] + 1, "tinggi_m": p.get("alt"),
                 "gimbal": p.get("pitch"), "peringatan": "; ".join(p["warn"])}
        if "poly_ll" in p:
            feats.append({"type": "Feature", "properties": props,
                          "geometry": {"type": "Polygon", "coordinates": [[list(c) for c in p["poly_ll"]]]}})
        feats.append({"type": "Feature", "properties": props,
                      "geometry": {"type": "Point", "coordinates": [p["lon"], p["lat"]]}})
    (out / f"{stem}_jejak_foto.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": feats}))
    write_kml(out / f"{stem}_jejak_foto.kml", geo, utm)

if cover is not None:
    fig, ax = plt.subplots(figsize=(8, 8 * cover.shape[0] / max(cover.shape[1], 1) + 0.8))
    shown = np.ma.masked_equal(cover, 0)
    im = ax.imshow(shown, extent=(x0, x1, y0, y1), cmap="RdYlGn", vmin=0, vmax=max(2 * args.min_cover, 1))
    ax.contour(gx, gy, cover, levels=[args.min_cover - 0.5], colors="k", linewidths=0.8)
    ax.plot([p["x"] for p in geo], [p["y"] for p in geo], "k.", ms=2)
    fig.colorbar(im, ax=ax, label="jumlah foto yang menutupi")
    ax.set_title(f"{stem}: cakupan foto (garis hitam = {args.min_cover} foto)")
    ax.set_xlabel(f"Easting ({utm})")
    ax.set_ylabel("Northing")
    ax.ticklabel_format(useOffset=False, style="plain")
    fig.tight_layout()
    fig.savefig(out / f"{stem}_cakupan.png", dpi=120)
    plt.close(fig)

# 6. ringkasan di layar
print(f"\n=== Ringkasan {args.folder} ===")
print(f"Foto            : {len(photos)} ({len(no_gps)} tanpa GPS), {n_flights} penerbangan")
times = [p["time"] for p in photos if p["time"]]
if times:
    print(f"Waktu           : {min(times):%Y-%m-%d %H:%M} - {max(times):%H:%M}")
models = sorted({p["model"] for p in photos if p["model"]})
print(f"Kamera          : {', '.join(models) or '-'}")


def stat(key, fmt):
    vals = [p[key] for p in photos if p.get(key) is not None]
    return (f"min {fmt.format(min(vals))}, median {fmt.format(np.median(vals))}, maks {fmt.format(max(vals))}"
            if vals else "tidak ada data")


print(f"Tinggi relatif  : {stat('alt', '{:.0f} m')}  (dari titik lepas landas)")
print(f"Gimbal          : {stat('pitch', '{:.0f}')}  (target -90)")
no_pitch = sum("pitch" not in p for p in photos)
if no_pitch:
    print(f"                  {no_pitch} foto tanpa sudut gimbal (frame video DJI memang tidak menyimpannya): "
          "pastikan manual kamera tegak lurus")
print(f"GSD perkiraan   : {stat('gsd_cm', '{:.2f} cm')}")
print(f"Overlap depan   : {stat('overlap', '{:.0%}')}  (target >= {args.min_overlap:.0%})")
if cover is not None:
    inside = cover[cover > 0]
    print(f"Cakupan         : median {int(np.median(inside))} foto/titik, "
          f"{(inside < args.min_cover).mean():.0%} area tertutup < {args.min_cover} foto (wajar di tepi)")

low = [p for p in photos if p.get("overlap") is not None and p["overlap"] < args.min_overlap]
warned = [p for p in photos if p["warn"]]
print(f"\nPeringatan      : {len(warned)} foto bermasalah, {len(low)} pasangan foto overlap < {args.min_overlap:.0%}")
for p in warned[:15]:
    print(f"  {p['file']}: {'; '.join(p['warn'])}")
if len(warned) > 15:
    print(f"  ... dan {len(warned) - 15} lainnya (lihat CSV)")
print("\nCatatan: tinggi di metadata DJI dihitung dari titik lepas landas, bukan dari tanah. Di lereng,"
      "\njarak ke tanah bisa berbeda; bandingkan dengan profil elevasi blok.")
print(f"Keluaran        : {out}")
