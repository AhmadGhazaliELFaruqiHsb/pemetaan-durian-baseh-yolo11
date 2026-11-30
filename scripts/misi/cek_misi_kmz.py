"""Periksa file misi waypoint DJI (KMZ/WPML) sebelum diterbangkan dan buat tabel ringkasannya.

Yang dicek per misi: jumlah waypoint dan foto, kecepatan, mode ketinggian, rentang ketinggian waypoint
(relatif terhadap titik lepas landas), aksi saat sinyal hilang dan saat selesai, titik Start, panjang lintasan,
dan perkiraan waktu terbang. Dari ketinggian waypoint tertinggi dihitung batas "Max Altitude" yang harus
diatur di DJI Fly (dibulatkan ke atas + 10 m cadangan).

Contoh:
    python scripts/cek_misi_kmz.py data/lapangan/misi/*.kmz
"""
import argparse
import csv
import math
import re
import zipfile
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("kmz", type=Path, nargs="+")
parser.add_argument("--out", type=Path, default=None, help="CSV ringkasan (default: <folder>/ringkasan_misi.csv)")
parser.add_argument("--maks-waypoint", type=int, default=0, help="beri peringatan jika waypoint melebihi angka ini")
args = parser.parse_args()


def tag(s, t):
    return re.findall(rf"<wpml:{t}>([^<]*)</wpml:{t}>", s)


def jarak(a, b):
    k = math.cos(math.radians((a[1] + b[1]) / 2))
    return math.hypot((b[0] - a[0]) * k, b[1] - a[1]) * 111_320


rows = []
for path in sorted(args.kmz):
    z = zipfile.ZipFile(path)
    tpl = z.read("wpmz/template.kml").decode("utf-8", "replace")
    w = z.read("wpmz/waylines.wpml").decode("utf-8", "replace")
    pts = [tuple(map(float, m)) for m in re.findall(r"<coordinates>\s*([-\d.]+),([-\d.]+)\s*</coordinates>", w)]
    h = [float(x) for x in tag(w, "executeHeight")]
    sp = sorted({float(x) for x in tag(w, "waypointSpeed")} or {float(x) for x in tag(w, "autoFlightSpeed")})
    panjang = sum(jarak(a, b) for a, b in zip(pts, pts[1:]))
    v = sp[0] if sp else float("nan")
    rows.append({
        "misi": path.stem, "waypoint": len(pts), "foto": len(re.findall(r"<wpml:actionActuatorFunc>takePhoto<", w)),
        "kecepatan_ms": "/".join(f"{s:g}" for s in sp), "mode_tinggi": (tag(w, "executeHeightMode") or ["?"])[0],
        "tinggi_min_m": round(min(h), 1), "tinggi_maks_m": round(max(h), 1), "rentang_m": round(max(h) - min(h), 1),
        "max_altitude_djifly_m": int(math.ceil((max(h) + 10) / 10) * 10),
        "sinyal_hilang": (tag(tpl, "executeRCLostAction") or tag(tpl, "exitOnRCLost") or ["?"])[0],
        "selesai": (tag(tpl, "finishAction") or ["?"])[0],
        "start_lat": round(pts[0][1], 6), "start_lon": round(pts[0][0], 6),
        "panjang_lintasan_km": round(panjang / 1000, 2),
        "perkiraan_menit": round(panjang / v / 60, 1) if v == v and v else None,
    })

out = args.out or args.kmz[0].parent / "ringkasan_misi.csv"
with open(out, "w", newline="", encoding="utf-8") as f:
    wr = csv.DictWriter(f, fieldnames=list(rows[0]))
    wr.writeheader()
    wr.writerows(rows)

print(f"{'misi':16} {'wp':>4} {'foto':>4} {'v':>4} {'tinggi (relatif start)':>22} {'MaxAlt':>6} {'lost':>11} {'selesai':>7} {'menit':>5}")
for r in rows:
    warn = ""
    if args.maks_waypoint and r["waypoint"] > args.maks_waypoint:
        warn = f"  <- waypoint > {args.maks_waypoint}"
    print(f"{r['misi']:16} {r['waypoint']:>4} {r['foto']:>4} {r['kecepatan_ms']:>4} "
          f"{r['tinggi_min_m']:>8}-{r['tinggi_maks_m']:<6} (+{r['rentang_m']:<5}) {r['max_altitude_djifly_m']:>6} "
          f"{r['sinyal_hilang']:>11} {r['selesai']:>7} {r['perkiraan_menit']:>5}{warn}")
    print(f"{'':16} Start: {r['start_lat']}, {r['start_lon']} | mode {r['mode_tinggi']} | lintasan {r['panjang_lintasan_km']} km")
print(f"\nRingkasan: {out}")
