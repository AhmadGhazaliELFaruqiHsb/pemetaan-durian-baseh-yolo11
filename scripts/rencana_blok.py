"""Bagi wilayah desa menjadi blok misi terbang (±1 baterai per blok) dengan memperhatikan ketinggian tanah.

Langkah:
  1. Batas desa (KML/GeoJSON) diproyeksikan ke UTM.
  2. Ketinggian tanah diambil dari DEM SRTM 30 m (layanan OpenTopoData) pada grid titik.
  3. Bagian di atas --max-elev (default 800 mdpl, CD-1) dibuang.
  4. Sisa wilayah dipotong menjadi pita melintang dari selatan ke utara, lalu pita digabung sampai
     luasnya ±--luas-blok ha (default 18 ha = 1 baterai pada tinggi 90 m, overlap 80/70%).
  5. Untuk tiap blok: luas, ketinggian tanah min/maks, titik lepas landas yang disarankan (titik tertinggi),
     dan peringatan bila tanah turun > --maks-turun m di bawah titik lepas landas (ketinggian DJI dihitung dari
     titik lepas landas, sehingga tinggi terhadap tanah bisa melewati 120 m; lihat docs/checklist_terbang.md).

Keluaran (data/lapangan/blok/):
  blok_semua.kml     semua blok + titik lepas landas (buka di Google Earth)
  blok_XX.kml        satu poligon per blok, untuk diimpor ke perencana misi (AerialNav, DJI, dll.)
  ringkasan_blok.csv tabel luas dan ketinggian per blok

Contoh:
    python scripts/rencana_blok.py data/lapangan/batas_desa_baseh.kml
"""
import argparse
import csv
import json
import time
import urllib.request
from pathlib import Path

import re

import numpy as np
from shapely import contains_xy
from shapely.geometry import Polygon, box
from shapely.ops import unary_union

# sengaja tanpa geo_utils/rasterio: skrip perencanaan ini harus tetap jalan walaupun GDAL tidak bisa dimuat
from utm_lite import epsg_of, from_utm, to_utm as _to_utm


def read_polygons(path):
    """Poligon pertama dari KML (cincin luar) -> [(nama, [(lon, lat), ...])]."""
    text = Path(path).read_text(encoding="utf-8", errors="ignore")
    mark = re.search(r"<Placemark\b.*?</Placemark>", text, re.S).group(0)
    nm = re.search(r"<name>\s*(.*?)\s*</name>", mark, re.S)
    coords = re.search(r"<outerBoundaryIs>.*?<coordinates>(.*?)</coordinates>", mark, re.S).group(1)
    return [(nm.group(1) if nm else Path(path).stem, [tuple(map(float, c.split(",")[:2])) for c in coords.split()])]

parser = argparse.ArgumentParser()
parser.add_argument("batas", type=Path, help="batas desa KML/GeoJSON")
parser.add_argument("--max-elev", type=float, default=800, help="buang wilayah di atas ketinggian ini (mdpl)")
parser.add_argument("--luas-blok", type=float, default=18, help="target luas per blok (ha)")
parser.add_argument("--pita", type=float, default=50, help="tebal pita potongan utara-selatan (m)")
parser.add_argument("--grid", type=float, default=50, help="jarak titik sampel ketinggian (m)")
parser.add_argument("--maks-turun", type=float, default=30,
                    help="beda tinggi maksimum di bawah titik lepas landas (m); 90 m + 30 m = batas 120 m")
parser.add_argument("--dem", default="srtm30m", help="dataset OpenTopoData")
parser.add_argument("--out", type=Path, default=Path("data/lapangan/blok"))
args = parser.parse_args()

name, ring = read_polygons(args.batas)[0]
x, y, ZONE, SOUTH = _to_utm([p[0] for p in ring], [p[1] for p in ring])
crs = f"EPSG:{epsg_of(ring[0][0], ring[0][1])}"


def reproject_points(_src, _dst, xs, ys):
    """UTM (zona desa) -> lon/lat; pengganti rasterio.warp.transform untuk arah ini saja."""
    lo, la = from_utm(xs, ys, ZONE, SOUTH)
    return list(np.atleast_1d(lo)), list(np.atleast_1d(la))


desa = Polygon(zip(x, y)).buffer(0)
print(f"{name}: {desa.area / 1e4:.0f} ha, {crs}")

# 1. grid titik sampel ketinggian di dalam desa
x0, y0, x1, y1 = desa.bounds
gx, gy = np.meshgrid(np.arange(x0, x1, args.grid) + args.grid / 2, np.arange(y0, y1, args.grid) + args.grid / 2)
m = contains_xy(desa, gx.ravel(), gy.ravel())
px, py = gx.ravel()[m], gy.ravel()[m]
lon, lat = reproject_points(crs, "EPSG:4326", list(px), list(py))

cache = args.out / f"_elev_cache_{args.dem}_{int(args.grid)}m.json"
args.out.mkdir(parents=True, exist_ok=True)
if cache.exists():
    elev = np.array(json.loads(cache.read_text()))
    print(f"Ketinggian: {len(elev)} titik dari cache")
else:
    elev = []
    for i in range(0, len(lon), 100):  # OpenTopoData: maks 100 titik/permintaan, 1 permintaan/detik
        locs = "|".join(f"{la:.6f},{lo:.6f}" for lo, la in zip(lon[i:i + 100], lat[i:i + 100]))
        url = f"https://api.opentopodata.org/v1/{args.dem}?locations={locs}"
        with urllib.request.urlopen(url, timeout=60) as r:
            elev += [res["elevation"] for res in json.load(r)["results"]]
        print(f"\rKetinggian: {len(elev)}/{len(lon)} titik", end="")
        time.sleep(1.1)
    print()
    elev = np.array(elev, float)
    cache.write_text(json.dumps(elev.tolist()))

print(f"Ketinggian tanah: {np.nanmin(elev):.0f}-{np.nanmax(elev):.0f} mdpl")

# 2. wilayah di bawah max-elev: sel grid yang ketinggiannya <= batas
rendah = elev <= args.max_elev
h = args.grid / 2
area_rendah = unary_union([box(a - h, b - h, a + h, b + h) for a, b in zip(px[rendah], py[rendah])]).intersection(desa)
print(f"Wilayah <= {args.max_elev:.0f} mdpl: {area_rendah.area / 1e4:.0f} ha "
      f"({area_rendah.area / desa.area:.0%} dari luas desa)")

# 3. pita selatan->utara digabung menjadi blok ±luas-blok ha
blok, cur = [], None
yb = area_rendah.bounds[1]
while yb < area_rendah.bounds[3]:
    pita = area_rendah.intersection(box(x0 - 10, yb, x1 + 10, yb + args.pita))
    yb += args.pita
    if pita.is_empty:
        continue
    cur = pita if cur is None else unary_union([cur, pita])
    if cur.area >= args.luas_blok * 1e4:
        blok.append(cur)
        cur = None
if cur is not None and not cur.is_empty:
    # sisa kecil digabung ke blok terakhir agar tidak ada blok yang terlalu kecil
    if blok and cur.area < 0.5 * args.luas_blok * 1e4:
        blok[-1] = unary_union([blok[-1], cur])
    else:
        blok.append(cur)


def polygons_of(geom):
    """Hanya bagian poligon (hasil potong/gabung bisa menyisakan garis atau titik di tepi)."""
    if geom.geom_type == "Polygon":
        return [geom]
    if hasattr(geom, "geoms"):
        return [p for g in geom.geoms for p in polygons_of(g)]
    return []


def rings_lonlat(geom):
    polys = [p for p in polygons_of(geom) if p.area > 1]
    out = []
    for p in polys:
        ex = np.array(p.exterior.coords)
        lo, la = reproject_points(crs, "EPSG:4326", list(ex[:, 0]), list(ex[:, 1]))
        out.append(list(zip(lo, la)))
    return out


def kml_poly(nama, rings, style="blok"):
    return "".join(f"<Placemark><name>{nama}</name><styleUrl>#{style}</styleUrl><Polygon><outerBoundaryIs><LinearRing>"
                   "<coordinates>" + " ".join(f"{a:.7f},{b:.7f},0" for a, b in r) + "</coordinates></LinearRing>"
                   "</outerBoundaryIs></Polygon></Placemark>" for r in rings)


KML_HEAD = ('<?xml version="1.0" encoding="UTF-8"?><kml xmlns="http://www.opengis.net/kml/2.2"><Document>'
            '<Style id="blok"><LineStyle><color>ff00ffff</color><width>2</width></LineStyle>'
            '<PolyStyle><color>3300ffff</color></PolyStyle></Style>'
            '<Style id="desa"><LineStyle><color>ff0000ff</color><width>2</width></LineStyle><PolyStyle><fill>0</fill></PolyStyle></Style>')

rows, semua = [], [KML_HEAD, f"<name>Rencana blok misi {name}</name>", kml_poly(f"Batas {name}", rings_lonlat(desa), "desa")]
for i, g in enumerate(blok, 1):
    inb = contains_xy(g, px, py)
    e = elev[inb]
    if not len(e):  # blok sangat sempit: ambil titik sampel terdekat ke pusatnya
        c = g.centroid
        inb = np.argsort(np.hypot(px - c.x, py - c.y))[:3]
        e = elev[inb]
    k = np.argmax(np.where(inb if inb.dtype == bool else np.isin(np.arange(len(px)), inb), elev, -np.inf))
    (tlo,), (tla,) = reproject_points(crs, "EPSG:4326", [px[k]], [py[k]])
    turun = float(np.nanmax(e) - np.nanmin(e))
    nama = f"Blok {i:02d}"
    rings = rings_lonlat(g)
    (args.out / f"blok_{i:02d}.kml").write_text(
        KML_HEAD + f"<name>{name} {nama}</name>" + kml_poly(nama, rings) + "</Document></kml>", encoding="utf-8")
    semua.append(kml_poly(nama, rings))
    semua.append(f"<Placemark><name>{nama} lepas landas ({np.nanmax(e):.0f} mdpl)</name><Point><coordinates>"
                 f"{tlo:.7f},{tla:.7f},0</coordinates></Point></Placemark>")
    c = g.centroid
    (clo,), (cla,) = reproject_points(crs, "EPSG:4326", [c.x], [c.y])
    rows.append({"blok": nama, "luas_ha": round(g.area / 1e4, 1), "elev_min_mdpl": round(float(np.nanmin(e))),
                 "elev_maks_mdpl": round(float(np.nanmax(e))), "beda_tinggi_m": round(turun),
                 "tinggi_ke_tanah_terendah_m_jika_90m": round(90 + turun),
                 "status": "OK" if turun <= args.maks_turun else f"PERHATIAN: tanah turun {turun:.0f} m > {args.maks_turun:.0f} m",
                 "lepas_landas_lat": round(tla, 6), "lepas_landas_lon": round(tlo, 6),
                 "pusat_lat": round(cla, 6), "pusat_lon": round(clo, 6)})
semua.append("</Document></kml>")
(args.out / "blok_semua.kml").write_text("".join(semua), encoding="utf-8")
with open(args.out / "ringkasan_blok.csv", "w", newline="", encoding="utf-8") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0]))
    w.writeheader()
    w.writerows(rows)

print(f"\n{len(rows)} blok (target {args.luas_blok:g} ha):")
print(f"{'blok':8} {'luas':>6} {'elev':>11} {'beda':>5}  status")
for r in rows:
    print(f"{r['blok']:8} {r['luas_ha']:>5}ha {r['elev_min_mdpl']:>4}-{r['elev_maks_mdpl']:<4}m {r['beda_tinggi_m']:>4}m  {r['status']}")
print(f"\nKeluaran: {args.out}/blok_semua.kml, blok_XX.kml, ringkasan_blok.csv")
