"""Evaluasi hasil deteksi terhadap data lapangan (CD-1 kebutuhan 6; dasar ukur spesifikasi CD-2).

Dua evaluasi, keduanya memakai formulir data/lapangan/formulir_lapangan.xlsx:
  1. Cacah kebun (sheet Cacah_Kebun): jumlah pohon terdeteksi di dalam batas kebun dibandingkan
     dengan hitungan manual -> galat per kebun, MAE, MAPE.
     Batas kebun = file KML/GeoJSON di kolom file_batas_kebun (relatif terhadap --batas-dir).
  2. Titik acuan (sheet Titik_Acuan): apakah ada deteksi di dekat setiap pohon acuan.
     - durian acuan yang punya deteksi dalam radius -> terdeteksi (recall titik acuan)
     - pohon non-durian yang punya deteksi dalam radius -> salah deteksi (false positive)
     Radius default = max(--radius, 0,5 x diameter tajuk tercatat), karena GPS HP di bawah tajuk
     bisa meleset beberapa meter.
  3. Tinggi CHM (opsional, --chm): tinggi maksimum CHM di sekitar setiap pohon acuan dibandingkan dengan
     tinggi yang diukur di lapangan (kolom tinggi_m) -> bias, MAE, RMSE. Ini bukti CHM bisa dipercaya.

Contoh:
    python scripts/evaluasi_lapangan.py outputs/blok_A_pohon.geojson --batas-dir data/lapangan/batas_kebun
"""
import argparse
import csv
import sys
from pathlib import Path

import numpy as np
import rasterio
from openpyxl import load_workbook
from rasterio.warp import transform as reproject_points
from rasterio.windows import from_bounds

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from geo_utils import inside, read_points_geojson, read_polygons, to_utm  # noqa: E402

parser = argparse.ArgumentParser()
parser.add_argument("deteksi", type=Path, nargs="+", help="GeoJSON titik pohon (keluaran detect_to_geojson.py)")
parser.add_argument("--formulir", type=Path, default=Path("data/lapangan/formulir_lapangan.xlsx"))
parser.add_argument("--batas-dir", type=Path, default=Path("data/lapangan/batas_kebun"))
parser.add_argument("--radius", type=float, default=3.0, help="radius minimum pencocokan titik acuan (m)")
parser.add_argument("--min-conf", type=float, default=0.0, help="abaikan deteksi di bawah confidence ini")
parser.add_argument("--kelas", default="durian", help="hanya titik berkelas ini (properti 'kelas')")
parser.add_argument("--chm", type=Path, default=None, help="CHM GeoTIFF untuk validasi tinggi pohon acuan")
parser.add_argument("--radius-chm", type=float, default=2.5,
                    help="radius (m) pencarian puncak CHM di sekitar titik GPS pohon acuan")
parser.add_argument("--out", type=Path, default=Path("outputs/evaluasi"))
args = parser.parse_args()


def read_sheet(wb, name):
    """Baca sheet formulir sebagai list of dict, melewati baris contoh (huruf abu-abu miring) dan baris kosong."""
    ws = wb[name]
    header = [c.value for c in ws[1]]
    rows = []
    for r in ws.iter_rows(min_row=2):
        if all(c.value in (None, "") for c in r):
            continue
        if r[0].font and r[0].font.i and r[0].font.color is not None and r[0].font.color.rgb == "00808080":
            continue  # baris CONTOH dari buat_formulir.py
        rows.append(dict(zip(header, (c.value for c in r))))
    return rows


# deteksi dari satu atau beberapa orthomosaic digabung
lons, lats = [], []
for path in args.deteksi:
    lon, lat, props = read_points_geojson(path)
    keep = np.array([(p.get("confidence") or 0) >= args.min_conf and p.get("kelas", args.kelas) == args.kelas
                     for p in props], bool)
    lons.append(lon[keep])
    lats.append(lat[keep])
det_lon, det_lat = np.concatenate(lons), np.concatenate(lats)
det_x, det_y, crs = to_utm(det_lon, det_lat)
print(f"Deteksi: {len(det_lon)} titik dari {len(args.deteksi)} file ({crs})")

wb = load_workbook(args.formulir)
args.out.mkdir(parents=True, exist_ok=True)

# 1. cacah kebun
kebun_rows = []
for k in read_sheet(wb, "Cacah_Kebun"):
    if k.get("jumlah_durian") in (None, "") or not k.get("file_batas_kebun"):
        print(f"  lewati kebun {k.get('id_kebun')}: jumlah_durian atau file_batas_kebun kosong")
        continue
    batas = args.batas_dir / str(k["file_batas_kebun"])
    if not batas.exists():
        print(f"  lewati kebun {k['id_kebun']}: {batas} tidak ada")
        continue
    mask = np.zeros(len(det_lon), bool)
    for _, ring in read_polygons(batas):
        mask |= inside(ring, det_lon, det_lat)
    lapangan = int(k["jumlah_durian"])
    sistem = int(mask.sum())
    kebun_rows.append({"id_kebun": k["id_kebun"], "pemilik": k.get("pemilik") or "", "lapangan": lapangan,
                       "sistem": sistem, "selisih": sistem - lapangan,
                       "galat_pct": round(100 * (sistem - lapangan) / lapangan, 1) if lapangan else None,
                       "dipakai_untuk": k.get("dipakai_untuk") or ""})

if kebun_rows:
    print(f"\n=== 1. Jumlah pohon per kebun (sistem vs cacah lapangan) ===")
    print(f"{'kebun':10} {'lapangan':>9} {'sistem':>7} {'selisih':>8} {'galat':>8}")
    for r in kebun_rows:
        galat = f"{r['galat_pct']:+.1f}%" if r["galat_pct"] is not None else "-"
        print(f"{r['id_kebun']:10} {r['lapangan']:>9} {r['sistem']:>7} {r['selisih']:>+8} {galat:>8}")
    lap = np.array([r["lapangan"] for r in kebun_rows], float)
    sis = np.array([r["sistem"] for r in kebun_rows], float)
    mae = np.mean(np.abs(sis - lap))
    valid = lap > 0
    mape = 100 * np.mean(np.abs(sis[valid] - lap[valid]) / lap[valid]) if valid.any() else float("nan")
    total_err = 100 * (sis.sum() - lap.sum()) / lap.sum() if lap.sum() else float("nan")
    print(f"MAE {mae:.2f} pohon/kebun | MAPE {mape:.1f}% | galat total {total_err:+.1f}% "
          f"({int(sis.sum())} vs {int(lap.sum())} pohon)")
    if any(r["dipakai_untuk"] != "test" for r in kebun_rows):
        print("Catatan: kebun yang bukan 'test' mungkin ikut data latih -> hasilnya terlalu optimistis.")
    with open(args.out / "evaluasi_kebun.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(kebun_rows[0]))
        w.writeheader()
        w.writerows(kebun_rows)
else:
    print("\n(1) Tidak ada kebun yang bisa dievaluasi.")

# 2. titik acuan
acuan = [a for a in read_sheet(wb, "Titik_Acuan") if a.get("lat") not in (None, "") and a.get("lon") not in (None, "")]
if acuan:
    ax, ay, _ = to_utm([float(a["lon"]) for a in acuan], [float(a["lat"]) for a in acuan], crs)
    rows = []
    for a, x, y in zip(acuan, ax, ay):
        r = max(args.radius, 0.5 * float(a.get("diameter_tajuk_m") or 0))
        d = np.hypot(det_x - x, det_y - y) if len(det_x) else np.array([np.inf])
        jarak = float(d.min())
        rows.append({"id": a["id"], "jenis_pohon": a.get("jenis_pohon") or "", "radius_m": round(r, 1),
                     "jarak_deteksi_terdekat_m": round(jarak, 2), "ada_deteksi": jarak <= r})
    durian = [r for r in rows if str(r["jenis_pohon"]).lower() == "durian"]
    lain = [r for r in rows if str(r["jenis_pohon"]).lower() != "durian"]
    print(f"\n=== 2. Titik acuan ===")
    if durian:
        hit = [r for r in durian if r["ada_deteksi"]]
        print(f"Durian acuan terdeteksi : {len(hit)}/{len(durian)} ({len(hit) / len(durian):.0%})")
        print(f"  jarak deteksi ke titik GPS: median {np.median([r['jarak_deteksi_terdekat_m'] for r in hit]):.2f} m"
              if hit else "  tidak ada yang terdeteksi")
        miss = [r["id"] for r in durian if not r["ada_deteksi"]]
        if miss:
            print(f"  terlewat: {', '.join(map(str, miss))}")
    if lain:
        fp = [r for r in lain if r["ada_deteksi"]]
        print(f"Non-durian ikut terdeteksi (salah): {len(fp)}/{len(lain)}"
              + (f" -> {', '.join(f'{r['id']} ({r['jenis_pohon']})' for r in fp)}" if fp else ""))
    with open(args.out / "evaluasi_titik_acuan.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
else:
    print("\n(2) Sheet Titik_Acuan masih kosong.")

# 3. validasi tinggi CHM terhadap tinggi pohon acuan yang diukur di lapangan
if args.chm:
    tinggi = [a for a in acuan if a.get("tinggi_m") not in (None, "")]
    if not tinggi:
        print("\n(3) Belum ada pohon acuan dengan kolom tinggi_m terisi.")
    else:
        with rasterio.open(args.chm) as src:
            cx, cy = reproject_points("EPSG:4326", src.crs, [float(a["lon"]) for a in tinggi],
                                      [float(a["lat"]) for a in tinggi])
            rows3 = []
            for a, x, y in zip(tinggi, cx, cy):
                r = args.radius_chm
                win = from_bounds(x - r, y - r, x + r, y + r, src.transform).round_offsets().round_lengths()
                arr = src.read(1, window=win, boundless=True, fill_value=np.nan).astype(float)
                # hanya piksel di dalam lingkaran radius (GPS HP bisa meleset, puncak tajuk jarang tepat di titik)
                rr, cc = np.mgrid[0:arr.shape[0], 0:arr.shape[1]]
                wtf = src.window_transform(win)
                px, py = wtf * (cc + 0.5, rr + 0.5)
                arr[np.hypot(px - x, py - y) > r] = np.nan
                h_chm = float(np.nanmax(arr)) if np.isfinite(arr).any() else np.nan
                h_lap = float(a["tinggi_m"])
                rows3.append({"id": a["id"], "jenis_pohon": a.get("jenis_pohon") or "", "tinggi_lapangan_m": h_lap,
                              "tinggi_chm_m": round(h_chm, 2), "selisih_m": round(h_chm - h_lap, 2)})
        d = np.array([r["selisih_m"] for r in rows3], float)
        ok = np.isfinite(d)
        print(f"\n=== 3. Validasi tinggi CHM ({ok.sum()} pohon acuan) ===")
        if ok.any():
            print(f"Bias (CHM - lapangan) {np.mean(d[ok]):+.2f} m | MAE {np.mean(np.abs(d[ok])):.2f} m | "
                  f"RMSE {np.sqrt(np.mean(d[ok] ** 2)):.2f} m")
            print("Bias negatif besar = CHM terlalu rendah (DTM terlalu tinggi atau puncak tidak terekam DSM).")
        if (~ok).any():
            print(f"  di luar CHM / nodata: {', '.join(str(r['id']) for r, v in zip(rows3, ok) if not v)}")
        with open(args.out / "validasi_tinggi_chm.csv", "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows3[0]))
            w.writeheader()
            w.writerows(rows3)
print(f"\nKeluaran: {args.out}")
