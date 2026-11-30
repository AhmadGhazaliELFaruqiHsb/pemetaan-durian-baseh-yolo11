"""Satu perintah untuk satu blok: deteksi YOLO11 -> CHM -> puncak pohon -> fusi -> evaluasi -> peta & rekap.

Masukan minimal: orthomosaic + model. Kalau DSM (dan DTM) ada, metode fusi YOLO11 + CHM ikut dijalankan
dan menjadi hasil utama; kalau tidak, hasil YOLO saja yang dipakai. Evaluasi lapangan dijalankan kalau
formulir lapangan berisi data cacah kebun atau titik acuan.

Keluaran semuanya di outputs/<nama>/:
    <nama>_pohon.geojson         YOLO saja (pembanding, cara kelompok capstone sebelumnya)
    <nama>_pohon_fusi.geojson    fusi YOLO11 + CHM (hasil utama)
    <nama>_dsm_chm.tif, *_puncak.geojson, *_kandidat_terlewat.geojson
    evaluasi_yolo/, evaluasi_fusi/, rekap/ (peta PNG/PDF, Excel, KML)

Contoh:
    python scripts/pipeline/proses_blok.py data/orthomosaic/blok_A.tif --model runs/train/durian/weights/best.pt \
        --dsm data/orthomosaic/blok_A_dsm.tif --dtm data/orthomosaic/blok_A_dtm.tif \
        --batas data/lapangan/batas_desa_baseh.kml --wilayah data/lapangan/batas_kebun_semua.kml
"""
import argparse
import json
import subprocess
import sys
from datetime import date
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("ortho", type=Path, help="orthomosaic GeoTIFF blok")
parser.add_argument("--model", required=True, help="bobot YOLO11 hasil training (best.pt)")
parser.add_argument("--dsm", type=Path, default=None, help="DSM GeoTIFF dari WebODM")
parser.add_argument("--dtm", type=Path, default=None, help="DTM GeoTIFF dari WebODM (tanpa ini: --tanpa-dtm)")
parser.add_argument("--nama", default=None, help="nama blok (default: nama file orthomosaic)")
parser.add_argument("--conf", type=float, default=0.25)
parser.add_argument("--tile", type=int, default=1024)
parser.add_argument("--min-tinggi", type=float, default=5.0, help="parameter fusi (lihat kalibrasi_fusi.py)")
parser.add_argument("--rasio-tajuk", type=float, default=0.4, help="parameter puncak pohon")
parser.add_argument("--jarak-pecah", type=float, default=4.0, help="parameter fusi")
parser.add_argument("--batas", type=Path, default=None, help="batas desa KML/GeoJSON untuk rekap")
parser.add_argument("--wilayah", type=Path, default=None, help="poligon kebun/dusun untuk rekap")
parser.add_argument("--formulir", type=Path, default=Path("data/lapangan/formulir_lapangan.xlsx"))
parser.add_argument("--batas-kebun", type=Path, default=Path("data/lapangan/batas_kebun"))
parser.add_argument("--judul", default=None, help="judul peta")
parser.add_argument("--kelas", default="durian", help="nama kelas yang dihitung (sesuai data.yaml)")
parser.add_argument("--tanpa-dashboard", action="store_true", help="jangan perbarui outputs/dashboard (dipakai uji otomatis)")
args = parser.parse_args()

nama = args.nama or args.ortho.stem
out = Path("outputs") / nama
out.mkdir(parents=True, exist_ok=True)
# info untuk dashboard/buat_dashboard.py (mencari semua outputs/*/info_blok.json)
(out / "info_blok.json").write_text(json.dumps({
    "nama": nama, "ortho": str(args.ortho.resolve()), "dsm": str(args.dsm.resolve()) if args.dsm else None,
    "dtm": str(args.dtm.resolve()) if args.dtm else None, "model": str(args.model),
    "tanggal": date.today().isoformat()}, indent=2), encoding="utf-8")
py = sys.executable
S = Path(__file__).parent
ROOT = Path(__file__).resolve().parents[2]
EVAL = ROOT / "scripts" / "evaluasi"
DASH = ROOT / "dashboard"


def run(step, cmd, wajib=True):
    print(f"\n{'=' * 70}\n[{step}] {' '.join(str(c) for c in cmd[1:])}\n{'=' * 70}", flush=True)
    r = subprocess.run([str(c) for c in cmd])
    if r.returncode != 0:
        msg = f"Langkah '{step}' gagal (kode {r.returncode})."
        if wajib:
            raise SystemExit(msg + " Proses dihentikan.")
        print(msg + " Dilewati.")
    return r.returncode == 0


# 1. deteksi YOLO11 pada orthomosaic
run("1 Deteksi YOLO11", [py, S / "detect_to_geojson.py", args.ortho, "--model", args.model, "--conf", args.conf,
                         "--tile", args.tile, "--save-boxes", "--out", out])
yolo_pts = out / f"{args.ortho.stem}_pohon.geojson"
boxes = out / f"{args.ortho.stem}_tajuk_box.geojson"
hasil = {"YOLO saja": yolo_pts}

# 2-4. CHM -> puncak -> fusi
if args.dsm:
    chm = out / f"{nama}_dsm_chm.tif"
    chm_cmd = [py, S / "chm.py", args.dsm, "--out", chm] + (["--dtm", args.dtm] if args.dtm else ["--tanpa-dtm"])
    run("2 CHM", chm_cmd)
    puncak = out / f"{nama}_dsm_chm_puncak.geojson"
    run("3 Puncak pohon", [py, S / "puncak_pohon.py", chm, "--min-tinggi", args.min_tinggi,
                           "--rasio-tajuk", args.rasio_tajuk, "--out", puncak])
    run("4 Fusi YOLO11 + CHM", [py, S / "fusi_yolo_chm.py", boxes, puncak, chm, "--min-tinggi", args.min_tinggi,
                                "--jarak-pecah", args.jarak_pecah, "--min-conf", args.conf,
                                "--kelas-durian", args.kelas, "--out", out])
    hasil["Fusi YOLO11 + CHM"] = out / f"{args.ortho.stem}_pohon_fusi.geojson"
else:
    print("\n(DSM tidak diberikan: langkah CHM dan fusi dilewati, hasil utama = YOLO saja)")

# 5. evaluasi lapangan untuk kedua metode (kalau formulir ada)
if args.formulir.exists():
    for label, path in hasil.items():
        sub = "evaluasi_fusi" if "Fusi" in label else "evaluasi_yolo"
        cmd = [py, EVAL / "evaluasi_lapangan.py", path, "--formulir", args.formulir, "--batas-dir", args.batas_kebun,
               "--kelas", args.kelas, "--out", out / sub]
        if args.dsm:
            cmd += ["--chm", out / f"{nama}_dsm_chm.tif"]
        run(f"5 Evaluasi ({label})", cmd, wajib=False)

# 6. peta & rekap dari hasil utama
utama = hasil.get("Fusi YOLO11 + CHM", yolo_pts)
cmd = [py, S / "rekap_peta.py", utama, "--ortho", args.ortho, "--kelas", args.kelas, "--out", out / "rekap"]
if args.batas:
    cmd += ["--batas", args.batas]
if args.wilayah:
    cmd += ["--wilayah", args.wilayah]
if args.judul:
    cmd += ["--judul", args.judul]
run("6 Peta & rekap", cmd)

# 7. dashboard desa diperbarui dengan semua blok yang sudah diproses (outputs/*/info_blok.json)
if not args.tanpa_dashboard:
    dash = [py, DASH / "buat_dashboard.py", "--formulir", args.formulir]
    if args.wilayah:
        dash += ["--wilayah", args.wilayah]
    run("7 Dashboard", dash, wajib=False)

print(f"\nSelesai. Semua hasil blok '{nama}' ada di {out}")
print(f"  {'Dashboard desa':20s}: outputs/dashboard/dashboard_baseh.html")
for label, path in hasil.items():
    print(f"  {label:20s}: {path}")
print(f"  {'Peta & rekap':20s}: {out / 'rekap'}")
