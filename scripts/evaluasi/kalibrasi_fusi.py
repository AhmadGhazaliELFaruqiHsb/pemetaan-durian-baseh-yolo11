"""Kalibrasi parameter fusi YOLO11 + CHM dengan cacah lapangan (grid search).

Parameter yang dicoba:
  --min-tinggi   tinggi minimum pohon durian (puncak_pohon.py dan fusi_yolo_chm.py)
  --rasio-tajuk  diameter tajuk / tinggi, menentukan jendela pencarian puncak (puncak_pohon.py)
  --jarak-pecah  jarak minimum dua puncak dalam satu box agar dipecah (fusi_yolo_chm.py)

Setiap kombinasi dijalankan, lalu jumlah pohon di dalam setiap kebun kalibrasi dibandingkan dengan
cacah lapangan. Kombinasi dengan MAE terkecil dipilih. Kebun berlabel "test" di formulir TIDAK dipakai
untuk memilih parameter; galatnya hanya dilaporkan sebagai uji jujur dari parameter terpilih.

Contoh:
    python scripts/kalibrasi_fusi.py outputs/blok_A/blok_A_tajuk_box.geojson outputs/blok_A/blok_A_dsm_chm.tif
"""
import argparse
import csv
import itertools
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np
from openpyxl import load_workbook

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from geo_utils import inside, read_points_geojson, read_polygons  # noqa: E402

parser = argparse.ArgumentParser()
parser.add_argument("box", type=Path, help="GeoJSON box YOLO (detect_to_geojson.py --save-boxes)")
parser.add_argument("chm", type=Path, help="CHM GeoTIFF (chm.py)")
parser.add_argument("--formulir", type=Path, default=Path("data/lapangan/formulir_lapangan.xlsx"))
parser.add_argument("--batas-dir", type=Path, default=Path("data/lapangan/batas_kebun"))
parser.add_argument("--min-tinggi", type=float, nargs="+", default=[3.0, 5.0, 8.0])
parser.add_argument("--rasio-tajuk", type=float, nargs="+", default=[0.3, 0.4, 0.5])
parser.add_argument("--jarak-pecah", type=float, nargs="+", default=[3.0, 4.0, 5.0])
parser.add_argument("--kelas", default="durian")
parser.add_argument("--min-conf", type=float, default=0.25)
parser.add_argument("--out", type=Path, default=Path("outputs/kalibrasi_fusi"))
args = parser.parse_args()

# kebun dari formulir (baris contoh abu-abu dilewati)
ws = load_workbook(args.formulir)["Cacah_Kebun"]
header = [c.value for c in ws[1]]
kebun = []
for r in ws.iter_rows(min_row=2):
    if r[0].font and r[0].font.i and r[0].font.color is not None and r[0].font.color.rgb == "00808080":
        continue
    row = dict(zip(header, (c.value for c in r)))
    if row.get("jumlah_durian") in (None, "") or not row.get("file_batas_kebun"):
        continue
    batas = args.batas_dir / str(row["file_batas_kebun"])
    if not batas.exists():
        print(f"lewati {row['id_kebun']}: {batas} tidak ada")
        continue
    kebun.append({"id": row["id_kebun"], "lapangan": int(row["jumlah_durian"]), "rings": [r for _, r in read_polygons(batas)],
                  "test": str(row.get("dipakai_untuk") or "").lower() == "test"})
kal = [k for k in kebun if not k["test"]]
uji = [k for k in kebun if k["test"]]
if not kal:
    raise SystemExit("Butuh minimal 1 kebun cacah yang BUKAN 'test' (kolom dipakai_untuk) untuk kalibrasi.")
print(f"Kebun kalibrasi: {[k['id'] for k in kal]} | kebun test (hanya dilaporkan): {[k['id'] for k in uji]}")

S = Path(__file__).resolve().parents[1] / "pipeline"
py = sys.executable


def count_in(kebun_list, pts):
    lon, lat, props = read_points_geojson(pts)
    out = []
    for k in kebun_list:
        m = np.zeros(len(lon), bool)
        for ring in k["rings"]:
            m |= inside(ring, lon, lat)
        out.append(int(m.sum()))
    return out


rows = []
combos = list(itertools.product(args.min_tinggi, args.rasio_tajuk, args.jarak_pecah))
with tempfile.TemporaryDirectory() as tmp:
    tmp = Path(tmp)
    puncak_cache = {}
    for n, (mt, rt, jp) in enumerate(combos, 1):
        key = (mt, rt)
        if key not in puncak_cache:
            p = tmp / f"puncak_{mt}_{rt}.geojson"
            subprocess.run([py, S / "puncak_pohon.py", args.chm, "--min-tinggi", str(mt), "--rasio-tajuk", str(rt),
                            "--out", p], check=True, capture_output=True)
            puncak_cache[key] = p
        od = tmp / f"fusi_{n}"
        subprocess.run([py, S / "fusi_yolo_chm.py", args.box, puncak_cache[key], args.chm, "--min-tinggi", str(mt),
                        "--jarak-pecah", str(jp), "--kelas-durian", args.kelas, "--min-conf", str(args.min_conf),
                        "--out", od], check=True, capture_output=True)
        fused = next(od.glob("*_pohon_fusi.geojson"))
        c_kal = count_in(kal, fused)
        err = np.array(c_kal) - np.array([k["lapangan"] for k in kal])
        row = {"min_tinggi": mt, "rasio_tajuk": rt, "jarak_pecah": jp, "MAE_kalibrasi": round(float(np.mean(np.abs(err))), 2),
               "galat_total_kalibrasi": int(err.sum()), "_fused": fused}
        if uji:
            c_uji = count_in(uji, fused)
            row["MAE_test"] = round(float(np.mean(np.abs(np.array(c_uji) - [k["lapangan"] for k in uji]))), 2)
        rows.append(row)
        print(f"\r{n}/{len(combos)} kombinasi", end="")
    print()

    rows.sort(key=lambda r: (r["MAE_kalibrasi"], abs(r["galat_total_kalibrasi"])))
    best = rows[0]
    args.out.mkdir(parents=True, exist_ok=True)
    fields = [k for k in rows[0] if not k.startswith("_")]
    with open(args.out / "kalibrasi_fusi.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)

print(f"\n5 kombinasi terbaik (urut MAE kebun kalibrasi):")
print(f"{'min_tinggi':>10} {'rasio_tajuk':>11} {'jarak_pecah':>11} {'MAE_kal':>8} {'galat_tot':>9}" + (f" {'MAE_test':>8}" if uji else ""))
for r in rows[:5]:
    print(f"{r['min_tinggi']:>10g} {r['rasio_tajuk']:>11g} {r['jarak_pecah']:>11g} {r['MAE_kalibrasi']:>8} "
          f"{r['galat_total_kalibrasi']:>+9}" + (f" {r['MAE_test']:>8}" if uji else ""))
print(f"\nParameter terpilih: --min-tinggi {best['min_tinggi']:g} --rasio-tajuk {best['rasio_tajuk']:g} "
      f"--jarak-pecah {best['jarak_pecah']:g}")
print("Pakai di proses_blok.py dengan opsi yang sama. Laporkan MAE_test sebagai kinerja pada kebun yang tidak dipakai kalibrasi.")
print(f"Tabel lengkap: {args.out / 'kalibrasi_fusi.csv'}")
