"""Uji otomatis seluruh pipeline dengan data sintetis (tidak butuh data lapangan).

Jalankan dari folder proyek setiap kali ada skrip yang diubah:
    python tests/jalankan_uji.py            (semua uji, ± 5-10 menit)
    python tests/jalankan_uji.py --cepat    (lewati uji yang lama: real-time, proses_blok, kalibrasi)
    python tests/jalankan_uji.py --hanya fusi deteksi

Setiap uji membuat data sintetis dengan jawaban yang sudah diketahui, menjalankan skrip seperti pengguna
menjalankannya, lalu memeriksa hasilnya. Hasil akhir: tabel LULUS/GAGAL. Kode keluar 1 jika ada yang gagal.
"""
import argparse
import csv
import json
import math
import subprocess
import sys
import tempfile
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts" / "common"))
sys.path.insert(0, str(ROOT / "tests"))

import numpy as np  # noqa: E402
from rasterio.warp import transform  # noqa: E402

import data_sintetis as ds  # noqa: E402

PY = sys.executable
SC = ROOT / "scripts"
DASH = ROOT / "dashboard"
FORMULIR = ROOT / "data/lapangan/formulir_lapangan.xlsx"
ORTHO = ROOT / "data/orthomosaic/uji_sintetis.tif"


def resolve_script(script):
    for base in (ROOT, DASH, SC):
        direct = base / script
        if direct.exists():
            return direct
    matches = list(SC.rglob(script))
    if len(matches) == 1:
        return matches[0]
    raise FileNotFoundError(f"Skrip tidak ditemukan: {script}")


def run(script, *args, cwd=ROOT):
    r = subprocess.run([PY, str(resolve_script(script)), *map(str, args)], cwd=cwd, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise AssertionError(f"{script} gagal (kode {r.returncode}):\n{(r.stdout + r.stderr)[-1500:]}")
    return r.stdout


def siapkan_dasar():
    if not FORMULIR.exists():
        run("buat_formulir.py")
    if not ORTHO.exists():
        run("make_test_ortho.py")


# ---------------------------------------------------------------- uji per skrip
def uji_tiling(T):
    run("tile_orthomosaic.py", ORTHO, "--out", T / "tiles")
    idx = json.loads((T / "tiles/uji_sintetis/tiles_index.json").read_text())
    assert len(idx["tiles"]) == 16, f"harap 16 tile, dapat {len(idx['tiles'])}"
    return "16 tile + tiles_index.json"


def uji_deteksi(T):
    run("detect_to_geojson.py", ORTHO, "--model", "models/yolo11n.pt", "--classes", "5", "--save-boxes", "--out", T / "det")
    pts = [(float(r["x"]), float(r["y"])) for r in csv.DictReader(open(T / "det/uji_sintetis_pohon.csv"))]
    gt = ds.ground_truth_ortho(ROOT / "data/orthomosaic/uji_sintetis_ground_truth.csv")
    assert len(pts) == len(gt), f"harap {len(gt)} objek (duplikat tepi tile digabung), dapat {len(pts)}"
    d = max(min(math.dist(g, p) for p in pts) for g in gt)
    # 0,6 m adalah posisi bus di dalam fotonya sendiri, bukan galat konversi koordinat
    assert d < 1.0, f"jarak titik ke posisi asli maks {d:.2f} m (batas 1 m)"
    return f"{len(pts)} objek, jarak maks {d:.2f} m"


def uji_split_dan_konsistensi(T):
    if not (T / "tiles/uji_sintetis").exists():
        uji_tiling(T)
    idx = json.loads((T / "tiles/uji_sintetis/tiles_index.json").read_text())
    POS = [(100, 100), (650, 150), (900, 900), (1450, 700), (2100, 300), (300, 1600), (1700, 1650), (2400, 2400), (1000, 2300)]
    for who in "AB":
        d = T / f"labels_{who}/uji_sintetis"
        d.mkdir(parents=True, exist_ok=True)
        dropped = False
        for t in idx["tiles"]:
            lines = []
            for x, y in POS:
                x0, y0 = max(x, t["col"]), max(y, t["row"])
                x1, y1 = min(x + 300, t["col"] + t["width"]), min(y + 400, t["row"] + t["height"])
                if x1 <= x0 or y1 <= y0 or (x1 - x0) * (y1 - y0) < 0.3 * 300 * 400:
                    continue
                if who == "B" and not dropped:
                    dropped = True
                    continue
                tw, th = t["width"], t["height"]
                lines.append(f"0 {((x0 + x1) / 2 - t['col']) / tw:.6f} {((y0 + y1) / 2 - t['row']) / th:.6f} "
                             f"{(x1 - x0) / tw:.6f} {(y1 - y0) / th:.6f}")
            (d / (Path(t["file"]).stem + ".txt")).write_text("\n".join(lines))
    run("split_by_area.py", "--tiles", T / "tiles", "--labels", T / "labels_A", "--out", T / "ds", "--group", "grid",
        "--cell", "30")
    splits = {s: {p.stem for p in (T / f"ds/images/{s}").glob("*.jpg")} for s in ("train", "val", "test")}
    assert not (splits["train"] & splits["test"]) and not (splits["train"] & splits["val"]), "tile ada di dua split"
    bounds = {Path(t["file"]).stem: t["bounds"] for t in idx["tiles"]}
    for a, b in [("train", "test"), ("train", "val"), ("val", "test")]:
        for i in splits[a]:
            for j in splits[b]:
                bi, bj = bounds[i], bounds[j]
                overlap = min(bi[2], bj[2]) > max(bi[0], bj[0]) and min(bi[3], bj[3]) > max(bi[1], bj[1])
                assert not overlap, f"tile {a} {i} tumpang tindih dengan tile {b} {j} (bocor)"
    out = run("compare_annotations.py", T / "labels_A/uji_sintetis", T / "labels_B/uji_sintetis")
    assert "Recall 0.95" in out or "Recall 0.9" in out, "cek konsistensi tidak mendeteksi box yang hilang"
    return f"train/val/test = {len(splits['train'])}/{len(splits['val'])}/{len(splits['test'])}, tanpa tumpang tindih"


def uji_cek_foto(T):
    bad = ds.foto_dji(T / "foto")
    run("cek_foto_drone.py", T / "foto", "--out", T / "cek")
    warn = {r["file"]: r["warn"] for r in csv.DictReader(open(T / "cek/foto/foto_foto.csv", encoding="utf-8"))}
    for f, jenis in bad.items():
        assert warn.get(f), f"{f} ({jenis}) tidak terdeteksi bermasalah"
    extra = [f for f, w in warn.items() if w and f not in bad]
    assert not extra, f"peringatan palsu: {extra}"
    return f"{len(bad)} foto bermasalah tertangkap, 0 peringatan palsu"


def uji_video_srt(T):
    track = ds.video_srt(T / "video")
    run("video_ke_frame_geotag.py", T / "video/DJI_0001.MP4", "--every-m", 5, "--f35", 85)
    rows = list(csv.DictReader(open(T / "video/frames_DJI_0001/frames.csv", encoding="utf-8")))
    jarak = [float(r["jarak_dari_sebelumnya_m"]) for r in rows[1:]]
    assert 15 <= len(rows) <= 25, f"jumlah frame {len(rows)} tidak wajar untuk lintasan {track:.0f} m"
    assert sum(4.5 <= j <= 6 for j in jarak) >= len(jarak) - 2, f"jarak antarframe tidak ~5 m: {jarak}"
    run("cek_foto_drone.py", T / "video/frames_DJI_0001", "--out", T / "cek")
    return f"{len(rows)} frame bergeotag tiap ~5 m"


def uji_gcp(T):
    if not (T / "foto").exists():
        ds.foto_dji(T / "foto")
    x0, y0 = ds.origin_utm()
    (lon, lat), = ds.to_lonlat([x0 + 52], [y0 + 50])  # tepat di tengah salah satu foto jalur ke-2
    ds.isi_formulir(FORMULIR, T / "f_gcp.xlsx", {"GCP": [["G1", "GCP", "2026-11-06", "uji", lat, lon, 310, "RTK", 0.03],
                                                         ["C1", "CP", "2026-11-06", "uji", lat, lon, 310, "RTK", 0.03]]})
    run("buat_gcp_list.py", T / "foto", "--blok", "uji", "--formulir", T / "f_gcp.xlsx", "--out", T / "gcp")
    lines = (T / "gcp/uji_gcp_list_PERKIRAAN.txt").read_text().splitlines()
    assert lines[0].startswith("EPSG:327"), "baris pertama harus CRS"
    g1 = [l.split() for l in lines[1:] if l.endswith(" G1")]
    assert g1 and (int(g1[0][3]), int(g1[0][4])) == (200, 150), f"G1 harus di tengah foto (200,150): {g1[:1]}"
    assert any(l.endswith("CHK-C1") for l in lines), "CP harus berlabel CHK-"
    return f"G1 di {len(g1)} foto, piksel tengah benar, CP berlabel CHK-"


def uji_fusi(T):
    info = ds.chm_kebun(T / "chm")
    run("chm.py", T / "chm/uji_dsm.tif", "--dtm", T / "chm/uji_dtm.tif")
    run("puncak_pohon.py", T / "chm/uji_dsm_chm.tif")
    run("fusi_yolo_chm.py", T / "chm/uji_tajuk_box.geojson", T / "chm/uji_dsm_chm_puncak.geojson",
        T / "chm/uji_dsm_chm.tif", "--out", T / "chm/out")
    fus = json.loads((T / "chm/out/uji_pohon_fusi.geojson").read_text())["features"]
    kand = json.loads((T / "chm/out/uji_kandidat_terlewat.geojson").read_text())["features"]
    assert len(fus) == info["fusi_harapan"], f"fusi harap {info['fusi_harapan']}, dapat {len(fus)}"
    assert len(kand) == info["kandidat_harapan"], f"kandidat harap {info['kandidat_harapan']}, dapat {len(kand)}"
    xy = [(f["properties"]["x"], f["properties"]["y"]) for f in fus]
    dekat = sum(min(math.dist(p, q) for p in xy) < 0.5 for q in info["durian_xy"])
    assert dekat >= 15, f"hanya {dekat}/16 durian punya titik fusi < 0,5 m"
    # tanpa DTM (tanah diperkirakan dari DSM) harus memberi hasil yang sama pada lereng 30%
    run("chm.py", T / "chm/uji_dsm.tif", "--tanpa-dtm", "--out", T / "chm/chm2.tif")
    run("puncak_pohon.py", T / "chm/chm2.tif")
    run("fusi_yolo_chm.py", T / "chm/uji_tajuk_box.geojson", T / "chm/chm2_puncak.geojson", T / "chm/chm2.tif",
        "--out", T / "chm/out2")
    n2 = len(json.loads((T / "chm/out2/uji_pohon_fusi.geojson").read_text())["features"])
    assert n2 == info["fusi_harapan"], f"mode --tanpa-dtm: harap {info['fusi_harapan']}, dapat {n2}"
    return f"YOLO {info['box_yolo_durian']} box -> fusi {len(fus)} pohon (asli 16), {dekat}/16 posisi < 0,5 m"


def uji_evaluasi(T):
    if not (T / "chm/out/uji_pohon_fusi.geojson").exists():
        uji_fusi(T)
    pk = json.loads((T / "chm/uji_dsm_chm_puncak.geojson").read_text())["features"][:6]
    rows = []
    for i, f in enumerate(pk, 1):
        (lon, lat), = ds.to_lonlat([f["properties"]["x"] + 0.7], [f["properties"]["y"] - 0.7])
        rows.append([f"A{i:03d}", "2026-11-06", "uji", lat, lon, 4, "durian", "", "", 8, f["properties"]["tinggi_m"] - 1.0])
    x0, y0 = ds.origin_utm()
    ds.kml(T / "K1.kml", [("K1", ds.to_lonlat([x0, x0 + 60, x0 + 60, x0, x0], [y0, y0, y0 - 120, y0 - 120, y0]))])
    ds.isi_formulir(FORMULIR, T / "f_eval.xlsx", {"Titik_Acuan": rows,
                                                  "Cacah_Kebun": [["K1", "", "", "", "K1.kml", 7200, 7, 0, 0, "", "", "test", ""]]})
    out = run("evaluasi_lapangan.py", T / "chm/out/uji_pohon_fusi.geojson", "--formulir", T / "f_eval.xlsx",
              "--batas-dir", T, "--chm", T / "chm/uji_dsm_chm.tif", "--out", T / "eval")
    assert "Durian acuan terdeteksi : 6/6" in out, "titik acuan tidak terdeteksi semua"
    bias = float(out.split("Bias (CHM - lapangan) ")[1].split(" m")[0])
    assert 0.5 <= bias <= 1.6, f"bias CHM harap ~+1 m, dapat {bias}"
    assert "K1" in out, "evaluasi kebun tidak jalan"
    return f"acuan 6/6, bias tinggi CHM {bias:+.2f} m (disisipkan +1 m)"


def uji_ketelitian(T):
    x0, y0 = ds.origin_utm()
    cps = [(x0 + 10, y0 - 10), (x0 + 80, y0 - 10), (x0 + 45, y0 - 45), (x0 + 10, y0 - 80), (x0 + 80, y0 - 80)]
    rows = []
    for i, (x, y) in enumerate(cps, 1):
        (lon, lat), = ds.to_lonlat([x], [y])
        rows.append([f"C{i}", "CP", "2026-11-06", "uji", lat, lon, 300.0, "RTK", 0.03])
    ds.isi_formulir(FORMULIR, T / "f_cp.xlsx", {"GCP": rows})
    with open(T / "cp_peta.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "x", "y"])
        for i, (x, y) in enumerate(cps, 1):
            w.writerow([f"C{i}", x + 0.30, y - 0.40])  # pergeseran 0,5 m
    out = run("uji_ketelitian.py", T / "cp_peta.csv", "--crs", ds.CRS, "--formulir", T / "f_cp.xlsx", "--out", T / "eval")
    ce90 = float(out.split("CE90 (horizontal, 90%) = ")[1].split(" m")[0])
    assert abs(ce90 - 1.5175 * 0.5) < 0.02, f"CE90 harap {1.5175 * 0.5:.3f}, dapat {ce90}"
    return f"CE90 {ce90:.3f} m (teori 0,759 m)"


def uji_rekap(T):
    if not (T / "det/uji_sintetis_pohon.geojson").exists():
        uji_deteksi(T)
    x0, y0 = ds.origin_utm()
    ds.kml(T / "batas.kml", [("Desa uji", ds.to_lonlat([x0, x0 + 75, x0 + 75, x0, x0], [y0, y0, y0 - 90, y0 - 90, y0]))])
    out = run("rekap_peta.py", T / "det/uji_sintetis_pohon.geojson", "--batas", T / "batas.kml", "--ortho", ORTHO,
              "--kelas", "bus", "--out", T / "rekap")
    assert "Di dalam batas desa: 8" in out, "objek di luar batas desa tidak dibuang"
    for f in ("peta_sebaran.png", "peta_sebaran.pdf", "rekap_pohon.xlsx", "pohon_durian.kml"):
        assert (T / "rekap" / f).exists(), f"{f} tidak dibuat"
    return "8 objek dalam batas (1 dibuang), peta PDF/PNG + Excel + KML"


def uji_realtime(T):
    n = ds.video_objek_bergerak(T / "gerak.mp4", bus=ROOT / "data/raw/bus.jpg" if (ROOT / "data/raw/bus.jpg").exists()
                                else ds_bus())
    out = run("realtime_hitung.py", "--source", T / "gerak.mp4", "--model", "models/yolo11n.pt", "--kelas", "bus",
              "--no-show", "--out", T / "rt")
    got = int(out.split("Selesai: ")[1].split(" pohon")[0])
    assert got == n, f"harap {n} objek dihitung sekali, dapat {got}"
    return f"{got}/{n} objek dihitung tepat satu kali"


def uji_proses_blok(T):
    if not (T / "chm/uji_dsm.tif").exists():
        ds.chm_kebun(T / "chm")
    nama = f"uji_blok_{int(time.time())}"
    out = run("proses_blok.py", ORTHO, "--model", "models/yolo11n.pt", "--dsm", T / "chm/uji_dsm.tif", "--dtm",
              T / "chm/uji_dtm.tif", "--kelas", "bus", "--nama", nama, "--formulir", T / "tidak_ada.xlsx",
              "--tanpa-dashboard")
    hasil = ROOT / "outputs" / nama
    try:
        assert "Selesai." in out, "proses_blok tidak selesai"
        assert (hasil / "rekap/peta_sebaran.pdf").exists(), "peta tidak dibuat"
    finally:
        import shutil
        shutil.rmtree(hasil, ignore_errors=True)
    return "6 langkah (deteksi -> CHM -> puncak -> fusi -> rekap) selesai"


def uji_kalibrasi(T):
    if not (T / "chm/uji_dsm_chm.tif").exists():
        uji_fusi(T)
    x0, y0 = ds.origin_utm()
    (T / "kb").mkdir(exist_ok=True)
    ds.kml(T / "kb/K1.kml", [("K1", ds.to_lonlat([x0, x0 + 60, x0 + 60, x0, x0], [y0, y0, y0 - 120, y0 - 120, y0]))])
    ds.kml(T / "kb/K2.kml", [("K2", ds.to_lonlat([x0 + 60, x0 + 120, x0 + 120, x0 + 60, x0 + 60],
                                                 [y0, y0, y0 - 120, y0 - 120, y0]))])
    ds.isi_formulir(FORMULIR, T / "f_kal.xlsx", {"Cacah_Kebun": [["K1", "", "", "", "K1.kml", 7200, 7, 0, 0, "", "", "cadangan", ""],
                                                                 ["K2", "", "", "", "K2.kml", 7200, 9, 0, 0, "", "", "test", ""]]})
    out = run("kalibrasi_fusi.py", T / "chm/uji_tajuk_box.geojson", T / "chm/uji_dsm_chm.tif", "--formulir", T / "f_kal.xlsx",
              "--batas-dir", T / "kb", "--min-tinggi", 2, 5, "--rasio-tajuk", 0.4, "--jarak-pecah", 4, 12, "--out", T / "kal")
    assert "--min-tinggi 5 --rasio-tajuk 0.4 --jarak-pecah 4" in out, "parameter terbaik tidak terpilih"
    return "parameter terbaik (5 / 0.4 / 4) terpilih dari kebun kalibrasi saja"


def uji_dashboard(T):
    if not (T / "chm/out/uji_pohon_fusi.geojson").exists():
        uji_fusi(T)
    (T / "chm/out/info_blok.json").write_text(json.dumps({"nama": "Blok uji", "contoh": True}))
    out = run("buat_dashboard.py", "--hasil", T / "chm/out", "--contoh", "--out", T / "dash.html")
    assert "titik fusi 16" in out, f"jumlah titik fusi di dashboard salah:\n{out}"
    html = (T / "dash.html").read_text(encoding="utf-8")
    data = json.loads(html.split("const DATA = ", 1)[1].split(";\n", 1)[0])
    assert len(data["blok"]) == 22, f"harap 22 blok misi, dapat {len(data['blok'])}"
    assert data["contoh"] is True and len(data["pohon"]["kandidat"]) == 1, "tanda contoh/kandidat salah"
    assert "/*__DATA__*/" not in html, "data belum disematkan ke template"
    return f"HTML {len(html) / 1e3:.0f} kB: 22 blok, 16 titik fusi, 1 kandidat, tanda contoh aktif"


def uji_rekap_dashboard(T):
    r = subprocess.run([PY, str(ROOT / "tests/uji_rekap_dashboard.py")], capture_output=True, text=True, encoding="utf-8", errors="replace")
    assert r.returncode == 0, (r.stdout + r.stderr)[-1500:]
    return r.stdout.strip().removeprefix("LULUS: ")


def ds_bus():
    from ultralytics.utils import ASSETS
    return ASSETS / "bus.jpg"


UJI = [("tiling", uji_tiling, False), ("deteksi", uji_deteksi, False), ("split", uji_split_dan_konsistensi, False),
       ("cek_foto", uji_cek_foto, False), ("video_srt", uji_video_srt, False), ("gcp", uji_gcp, False),
       ("fusi", uji_fusi, False), ("evaluasi", uji_evaluasi, False), ("ketelitian", uji_ketelitian, False),
       ("rekap", uji_rekap, False), ("dashboard", uji_dashboard, False),
       ("rekap_dashboard", uji_rekap_dashboard, False),
       ("realtime", uji_realtime, True), ("proses_blok", uji_proses_blok, True),
       ("kalibrasi", uji_kalibrasi, True)]


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--cepat", action="store_true", help="lewati uji yang lama")
    p.add_argument("--hanya", nargs="*", default=None, help="hanya uji tertentu: " + ", ".join(n for n, *_ in UJI))
    a = p.parse_args()
    siapkan_dasar()
    hasil = []
    with tempfile.TemporaryDirectory() as tmp:
        T = Path(tmp)
        for nama, fn, lama in UJI:
            if (a.hanya and nama not in a.hanya) or (a.cepat and lama and not a.hanya):
                continue
            t = time.time()
            print(f"- {nama:12s} ...", end=" ", flush=True)
            try:
                det = fn(T)
                hasil.append((nama, True, det))
                print(f"LULUS ({time.time() - t:.0f} s): {det}")
            except Exception as e:
                msg = str(e) if isinstance(e, AssertionError) else traceback.format_exc(limit=2)
                hasil.append((nama, False, msg))
                print(f"GAGAL ({time.time() - t:.0f} s)\n    {msg.strip()[:1200]}")
    gagal = [h for h in hasil if not h[1]]
    print(f"\n{len(hasil) - len(gagal)}/{len(hasil)} uji lulus" + (f"; GAGAL: {', '.join(h[0] for h in gagal)}" if gagal else ""))
    sys.exit(1 if gagal else 0)


if __name__ == "__main__":
    main()
