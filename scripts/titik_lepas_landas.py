"""Pilih titik lepas landas yang realistis per blok dan sesuaikan file misi KMZ (DJI WPML) terhadapnya.

Perencana misi (AerialNav) menganggap drone lepas landas di waypoint pertama (sudut blok) dan menghitung
ketinggian waypoint relatif terhadap titik itu (executeHeightMode = relativeToStartPoint). Di lapangan pilot
lepas landas di tempat yang bisa dijangkau. Skrip ini:
  1. memilih titik lepas landas di jalan/gang OpenStreetMap yang paling dekat ke tengah blok
     (jalan kendaraan diutamakan daripada jalan setapak),
  2. menggeser semua ketinggian waypoint sebesar (tanah Start lama - tanah titik lepas landas baru) menurut DEM,
     sehingga jarak ke tanah tetap sama (±90 m),
  3. membalik urutan jalur bila titik lepas landas lebih dekat ke ujung terakhir,
  4. memeriksa jarak terjauh pilot-drone (VLOS) dan waypoint yang terlalu dekat dengan titik lepas landas vertikal.

Keluaran:
  <out>/Baseh_Blok_XX.kmz          misi yang sudah disesuaikan
  <out>/asli_AerialNav/*.kmz       file asli dari AerialNav (tidak diubah)
  <out>/titik_lepas_landas.csv     koordinat, link Google Maps, Max Altitude DJI Fly, peringatan
  <out>/titik_lepas_landas.kml     semua titik lepas landas + blok (buka di Google Earth / Maps)

Contoh:
    python scripts/titik_lepas_landas.py "C:/Users/ahmad/Downloads/Misi AerialNav Baseh"
"""
import argparse
import csv
import json
import math
import re
import shutil
import time
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import rasterio
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

from utm_lite import from_utm, to_utm

parser = argparse.ArgumentParser()
parser.add_argument("folder", type=Path, help="folder berisi Baseh_Blok_XX.kmz dari AerialNav")
parser.add_argument("--blok-dir", type=Path, default=Path("data/lapangan/blok"))
parser.add_argument("--dem", type=Path, default=Path("data/lapangan/blok/dem_srtm_baseh.tif"))
parser.add_argument("--batas", type=Path, default=Path("data/lapangan/batas_desa_baseh.kml"))
parser.add_argument("--radius", type=float, default=150, help="cari jalan sampai sejauh ini di luar blok (m)")
parser.add_argument("--vlos", type=float, default=500, help="peringatan jika waypoint terjauh > nilai ini (m)")
parser.add_argument("--min-tinggi", type=float, default=20, help="waypoint terendah minimal setinggi ini di atas titik lepas landas (m)")
parser.add_argument("--out", type=Path, default=None, help="default: folder yang sama")
args = parser.parse_args()
out = args.out or args.folder

JALAN_UTAMA = {"primary", "secondary", "tertiary", "unclassified", "residential", "living_street", "service", "track", "road"}
PENALTI_SETAPAK = 150  # m: jalan setapak dipilih hanya jika jauh lebih dekat ke tengah blok


def kml_polygons(path):
    text = Path(path).read_text(encoding="utf-8", errors="ignore")
    return [[tuple(map(float, c.split(",")[:2])) for c in m.split()]
            for m in re.findall(r"<outerBoundaryIs>.*?<coordinates>(.*?)</coordinates>", text, re.S)]


# zona UTM dari batas desa
ring = kml_polygons(args.batas)[0]
_, _, ZONE, SOUTH = to_utm([p[0] for p in ring], [p[1] for p in ring])


def utm(lons, lats):
    x, y, _, _ = to_utm(lons, lats, ZONE, SOUTH)
    return np.atleast_1d(x), np.atleast_1d(y)


def lonlat(xs, ys):
    lo, la = from_utm(xs, ys, ZONE, SOUTH)
    return np.atleast_1d(lo), np.atleast_1d(la)


# DEM (WGS84) dengan interpolasi bilinear
with rasterio.open(args.dem) as src:
    dem = src.read(1).astype(float)
    inv = ~src.transform


def elev(lons, lats):
    col, row = inv * (np.asarray(lons, float), np.asarray(lats, float))
    c0, r0 = np.floor(col - 0.5).astype(int), np.floor(row - 0.5).astype(int)
    fc, fr = col - 0.5 - c0, row - 0.5 - r0
    c0 = np.clip(c0, 0, dem.shape[1] - 2)
    r0 = np.clip(r0, 0, dem.shape[0] - 2)
    return (dem[r0, c0] * (1 - fc) * (1 - fr) + dem[r0, c0 + 1] * fc * (1 - fr)
            + dem[r0 + 1, c0] * (1 - fc) * fr + dem[r0 + 1, c0 + 1] * fc * fr)


# jalan OSM (Overpass), disimpan sebagai cache
cache = args.blok_dir / "_osm_jalan.json"
if cache.exists():
    osm = json.loads(cache.read_text(encoding="utf-8"))
else:
    lo = [p[0] for p in ring]
    la = [p[1] for p in ring]
    bbox = f"{min(la) - 0.004},{min(lo) - 0.004},{max(la) + 0.004},{max(lo) + 0.004}"
    q = f'[out:json][timeout:60];way["highway"]({bbox});out geom;'
    req = urllib.request.Request("https://overpass-api.de/api/interpreter",
                                 data=urllib.parse.urlencode({"data": q}).encode(),
                                 headers={"User-Agent": "TA-durian-baseh/1.0"})
    with urllib.request.urlopen(req, timeout=90) as r:
        osm = json.load(r)
    cache.write_text(json.dumps(osm), encoding="utf-8")
jalan = []
for w in osm.get("elements", []):
    geom = w.get("geometry") or []
    if len(geom) < 2:
        continue
    x, y = utm([g["lon"] for g in geom], [g["lat"] for g in geom])
    jalan.append((w.get("tags", {}).get("highway", "?"), w.get("tags", {}).get("name", ""), LineString(zip(x, y))))
print(f"Jalan OSM: {len(jalan)} ruas")


def kandidat(area, wx, wy, h, z0):
    """Titik di jalan (tiap 10 m) di dalam area.
    Skor = jarak ke waypoint terjauh (VLOS) + penalti jalan setapak + penalti sangat besar bila waypoint terendah kurang dari
    --min-tinggi di atas titik lepas landas (jalan di punggung bukit lebih tinggi dari dasar blok)."""
    pts = []
    for jenis, nama, line in jalan:
        seg = line.intersection(area)
        if seg.is_empty:
            continue
        parts = [seg] if seg.geom_type == "LineString" else [g for g in getattr(seg, "geoms", []) if g.geom_type == "LineString"]
        for p in parts:
            pts += [(p.interpolate(d), jenis, nama) for d in np.arange(0, p.length + 1e-6, 10)]
    if not pts:
        return None
    px = np.array([p[0].x for p in pts])
    py = np.array([p[0].y for p in pts])
    zt = elev(*lonlat(px, py))
    hmin = h.min() + (z0 - zt)
    dmax = np.sqrt(((px[:, None] - wx[None]) ** 2 + (py[:, None] - wy[None]) ** 2).max(axis=1))
    skor = (dmax + np.array([0 if p[1] in JALAN_UTAMA else PENALTI_SETAPAK for p in pts])
            + np.where(hmin < args.min_tinggi, 1e5 + 100 * (args.min_tinggi - hmin), 0))
    i = int(np.argmin(skor))
    return skor[i], pts[i][0], pts[i][1], pts[i][2]


def set_tag(block, tag, value):
    return re.sub(rf"(<wpml:{tag}>)[^<]*(</wpml:{tag}>)", lambda m: f"{m.group(1)}{value}{m.group(2)}", block, count=1)


asli = out / "asli_AerialNav"
asli.mkdir(parents=True, exist_ok=True)
rows, kml_pts = [], []
for kmz in sorted(args.folder.glob("Baseh_Blok_*.kmz")):
    n = int(re.search(r"(\d+)", kmz.stem).group(1))
    if not (asli / kmz.name).exists():
        shutil.copy2(kmz, asli / kmz.name)  # simpan versi asli sekali saja
    src_kmz = asli / kmz.name
    z = zipfile.ZipFile(src_kmz)
    files = {name: z.read(name) for name in z.namelist()}
    w = files["wpmz/waylines.wpml"].decode("utf-8")
    head, tail = w[:w.index("<Placemark>")], w[w.rindex("</Placemark>") + len("</Placemark>"):]
    pms = re.findall(r"<Placemark>.*?</Placemark>", w, re.S)
    wp = np.array([[float(v) for v in re.search(r"<coordinates>\s*([-\d.]+),([-\d.]+)", p).groups()] for p in pms])
    h = np.array([float(re.search(r"<wpml:executeHeight>([^<]+)<", p).group(1)) for p in pms])

    blok = unary_union([Polygon(zip(*utm([q[0] for q in r], [q[1] for q in r]))).buffer(0)
                        for r in kml_polygons(args.blok_dir / f"blok_{n:02d}.kml")])
    pusat = blok.centroid
    wx, wy = utm(wp[:, 0], wp[:, 1])
    z0 = float(elev([wp[0, 0]], [wp[0, 1]])[0])
    catatan = []
    best = kandidat(blok.buffer(args.radius), wx, wy, h, z0)
    jauh = kandidat(blok.buffer(args.radius * 4), wx, wy, h, z0)  # cadangan: jalan lebih jauh
    if best is None or (best[0] >= 1e5 and jauh[0] < best[0]):  # hanya jika syarat tinggi tidak terpenuhi di dekat blok
        best = jauh
    _, pt, jenis, nama = best
    (tlo,), (tla,) = lonlat([pt.x], [pt.y])
    zt = float(elev([tlo], [tla])[0])
    # AerialNav: h = 90 + z_wp - z_start  ->  relatif titik lepas landas: h' = h + (z_start - z_takeoff)
    h_new = h + (z0 - zt)

    d = np.hypot(wx - pt.x, wy - pt.y)
    balik = d[-1] < d[0]
    order = list(range(len(pms)))[::-1] if balik else list(range(len(pms)))
    new_pms = []
    for k, i in enumerate(order):
        p = set_tag(pms[i], "executeHeight", f"{h_new[i]:.2f}")
        p = set_tag(p, "index", k)
        p = set_tag(p, "actionGroupId", k)
        p = set_tag(p, "actionGroupStartIndex", k)
        p = set_tag(p, "actionGroupEndIndex", k)
        new_pms.append(p)
    files["wpmz/waylines.wpml"] = (head + "".join(new_pms) + tail).encode("utf-8")
    with zipfile.ZipFile(out / kmz.name, "w", zipfile.ZIP_DEFLATED) as zo:
        for name, data in files.items():
            zo.writestr(name, data)

    if h_new.min() < args.min_tinggi:
        catatan.append(f"waypoint terendah hanya {h_new.min():.0f} m di atas titik lepas landas")
    if d.max() > args.vlos:
        catatan.append(f"waypoint terjauh {d.max():.0f} m (> {args.vlos:.0f} m), perlu pengamat/VLOS")
    if not blok.buffer(1).contains(pt):
        catatan.append(f"di luar blok ({pt.distance(blok):.0f} m)")
    rows.append({"blok": f"{n:02d}", "lat": round(tla, 6), "lon": round(tlo, 6), "elev_mdpl": round(zt),
                 "jalan": jenis + (f" ({nama})" if nama else ""), "jarak_ke_tengah_m": round(pt.distance(pusat)),
                 "jarak_wp_terjauh_m": round(d.max()), "tinggi_wp_min_m": round(h_new.min()),
                 "tinggi_wp_maks_m": round(h_new.max()),
                 "max_altitude_djifly_m": int(math.ceil((h_new.max() + 10) / 10) * 10),
                 "urutan_dibalik": "ya" if balik else "tidak",
                 "google_maps": f"https://www.google.com/maps?q={tla:.6f},{tlo:.6f}",
                 "catatan": "; ".join(catatan)})
    kml_pts.append(f"<Placemark><name>Lepas landas Blok {n:02d}</name><description>{zt:.0f} mdpl, {jenis}; "
                   f"Max Altitude DJI Fly {rows[-1]['max_altitude_djifly_m']} m</description><styleUrl>#tl</styleUrl>"
                   f"<Point><coordinates>{tlo:.6f},{tla:.6f},0</coordinates></Point></Placemark>")
    bl = [lonlat(*np.array(g.exterior.coords).T) for g in (blok.geoms if blok.geom_type == "MultiPolygon" else [blok])]
    kml_pts += [f"<Placemark><name>Blok {n:02d}</name><styleUrl>#blok</styleUrl><Polygon><outerBoundaryIs><LinearRing>"
                f"<coordinates>{' '.join(f'{a:.6f},{b:.6f},0' for a, b in zip(lo, la))}</coordinates></LinearRing>"
                "</outerBoundaryIs></Polygon></Placemark>" for lo, la in bl]

with open(out / "titik_lepas_landas.csv", "w", newline="", encoding="utf-8-sig") as f:
    wr = csv.DictWriter(f, fieldnames=list(rows[0]))
    wr.writeheader()
    wr.writerows(rows)
(out / "titik_lepas_landas.kml").write_text(
    '<?xml version="1.0" encoding="UTF-8"?><kml xmlns="http://www.opengis.net/kml/2.2"><Document>'
    "<name>Titik lepas landas misi Baseh</name>"
    '<Style id="tl"><IconStyle><color>ff00ff00</color><scale>1.1</scale><Icon>'
    "<href>http://maps.google.com/mapfiles/kml/paddle/grn-stars.png</href></Icon></IconStyle></Style>"
    '<Style id="blok"><LineStyle><color>ff00ffff</color><width>2</width></LineStyle><PolyStyle><color>2200ffff</color></PolyStyle></Style>'
    + "".join(kml_pts) + "</Document></kml>", encoding="utf-8")

print(f"{'blok':4} {'lat':>10} {'lon':>11} {'mdpl':>5} {'jalan':14} {'ke_tengah':>9} {'terjauh':>7} {'h_min':>5} {'h_maks':>6} {'MaxAlt':>6} balik  catatan")
for r in rows:
    print(f"{r['blok']:4} {r['lat']:>10} {r['lon']:>11} {r['elev_mdpl']:>5} {r['jalan'][:14]:14} {r['jarak_ke_tengah_m']:>8}m "
          f"{r['jarak_wp_terjauh_m']:>6}m {r['tinggi_wp_min_m']:>5} {r['tinggi_wp_maks_m']:>6} {r['max_altitude_djifly_m']:>6} "
          f"{r['urutan_dibalik']:5}  {r['catatan']}")
print(f"\nKeluaran: {out} (KMZ disesuaikan, asli_AerialNav/, titik_lepas_landas.csv/.kml)")
