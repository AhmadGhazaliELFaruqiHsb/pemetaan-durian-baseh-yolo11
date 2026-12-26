"""Siapkan data video 3D Baseh: terrain, OSM, blok, jalur misi, dan foto uji coba.

Keluaran ditulis ke outputs/video/data/ (tidak ikut GitHub):
  terrain.json   DEM desa (30 m) + DEM latar (kasar) dalam meter
  osm.json       bangunan, jalan, sungai, hutan dalam koordinat lokal
  misi.json      batas desa, 22 blok, jalur rencana Blok 05-10, posisi foto uji coba
  foto/*.jpg     salinan kecil (512 px) foto uji coba, untuk ditempel di terrain
  angka.md       tabel semua angka yang boleh tampil beserta sumbernya

Koordinat lokal: x = timur, z = selatan (meter), y = elevasi mdpl. Titik asal di LAT0, LON0.
Folder foto asli hanya dibaca. Tanpa rasterio, karena GDAL bisa diblokir di laptop ini.

Contoh:
    python video/baseh_3d/siapkan_data.py --foto "D:/Indramayu/Hasill pemetaam foto"
"""
import argparse
import json
import math
import re
import time
import urllib.parse
import urllib.request
import zipfile
from datetime import datetime
from pathlib import Path

import numpy as np
from PIL import Image
from shapely.geometry import Polygon
from shapely.ops import unary_union

ROOT = Path(__file__).resolve().parents[2]
LAP = ROOT / "data" / "lapangan"
OUT = ROOT / "outputs" / "video" / "data"
LAT0, LON0 = -7.36, 109.1845
MLAT = 110574.0
MLON = 111320.0 * math.cos(math.radians(LAT0))
UA = {"User-Agent": "video-3d-prep/1.0"}


def lokal(lon, lat):
    return round((lon - LON0) * MLON, 2), round(-(lat - LAT0) * MLAT, 2)


def baca_dem():
    im = Image.open(LAP / "blok" / "dem_srtm_baseh.tif")
    z = np.array(im, dtype=float)
    sx, sy, _ = im.tag_v2[33550]
    lon0, lat0 = im.tag_v2[33922][3:5]
    return z, lon0, lat0, sx, sy


def dem_latar(n=48, lat=(-7.46, -7.20), lon=(109.06, 109.32)):
    """DEM kasar di sekitar desa (SRTM 30 m, OpenTopoData) untuk latar gunung."""
    f = OUT / "_latar.json"
    if f.exists():
        return json.loads(f.read_text())
    las, los = np.linspace(lat[1], lat[0], n), np.linspace(lon[0], lon[1], n)
    pts = [(a, o) for a in las for o in los]
    h = []
    for i in range(0, len(pts), 100):
        loc = "|".join(f"{a:.5f},{o:.5f}" for a, o in pts[i:i + 100])
        req = urllib.request.Request(
            "https://api.opentopodata.org/v1/srtm30m",
            data=urllib.parse.urlencode({"locations": loc}).encode(), headers=UA)
        r = json.load(urllib.request.urlopen(req, timeout=60))
        h += [p["elevation"] or 0 for p in r["results"]]
        time.sleep(1.2)
    d = {"n": n, "lat": lat, "lon": lon, "h": h}
    f.write_text(json.dumps(d))
    return d


def ambil_osm():
    f = OUT / "_osm_mentah.json"
    if not f.exists():
        kotak = "-7.3790,109.170,-7.258,109.200"
        q = (f'[out:json][timeout:90];(way["building"]({kotak});way["highway"]({kotak});'
             f'way["waterway"]({kotak});way["landuse"]({kotak});way["natural"]({kotak}););out geom;')
        req = urllib.request.Request("https://overpass-api.de/api/interpreter",
                                     data=urllib.parse.urlencode({"data": q}).encode(), headers=UA)
        f.write_bytes(urllib.request.urlopen(req, timeout=120).read())
    return json.loads(f.read_text(encoding="utf-8"))["elements"]


def koordinat_kml(path):
    s = Path(path).read_text(encoding="utf-8")
    return [[tuple(map(float, p.split(",")[:2])) for p in blok.split()]
            for blok in re.findall(r"<Polygon>.*?<coordinates>(.*?)</coordinates>", s, re.S)]


def di_dalam(x, y, poli):
    r = False
    for (a, b), (c, d) in zip(poli, poli[1:] + poli[:1]):
        if (b > y) != (d > y) and x < (c - a) * (y - b) / (d - b) + a:
            r = not r
    return r


def jalur_kmz(path):
    z = zipfile.ZipFile(path)
    x = z.read(next(n for n in z.namelist() if n.endswith("waylines.wpml"))).decode()
    return [tuple(map(float, k.split(",")[:2]))
            for k in re.findall(r"<coordinates>\s*([^<]+?)\s*</coordinates>", x)]


def baca_foto(folder):
    """Posisi foto uji coba dari EXIF/XMP. Berkas dengan nama sama hanya dihitung sekali."""
    unik = {p.name: p for p in sorted(Path(folder).rglob("DJI_20261129*_D.JPG"))}
    (OUT / "foto").mkdir(exist_ok=True)
    hasil = []
    for nama in sorted(unik):
        p = unik[nama]
        im = Image.open(p)
        g = im.getexif().get_ifd(0x8825)
        dd = lambda v: float(v[0]) + float(v[1]) / 60 + float(v[2]) / 3600
        with open(p, "rb") as fh:
            xmp = fh.read(200000)
        nilai = lambda k: float(re.search(k.encode() + rb'="([^"]+)"', xmp)[1])
        kecil = OUT / "foto" / (p.stem + ".jpg")
        if not kecil.exists():
            im.draft("RGB", (1024, 576))
            im.convert("RGB").resize((512, 288), Image.LANCZOS).save(kecil, quality=88)
        x, y = lokal(dd(g[4]), -dd(g[2]))
        hasil.append({"f": kecil.name, "t": datetime.strptime(nama[4:18], "%Y%m%d%H%M%S").isoformat(),
                      "x": x, "z": y, "rel": nilai("RelativeAltitude"),
                      "yaw": nilai("GimbalYawDegree"), "pitch": nilai("GimbalPitchDegree")})
    return hasil


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--foto", required=True, help="folder foto uji coba 29 November 2026")
    a = ap.parse_args()
    OUT.mkdir(parents=True, exist_ok=True)

    z, lon0, lat0, sx, sy = baca_dem()
    x0, z0 = lokal(lon0 + sx / 2, lat0 - sy / 2)
    lt = dem_latar()
    lx0, lz0 = lokal(lt["lon"][0], lt["lat"][1])
    lx1, lz1 = lokal(lt["lon"][1], lt["lat"][0])
    (OUT / "terrain.json").write_text(json.dumps({
        "desa": {"nx": z.shape[1], "nz": z.shape[0], "x0": x0, "z0": z0, "dx": sx * MLON, "dz": sy * MLAT,
                 "h": [round(float(v), 1) for v in z.ravel()]},
        "latar": {"nx": lt["n"], "nz": lt["n"], "x0": lx0, "z0": lz0,
                  "dx": (lx1 - lx0) / (lt["n"] - 1), "dz": (lz1 - lz0) / (lt["n"] - 1), "h": lt["h"]}}))

    batas = koordinat_kml(LAP / "batas_desa_baseh.kml")[0]
    osm = {"bangunan": [], "jalan": [], "sungai": [], "hutan": []}
    n_desa = 0
    for e in ambil_osm():
        t, g = e.get("tags", {}), e.get("geometry")
        if not g:
            continue
        titik = [lokal(p["lon"], p["lat"]) for p in g]
        if "building" in t:
            osm["bangunan"].append(titik[:-1] if titik[0] == titik[-1] else titik)
            n_desa += di_dalam(sum(p["lon"] for p in g) / len(g), sum(p["lat"] for p in g) / len(g), batas)
        elif "highway" in t:
            osm["jalan"].append({"k": t["highway"], "p": titik})
        elif "waterway" in t:
            osm["sungai"].append({"n": t.get("name", ""), "k": t["waterway"], "p": titik})
        elif t.get("landuse") == "forest" or t.get("natural") == "wood":
            osm["hutan"].append(titik)
    (OUT / "osm.json").write_text(json.dumps(osm))

    blok = {}
    for i in range(1, 23):
        f = LAP / "blok" / (f"blok_{i:02d}_hutan.kml" if 5 <= i <= 10 else f"blok_{i:02d}.kml")
        blok[f"{i:02d}"] = [[lokal(*p) for p in poli] for poli in koordinat_kml(f)]
    # sawah barat Blok 05-10 = blok versi awal dikurangi versi hutan
    satu = lambda f: unary_union([Polygon([lokal(*p) for p in q]).buffer(0) for q in koordinat_kml(f)])
    sawah = []
    for i in range(5, 11):
        beda = satu(LAP / "blok" / f"blok_{i:02d}.kml").difference(satu(LAP / "blok" / f"blok_{i:02d}_hutan.kml")).buffer(-14).buffer(14)
        for g in getattr(beda, "geoms", [beda]):
            if g.area > 1500:
                sawah.append([[round(a, 1), round(b, 1)] for a, b in g.exterior.coords])
    jalur = {f"{i:02d}": [lokal(*p) for p in jalur_kmz(LAP / "misi_blok05_10_tanpa_sawah" / f"Baseh_Blok_{i:02d}.kmz")]
             for i in range(5, 11)}
    foto = baca_foto(a.foto)
    (OUT / "misi.json").write_text(json.dumps({
        "batas": [lokal(*p) for p in batas], "blok": blok, "sawah": sawah, "jalur": jalur, "foto": foto,
        "lepas_landas_05": lokal(109.185348, -7.363945)}))

    # simulasi satu ketinggian (CD-3 Tabel 5): titik tanah tertinggi di bawah jalur + 80 m
    def tanah(x, y):
        c, r = (x - x0) / (sx * MLON), (y - z0) / (sy * MLAT)
        i, j = int(min(max(r, 0), z.shape[0] - 2)), int(min(max(c, 0), z.shape[1] - 2))
        u, v = c - j, r - i
        return float(z[i, j] * (1 - u) * (1 - v) + z[i, j + 1] * u * (1 - v) + z[i + 1, j] * (1 - u) * v + z[i + 1, j + 1] * u * v)

    sim = {b: (80, 80 + max(tanah(*p) for p in j) - min(tanah(*p) for p in j)) for b, j in jalur.items()}
    baris_jalur = sorted({round(f["z"] / 38) for f in foto if f["pitch"] < -85})
    md = ["# Angka yang akan tampil di video", "", "| Angka | Nilai | Sumber | Cek ulang |", "|---|---|---|---|",
          "| Produksi durian Kedungbanteng 2025 | 8.789 kuintal | BPS Kab. Banyumas | dicek di situs BPS |",
          f"| Elevasi desa | 246-2.193 mdpl | CD-1 | DEM repo: {z.min():.0f}-{z.max():.0f} (seluruh kotak DEM) |",
          "| Alternatif 1, Blok 8 | sampai 194 m di atas tanah (SIMULASI) | CD-3 Tabel 5 | "
          f"dihitung ulang: {sim['08'][1]:.0f} m |",
          "| Blok yang melewati 120 m | 5 dari 6 | CD-3 | "
          f"dihitung ulang: {sum(v[1] > 120 for v in sim.values())} dari 6 |",
          "| Alternatif 2 | sekitar 90 m di atas tanah (RANCANGAN) | CD-3 | dari dokumen |",
          "| Skor alternatif | 65 / 86 / 61 | CD-3 Tabel 6 | dari dokumen |",
          f"| Foto uji coba 29 November 2026 | 206 | CD-3 Tabel 2 | EXIF: {len(foto)} nama unik, {len(baris_jalur)} jalur |",
          "| Jarak antarfoto | 19 m menjadi 14 m (RANCANGAN) | CD-3 Tabel 9 | dari dokumen |",
          "| Foto Blok 6-10 | sekitar 1.700 (RENCANA) | CD-3 Tabel 24 | dari dokumen |",
          "| Target presisi dan recall | minimal 0,90 (TARGET) | CD-2 S-07 | dari dokumen |",
          "| Target galat jumlah pohon | maksimal 10% (TARGET) | CD-2 S-08 | dari dokumen |",
          "| Target ketelitian posisi | CE90 maksimal 1,0 m (TARGET) | CD-2 S-05 | dari dokumen |",
          "| Jumlah pohon durian | --- (belum ada) | CD-3 1.3.9 | tidak ditampilkan |", "",
          f"Data dunia 3D: {len(osm['bangunan'])} bangunan OSM di kotak peta ({n_desa} di dalam batas desa), "
          f"{len(osm['jalan'])} ruas jalan, {len(osm['sungai'])} ruas sungai, {len(osm['hutan'])} poligon hutan."]
    (OUT / "angka.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))
    print({b: round(v[1]) for b, v in sim.items()})


if __name__ == "__main__":
    main()
