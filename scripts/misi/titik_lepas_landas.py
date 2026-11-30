"""Pilih titik lepas landas yang realistis per blok dan sesuaikan file misi KMZ (DJI WPML) terhadapnya.

Perencana misi (AerialNav) menganggap drone lepas landas di waypoint pertama (sudut blok) dan menghitung
ketinggian waypoint relatif terhadap titik itu (executeHeightMode = relativeToStartPoint). Di lapangan pilot
lepas landas di tempat yang bisa dijangkau. Skrip ini:
  1. mencari calon titik lepas landas di jalan/gang OpenStreetMap di sekitar blok (tiap 10 m);
     calon ditolak bila ada waypoint yang kurang dari --min-tinggi di atas titik itu (jalan punggung bukit);
  2. menyiapkan 4 cara memulai jalur zig-zag dari 4 sudut blok: asli, dibalik, arah tiap baris dibalik, dan
     keduanya. Ketinggian mutlak tiap waypoint tidak berubah; jalur baru hanya dipakai bila jarak ke tanah di
     sepanjang lintasan (termasuk perpindahan antar-baris) tetap >= --min-agl;
  3. memilih pasangan titik + jalur dengan jarak terpendek dari titik lepas landas ke waypoint pertama
     (drone tidak perlu terbang jauh sebelum mulai memotret), ditambah bobot kecil jarak waypoint terjauh (VLOS);
  4. menggeser semua ketinggian waypoint sebesar (tanah Start lama - tanah titik lepas landas baru) menurut DEM,
     sehingga jarak ke tanah tetap sama (±90 m).

Keluaran:
  <out>/Baseh_Blok_XX.kmz          misi yang sudah disesuaikan
  <out>/asli_AerialNav/*.kmz       file asli dari AerialNav (tidak diubah)
  <out>/titik_lepas_landas.csv     koordinat, link Google Maps, Max Altitude DJI Fly, peringatan
  <out>/titik_lepas_landas.kml     titik lepas landas, garis ke waypoint pertama, dan blok (Google Earth)

Contoh:
    python scripts/titik_lepas_landas.py "C:/Users/ahmad/Downloads/Misi AerialNav Baseh"
"""
import argparse
import csv
import json
import math
import re
import shutil
import sys
import urllib.parse
import urllib.request
import zipfile
from pathlib import Path

import numpy as np
import rasterio
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from utm_lite import from_utm, to_utm  # noqa: E402

parser = argparse.ArgumentParser()
parser.add_argument("folder", type=Path, help="folder berisi Baseh_Blok_XX.kmz dari AerialNav")
parser.add_argument("--blok-dir", type=Path, default=Path("data/lapangan/blok"))
parser.add_argument("--dem", type=Path, default=Path("data/lapangan/blok/dem_srtm_baseh.tif"))
parser.add_argument("--batas", type=Path, default=Path("data/lapangan/batas_desa_baseh.kml"))
parser.add_argument("--radius", type=float, default=150, help="cari jalan sampai sejauh ini di luar blok (m)")
parser.add_argument("--vlos", type=float, default=500, help="peringatan jika waypoint terjauh > nilai ini (m)")
parser.add_argument("--min-tinggi", type=float, default=20,
                    help="waypoint terendah minimal setinggi ini di atas titik lepas landas (m)")
parser.add_argument("--min-agl", type=float, default=60,
                    help="jarak minimum ke tanah (SRTM) di sepanjang lintasan untuk jalur yang diubah (m)")
parser.add_argument("--bobot-vlos", type=float, default=0.3,
                    help="bobot jarak waypoint terjauh dalam skor (jarak ke waypoint pertama berbobot 1)")
parser.add_argument("--out", type=Path, default=None, help="default: folder yang sama")
parser.add_argument("--blok", default=None, help="hanya blok ini, mis. 5-10 atau 5,7,9")
parser.add_argument("--area", type=Path, default=None,
                    help="KML poligon area yang dipetakan; waypoint di luarnya dibuang (mis. sawah)")
parser.add_argument("--tepi", type=float, default=20, help="waypoint sampai sejauh ini di luar --area tetap dipakai (m)")
parser.add_argument("--jalan-raya", action="store_true", help="titik lepas landas hanya di jalan raya (secondary/tertiary)")
args = parser.parse_args()
out = args.out or args.folder
out.mkdir(parents=True, exist_ok=True)
pilih_blok = None
if args.blok:
    pilih_blok = set()
    for bag in args.blok.split(","):
        a, _, b = bag.partition("-")
        pilih_blok |= set(range(int(a), int(b or a) + 1))

JALAN_UTAMA = {"primary", "secondary", "tertiary", "unclassified", "residential", "living_street", "service", "track", "road"}
PENALTI_SETAPAK = 150  # m: jalan setapak dipilih hanya jika jauh lebih baik
NAMA_VARIAN = ["asli", "dibalik", "arah baris dibalik", "dibalik + arah baris dibalik"]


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
    if args.jalan_raya and w.get("tags", {}).get("highway") not in ("primary", "secondary", "tertiary", "trunk"):
        continue
    x, y = utm([g["lon"] for g in geom], [g["lat"] for g in geom])
    jalan.append((w.get("tags", {}).get("highway", "?"), w.get("tags", {}).get("name", ""), LineString(zip(x, y))))
print(f"Jalan OSM: {len(jalan)} ruas")


def titik_jalan(area):
    """Titik di jalan tiap 10 m di dalam area: (x, y, jenis, nama)."""
    pts = []
    for jenis, nama, line in jalan:
        seg = line.intersection(area)
        if seg.is_empty:
            continue
        parts = [seg] if seg.geom_type == "LineString" else [g for g in getattr(seg, "geoms", []) if g.geom_type == "LineString"]
        for p in parts:
            for d in np.arange(0, p.length + 1e-6, 10):
                q = p.interpolate(d)
                pts.append((q.x, q.y, jenis, nama))
    return pts


def baris(foto):
    """Bagi jalur menjadi baris: tiap baris diawali dan diakhiri waypoint tanpa foto (belokan)."""
    batas = [0]
    for i in range(1, len(foto)):
        if not foto[i] and not foto[i - 1]:  # akhir baris lalu awal baris berikutnya
            batas.append(i)
    batas.append(len(foto))
    return [list(range(a, b)) for a, b in zip(batas, batas[1:])]


def varian(lines):
    v0 = [i for ln in lines for i in ln]
    v2 = [i for ln in lines for i in ln[::-1]]
    return [v0, v0[::-1], v2, v2[::-1]]


def agl_min(order, wx, wy, alt):
    """Jarak minimum ke tanah (SRTM) di sepanjang lintasan, ketinggian diinterpolasi linear antar-waypoint."""
    o = np.array(order)
    x0, y0, x1, y1 = wx[o[:-1]], wy[o[:-1]], wx[o[1:]], wy[o[1:]]
    a0, a1 = alt[o[:-1]], alt[o[1:]]
    t = np.linspace(0, 1, 11)[None, :]
    xs, ys = x0[:, None] + (x1 - x0)[:, None] * t, y0[:, None] + (y1 - y0)[:, None] * t
    a = a0[:, None] + (a1 - a0)[:, None] * t
    g = elev(*lonlat(xs.ravel(), ys.ravel())).reshape(xs.shape)
    return float((a - g).min())


def set_tag(block, tag, value):
    return re.sub(rf"(<wpml:{tag}>)[^<]*(</wpml:{tag}>)", lambda m: f"{m.group(1)}{value}{m.group(2)}", block, count=1)


asli = args.folder / "asli_AerialNav"  # file asli AerialNav selalu dibaca dari folder sumber
asli.mkdir(parents=True, exist_ok=True)
area = None
if args.area:
    area = unary_union([Polygon(zip(*utm([q[0] for q in r], [q[1] for q in r]))).buffer(0)
                        for r in kml_polygons(args.area)]).buffer(args.tepi)
rows, kml_pts = [], []
for kmz in sorted(args.folder.glob("Baseh_Blok_*.kmz")):
    n = int(re.search(r"(\d+)", kmz.stem).group(1))
    if pilih_blok and n not in pilih_blok:
        continue
    if not (asli / kmz.name).exists():
        shutil.copy2(kmz, asli / kmz.name)  # simpan versi asli sekali saja
    z = zipfile.ZipFile(asli / kmz.name)
    files = {name: z.read(name) for name in z.namelist()}
    w = files["wpmz/waylines.wpml"].decode("utf-8")
    head, tail = w[:w.index("<Placemark>")], w[w.rindex("</Placemark>") + len("</Placemark>"):]
    pms = re.findall(r"<Placemark>.*?</Placemark>", w, re.S)
    wp = np.array([[float(v) for v in re.search(r"<coordinates>\s*([-\d.]+),([-\d.]+)", p).groups()] for p in pms])
    h = np.array([float(re.search(r"<wpml:executeHeight>([^<]+)<", p).group(1)) for p in pms])
    foto = np.array(["takePhoto" in p for p in pms])
    z0 = float(elev([wp[0, 0]], [wp[0, 1]])[0])
    lines = baris(foto)
    wx, wy = utm(wp[:, 0], wp[:, 1])
    n_asli = len(pms)
    if area is not None:  # buang waypoint di luar area (mis. sawah), struktur baris dipertahankan
        dalam = np.array([area.contains(Point(a, b)) for a, b in zip(wx, wy)])
        lines = [[i for i in ln if dalam[i]] for ln in lines]
        lines = [ln for ln in lines if len(ln) >= 2]
        keep = [i for ln in lines for i in ln]
        idx = {old: new for new, old in enumerate(keep)}
        pms = [pms[i] for i in keep]
        wp, h, foto, wx, wy = wp[keep], h[keep], foto[keep], wx[keep], wy[keep]
        lines = [[idx[i] for i in ln] for ln in lines]

    blok = unary_union([Polygon(zip(*utm([q[0] for q in r], [q[1] for q in r]))).buffer(0)
                        for r in kml_polygons(args.blok_dir / f"blok_{n:02d}.kml")])
    if area is not None:
        blok = blok.intersection(area.buffer(-args.tepi))
    alt = h + z0  # ketinggian mutlak (mdpl) tiap waypoint, tidak berubah oleh titik lepas landas mana pun

    orders = varian(lines)
    aman = [agl_min(o, wx, wy, alt) for o in orders]
    boleh = [k for k in range(4) if k == 0 or aman[k] >= min(args.min_agl, aman[0])]

    best = None
    for cari in (blok.buffer(args.radius), blok.buffer(args.radius * 4)):
        pts = titik_jalan(cari)
        if not pts:
            continue
        px = np.array([p[0] for p in pts])
        py = np.array([p[1] for p in pts])
        zt = elev(*lonlat(px, py))
        hmin = (alt.min() - zt)
        d = np.sqrt((px[:, None] - wx[None]) ** 2 + (py[:, None] - wy[None]) ** 2)
        dmax = d.max(axis=1)
        dasar = (args.bobot_vlos * dmax + np.array([0 if p[2] in JALAN_UTAMA else PENALTI_SETAPAK for p in pts])
                 + np.where(hmin < args.min_tinggi, 1e5 + 100 * (args.min_tinggi - hmin), 0))
        for k in boleh:
            skor = dasar + d[:, orders[k][0]]
            i = int(np.argmin(skor))
            if best is None or skor[i] < best[0]:
                best = (skor[i], i, k, pts, zt, d)
        if best[0] < 1e5:  # syarat tinggi terpenuhi di dekat blok: tidak perlu mencari lebih jauh
            break
    _, i, k, pts, zt_all, d_all = best
    ptx, pty, jenis, nama = pts[i]
    zt = float(zt_all[i])
    d = d_all[i]
    order = orders[k]
    (tlo,), (tla,) = lonlat([ptx], [pty])
    # AerialNav: h = 90 + z_wp - z_start  ->  relatif titik lepas landas: h' = alt - z_takeoff
    h_new = alt - zt

    new_pms = []
    for kk, j in enumerate(order):
        p = set_tag(pms[j], "executeHeight", f"{h_new[j]:.2f}")
        p = set_tag(p, "index", kk)
        p = set_tag(p, "actionGroupId", kk)
        p = set_tag(p, "actionGroupStartIndex", kk)
        p = set_tag(p, "actionGroupEndIndex", kk)
        new_pms.append(p)
    files["wpmz/waylines.wpml"] = (head + "".join(new_pms) + tail).encode("utf-8")
    with zipfile.ZipFile(out / kmz.name, "w", zipfile.ZIP_DEFLATED) as zo:
        for name, data in files.items():
            zo.writestr(name, data)

    catatan = []
    if h_new.min() < args.min_tinggi:
        catatan.append(f"waypoint terendah hanya {h_new.min():.0f} m di atas titik lepas landas")
    if d.max() > args.vlos:
        catatan.append(f"waypoint terjauh {d.max():.0f} m, perlu pengamat/VLOS")
    if aman[k] < args.min_agl:
        catatan.append(f"jarak ke tanah minimum di lintasan {aman[k]:.0f} m")
    rows.append({"blok": f"{n:02d}", "lat": round(tla, 6), "lon": round(tlo, 6), "elev_mdpl": round(zt),
                 "jalan": jenis + (f" ({nama})" if nama else ""),
                 "jarak_ke_wp_pertama_m": round(d[order[0]]), "jarak_wp_terjauh_m": round(d.max()),
                 "tinggi_wp_min_m": round(h_new.min()), "tinggi_wp_maks_m": round(h_new.max()),
                 "max_altitude_djifly_m": int(math.ceil((h_new.max() + 10) / 10) * 10),
                 "jalur": NAMA_VARIAN[k], "agl_min_lintasan_m": round(aman[k]),
                 "waypoint": f"{len(pms)} (asli {n_asli})", "foto": int(foto.sum()),
                 "luas_dipetakan_ha": round(blok.area / 1e4, 1),
                 "wp_pertama_lat": round(wp[order[0], 1], 6), "wp_pertama_lon": round(wp[order[0], 0], 6),
                 "google_maps": f"https://www.google.com/maps?q={tla:.6f},{tlo:.6f}",
                 "catatan": "; ".join(catatan)})
    r = rows[-1]
    kml_pts.append(f"<Placemark><name>Lepas landas Blok {n:02d}</name><description>{zt:.0f} mdpl, {jenis}; "
                   f"{r['jarak_ke_wp_pertama_m']} m ke waypoint pertama; Max Altitude DJI Fly {r['max_altitude_djifly_m']} m"
                   f"</description><styleUrl>#tl</styleUrl><Point><coordinates>{tlo:.6f},{tla:.6f},0</coordinates></Point></Placemark>")
    kml_pts.append(f"<Placemark><name>Blok {n:02d}: ke waypoint pertama</name><styleUrl>#awal</styleUrl><LineString><coordinates>"
                   f"{tlo:.6f},{tla:.6f},0 {wp[order[0], 0]:.6f},{wp[order[0], 1]:.6f},0</coordinates></LineString></Placemark>")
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
    '<Style id="awal"><LineStyle><color>ff0000ff</color><width>3</width></LineStyle></Style>'
    '<Style id="blok"><LineStyle><color>ff00ffff</color><width>2</width></LineStyle><PolyStyle><color>2200ffff</color></PolyStyle></Style>'
    + "".join(kml_pts) + "</Document></kml>", encoding="utf-8")

print(f"{'blok':4} {'lat':>10} {'lon':>11} {'mdpl':>5} {'jalan':12} {'ke_WP1':>6} {'terjauh':>7} {'h_min':>5} {'h_maks':>6} {'MaxAlt':>6} {'AGLmin':>6}  jalur / catatan")
for r in rows:
    print(f"{r['blok']:4} {r['lat']:>10} {r['lon']:>11} {r['elev_mdpl']:>5} {r['jalan'][:12]:12} {r['jarak_ke_wp_pertama_m']:>5}m "
          f"{r['jarak_wp_terjauh_m']:>6}m {r['tinggi_wp_min_m']:>5} {r['tinggi_wp_maks_m']:>6} {r['max_altitude_djifly_m']:>6} "
          f"{r['agl_min_lintasan_m']:>6}  {r['jalur']}; {r['catatan']}")
print(f"\nKeluaran: {out} (KMZ disesuaikan, asli_AerialNav/, titik_lepas_landas.csv/.kml)")
