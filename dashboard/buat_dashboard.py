"""Buat dashboard sebaran durian Desa Baseh: SATU file HTML yang berjalan tanpa internet.

Isi dashboard (semua data disematkan di dalam file, sehingga bisa dikirim lewat WhatsApp/flashdisk):
  - latar relief lereng dari DEM, batas desa, dan blok misi terbang
  - untuk setiap blok yang sudah diproses proses_blok.py (outputs/<blok>/info_blok.json):
    orthomosaic, titik durian hasil fusi YOLO11 + CHM dan hasil YOLO saja, kandidat terlewat
  - jumlah pohon per blok dan per kebun (dibandingkan dengan cacah lapangan bila ada di formulir)
  - histogram tinggi pohon, ringkasan evaluasi, dan tombol unduh GeoJSON/CSV

Contoh:
    python dashboard/buat_dashboard.py                    (cari semua outputs/*/info_blok.json)
    python dashboard/buat_dashboard.py --hasil outputs/blok_05 outputs/blok_06 --wilayah data/lapangan/kebun.kml
"""
import argparse
import base64
import csv
import io
import json
import sys
from datetime import date
from pathlib import Path

import numpy as np
import rasterio
from openpyxl import load_workbook
from PIL import Image
from rasterio.warp import Resampling, calculate_default_transform, reproject

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "common"))
from geo_utils import inside, read_points_geojson, read_polygons, to_utm  # noqa: E402

parser = argparse.ArgumentParser()
parser.add_argument("--judul", default="Sebaran Durian Desa Baseh")
parser.add_argument("--batas", type=Path, default=Path("data/lapangan/batas_desa_baseh.kml"))
parser.add_argument("--blok-dir", type=Path, default=Path("data/lapangan/blok"), help="folder blok_XX.kml + ringkasan_blok.csv")
parser.add_argument("--dem", type=Path, default=Path("data/lapangan/blok/dem_srtm_baseh.tif"), help="DEM untuk relief latar")
parser.add_argument("--hasil", type=Path, nargs="*", default=None,
                    help="folder hasil proses_blok.py (default: semua outputs/*/ yang berisi info_blok.json)")
parser.add_argument("--wilayah", type=Path, default=None, help="poligon kebun (KML/GeoJSON) untuk jumlah per kebun")
parser.add_argument("--formulir", type=Path, default=Path("data/lapangan/formulir_lapangan.xlsx"))
parser.add_argument("--kelas", default="durian")
parser.add_argument("--maks-px", type=int, default=1600, help="ukuran maksimum orthomosaic yang disematkan (piksel)")
parser.add_argument("--contoh", action="store_true", help="tandai dashboard sebagai CONTOH (data sintetis)")
parser.add_argument("--out", type=Path, default=Path("outputs/dashboard/dashboard_baseh.html"))
args = parser.parse_args()

KEPUTUSAN = ["cocok", "dipecah", "tanpa_puncak", "kandidat", "yolo"]


def data_uri(img, fmt="WEBP", quality=80):
    buf = io.BytesIO()
    img.save(buf, fmt, quality=quality)
    return f"data:image/{fmt.lower()};base64," + base64.b64encode(buf.getvalue()).decode()


def ring_xy(ring, crs):
    x, y, _ = to_utm([p[0] for p in ring], [p[1] for p in ring], crs)
    return [[round(float(a), 1), round(float(b), 1)] for a, b in zip(x, y)]


def ring_area_ha(xy):
    a = np.array(xy)
    return abs(np.dot(a[:, 0], np.roll(a[:, 1], 1)) - np.dot(a[:, 1], np.roll(a[:, 0], 1))) / 2 / 10_000


def raster_to_utm(path, crs, max_px, rgb=True):
    """Baca raster, proyeksikan ke UTM, perkecil -> (array, [kiri, bawah, kanan, atas])."""
    with rasterio.open(path) as src:
        tf, w, h = calculate_default_transform(src.crs, crs, src.width, src.height, *src.bounds)
        f = max(1.0, max(w, h) / max_px)
        w2, h2 = int(w / f), int(h / f)
        tf2 = tf * tf.scale(w / w2, h / h2)
        bands = [1, 2, 3] if rgb else [1]
        out = np.zeros((len(bands), h2, w2), np.float32)
        for k, b in enumerate(bands):
            reproject(rasterio.band(src, b), out[k], src_transform=src.transform, src_crs=src.crs, dst_transform=tf2,
                      dst_crs=crs, dst_nodata=np.nan, resampling=Resampling.bilinear if not rgb else Resampling.average)
        mask = None
        if rgb:
            m = np.zeros((h2, w2), np.uint8)
            reproject(src.dataset_mask(), m, src_transform=src.transform, src_crs=src.crs, dst_transform=tf2,
                      dst_crs=crs, dst_nodata=0, resampling=Resampling.nearest)
            mask = m > 0
    left, top = tf2.c, tf2.f
    bounds = [left, top + tf2.e * h2, left + tf2.a * w2, top]
    return out, mask, [round(float(v), 1) for v in bounds]


def relief(dem_path, crs):
    """Relief lereng (hillshade + warna ketinggian lembut) dari DEM -> data URI + batas."""
    arr, _, b = raster_to_utm(dem_path, crs, 900, rgb=False)
    z = arr[0]
    valid = np.isfinite(z)
    if not valid.any():
        return None
    z = np.where(valid, z, np.nanmean(z))
    res = (b[2] - b[0]) / z.shape[1]
    gy, gx = np.gradient(z, res)
    slope = np.pi / 2 - np.arctan(np.hypot(gx, gy))
    aspect = np.arctan2(-gx, gy)
    az, alt = np.radians(315), np.radians(45)
    shade = np.clip(np.sin(alt) * np.sin(slope) + np.cos(alt) * np.cos(slope) * np.cos(az - aspect), 0, 1)
    t = (z - z.min()) / max(np.ptp(z), 1)
    low, high = np.array([172, 198, 166]), np.array([231, 236, 226])   # hijau lembah -> kabut terang di ketinggian
    rgb = (low[None, None] * (1 - t[..., None]) + high[None, None] * t[..., None]) * (0.55 + 0.45 * shade[..., None])
    a = np.where(valid, 255, 0).astype(np.uint8)
    img = Image.fromarray(np.dstack([rgb.clip(0, 255).astype(np.uint8), a]), "RGBA")
    return {"src": data_uri(img, quality=75), "b": b, "zmin": round(float(z.min())), "zmax": round(float(z.max())),
            "kontur": kontur(z, b, res)}


def kontur(z, b, res, step=25):
    """Garis kontur tiap `step` m dari DEM (UTM) -> [{"z": tinggi, "l": [[x, y, x, y, ...], ...]}]."""
    from contourpy import contour_generator
    xs = b[0] + (np.arange(z.shape[1]) + 0.5) * res
    ys = b[3] - (np.arange(z.shape[0]) + 0.5) * res
    gen = contour_generator(xs, ys, z)
    out = []
    for lv in range(int(np.ceil(z.min() / step) * step), int(z.max()) + 1, step):
        lines = []
        for ln in gen.lines(lv):
            if len(ln) < 4:
                continue
            ln = ln[::2] if len(ln) > 40 else ln          # cukup halus untuk tampilan, file tetap kecil
            lines.append([round(float(v)) for v in ln.ravel()])
        if lines:
            out.append({"z": lv, "l": lines})
    return out


def read_csv(path):
    if not path.exists():
        return []
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def cacah_formulir(path):
    """id_kebun -> jumlah_durian dari sheet Cacah_Kebun (baris contoh abu-abu dilewati)."""
    if not path.exists():
        return {}
    ws = load_workbook(path)["Cacah_Kebun"]
    head = [c.value for c in ws[1]]
    out = {}
    for r in ws.iter_rows(min_row=2):
        if r[0].font and r[0].font.i and r[0].font.color is not None and r[0].font.color.rgb == "00808080":
            continue
        row = dict(zip(head, (c.value for c in r)))
        if row.get("id_kebun") and row.get("jumlah_durian") not in (None, ""):
            out[str(row["id_kebun"])] = int(row["jumlah_durian"])
    return out


# ---------------------------------------------------------------- data dasar: batas, blok, relief
batas = read_polygons(args.batas)
lon0 = float(np.mean([p[0] for _, r in batas for p in r]))
lat0 = float(np.mean([p[1] for _, r in batas for p in r]))
_, _, CRS = to_utm([lon0], [lat0])
data = {"judul": args.judul, "dibuat": date.today().strftime("%d-%m-%Y"), "crs": CRS, "contoh": args.contoh,
        "batas": [ring_xy(r, CRS) for _, r in batas], "blok": [], "relief": None, "hasil": [], "kebun": [],
        "pohon": {"fusi": [], "yolo": [], "kandidat": []}}

ringkas = {r["blok"]: r for r in read_csv(args.blok_dir / "ringkasan_blok.csv")}
for f in sorted(args.blok_dir.glob("blok_[0-9][0-9].kml")):
    polys = read_polygons(f)
    nama = polys[0][0]
    rings = [ring_xy(ring, CRS) for _, ring in polys]  # satu blok bisa terdiri dari beberapa potongan (mis. Blok 22)
    r = ringkas.get(nama, {})
    data["blok"].append({"nama": nama, "rings": rings, "luas": float(r.get("luas_ha") or sum(map(ring_area_ha, rings))),
                         "elev": [r.get("elev_min_mdpl"), r.get("elev_maks_mdpl")], "diproses": False})
if args.dem.exists():
    data["relief"] = relief(args.dem, CRS)

# ---------------------------------------------------------------- kebun (opsional)
cacah = cacah_formulir(args.formulir)
kebun_rings = []
if args.wilayah and args.wilayah.exists():
    for nama, ring in read_polygons(args.wilayah):
        xy = ring_xy(ring, CRS)
        data["kebun"].append({"nama": nama, "xy": xy, "luas": round(ring_area_ha(xy), 2), "cacah": cacah.get(nama)})
        kebun_rings.append(ring)

# ---------------------------------------------------------------- hasil per blok
hasil_dirs = args.hasil if args.hasil is not None else sorted(
    p.parent for p in Path("outputs").glob("*/info_blok.json")
    if not json.loads(p.read_text(encoding="utf-8")).get("contoh"))  # data sintetis tidak masuk dashboard asli
for hi, d in enumerate(hasil_dirs):
    info_path = d / "info_blok.json"
    info = json.loads(info_path.read_text(encoding="utf-8")) if info_path.exists() else {"nama": d.name}
    nama = info.get("nama", d.name)
    h = {"nama": nama, "ortho": None, "eval": {}, "tanggal": info.get("tanggal")}
    ortho = Path(info["ortho"]) if info.get("ortho") else None
    if ortho and ortho.exists():
        arr, mask, b = raster_to_utm(ortho, CRS, args.maks_px)
        rgb = np.nan_to_num(np.transpose(arr, (1, 2, 0))).clip(0, 255).astype(np.uint8)
        h["ortho"] = {"src": data_uri(Image.fromarray(np.dstack([rgb, mask.astype(np.uint8) * 255]), "RGBA")), "b": b}

    def load(pattern, key, kode=None):
        f = next(iter(sorted(d.glob(pattern))), None)
        if f is None:
            return 0
        lon, lat, props = read_points_geojson(f)
        if not len(lon):
            return 0
        keep = [i for i, p in enumerate(props) if p.get("kelas", args.kelas) == args.kelas]
        lon, lat, props = lon[keep], lat[keep], [props[i] for i in keep]
        x, y, _ = to_utm(lon, lat, CRS)
        kb = np.full(len(lon), -1)
        for ki, ring in enumerate(kebun_rings):
            kb[(kb == -1) & inside(ring, lon, lat)] = ki
        for i, p in enumerate(props):
            kp = kode or p.get("keputusan") or "yolo"
            data["pohon"][key].append([round(float(x[i]), 2), round(float(y[i]), 2), round(float(p.get("confidence") or 0), 3),
                                       p.get("tinggi_m"), p.get("diameter_tajuk_m"),
                                       KEPUTUSAN.index(kp) if kp in KEPUTUSAN else 4, int(kb[i]), hi,
                                       round(float(lon[i]), 7), round(float(lat[i]), 7)])
        return len(keep)

    h["n_fusi"] = load("*_pohon_fusi.geojson", "fusi")
    h["n_yolo"] = load("*_pohon.geojson", "yolo", "yolo")
    h["n_kandidat"] = load("*_kandidat_terlewat.geojson", "kandidat", "kandidat")
    for m in ("fusi", "yolo"):
        ev = {"kebun": read_csv(d / f"evaluasi_{m}" / "evaluasi_kebun.csv"),
              "acuan": read_csv(d / f"evaluasi_{m}" / "evaluasi_titik_acuan.csv"),
              "tinggi": read_csv(d / f"evaluasi_{m}" / "validasi_tinggi_chm.csv")}
        if any(ev.values()):
            h["eval"][m] = ev
    data["hasil"].append(h)
    for bl in data["blok"]:
        if bl["nama"].replace(" ", "_").lower() == nama.lower() or bl["nama"].lower() == nama.lower():
            bl["diproses"] = True

# ---------------------------------------------------------------- tulis HTML
template = (Path(__file__).parent / "dashboard_template.html").read_text(encoding="utf-8")
html = template.replace("/*__DATA__*/null", json.dumps(data, separators=(",", ":"), ensure_ascii=False))
args.out.parent.mkdir(parents=True, exist_ok=True)
args.out.write_text(html, encoding="utf-8")
n = {k: len(v) for k, v in data["pohon"].items()}
print(f"Dashboard: {args.out} ({args.out.stat().st_size / 1e6:.1f} MB)")
print(f"  blok misi {len(data['blok'])}, blok diproses {len(data['hasil'])}, kebun {len(data['kebun'])}, "
      f"titik fusi {n['fusi']}, YOLO {n['yolo']}, kandidat {n['kandidat']}")
