"""Server web lokal Dashboard Monitoring Drone & Deteksi Pohon Durian (YOLO11).

Fitur:
  1. Monitoring Drone Real-Time via USB-to-HDMI Capture Card (terbaca sebagai perangkat kamera di Windows)
     atau sumber RTMP/webcam, dengan deteksi & pelacakan pohon durian secara langsung.
  2. Upload Video Manual (.mp4/.mov/.avi/.mkv) untuk mendeteksi ada/tidaknya pohon durian,
     menghasilkan video beranotasi (H.264 siap putar di browser) dan log CSV.
  3. Peta hasil blok: titik pohon, orthomosaic, rekap per blok/kebun, serta unduhan XLSX dan PDF A4
     (lihat rekap_dashboard.py).

Tanpa dependensi web tambahan (cukup stdlib Python + OpenCV + Ultralytics + PyTorch + imageio-ffmpeg).

Contoh:
    python dashboard/server_dashboard.py
    python dashboard/server_dashboard.py --port 8080 --model models/yolo11n.pt
"""
from __future__ import annotations

import argparse
import csv
import io
import json
import mimetypes
import os
import re
import subprocess
import sys
import threading
import time
import urllib.parse
import xml.etree.ElementTree as ET
import zipfile
from datetime import datetime
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape as xml_escape

ROOT = Path(__file__).resolve().parent.parent
DASH_DIR = Path(__file__).resolve().parent
VENDOR_DIR = DASH_DIR / "vendor"
OUT_ROOT = ROOT / "outputs" / "dashboard_video"
UPLOAD_DIR = OUT_ROOT / "uploads"
RESULT_DIR = OUT_ROOT / "hasil"
PHOTO_HIST_FILE = OUT_ROOT / "riwayat_foto.json"
DATASET_COLLECT_DIR = ROOT / "data" / "raw" / "kumpulan_dashboard"
HTML_PATH = DASH_DIR / "app_dashboard.html"
BLOK_DIR = ROOT / "data" / "lapangan" / "blok"
BATAS_DESA = ROOT / "data" / "lapangan" / "batas_desa_baseh.kml"
FORMULIR = ROOT / "data" / "lapangan" / "formulir_lapangan.xlsx"
CONTOH_DIR = ROOT / "outputs" / "contoh_dashboard"
ORTHO_CACHE = ROOT / "outputs" / "dashboard" / "cache_ortho"

sys.path.insert(0, str(ROOT / "scripts" / "common"))
sys.path.insert(0, str(DASH_DIR))

# Pastikan konfigurasi Ultralytics tetap dapat ditulis jika direktori profil tidak dapat diakses
if "YOLO_CONFIG_DIR" not in os.environ:
    cfg_default = Path.home() / "AppData" / "Roaming" / "Ultralytics"
    try:
        cfg_default.mkdir(parents=True, exist_ok=True)
        test_file = cfg_default / ".write_check"
        test_file.write_text("ok", encoding="utf-8")
        test_file.unlink(missing_ok=True)
    except OSError:
        fallback_cfg = ROOT / "outputs" / ".ultralytics_cfg"
        fallback_cfg.mkdir(parents=True, exist_ok=True)
        os.environ["YOLO_CONFIG_DIR"] = str(fallback_cfg)

import cv2  # noqa: E402
import numpy as np  # noqa: E402

DETEKSI_GALAT: str | None = None
try:
    import torch  # noqa: E402
    from ultralytics import YOLO  # noqa: E402
except (ImportError, OSError) as exc:  # mis. DLL diblokir Smart App Control: peta dan rekap tetap harus jalan
    torch = YOLO = None
    DETEKSI_GALAT = ("Deteksi YOLO11 tidak tersedia karena PyTorch diblokir Windows (Smart App Control). Peta dan rekap tetap bisa dipakai."
                     if getattr(exc, "winerror", None) == 4551 or "Application Control" in str(exc)
                     else f"Deteksi YOLO11 tidak tersedia: PyTorch/Ultralytics gagal dimuat ({exc}).")

import rekap_dashboard as rd  # noqa: E402

try:
    from geo_utils import read_polygons  # noqa: E402
except Exception:
    read_polygons = None

try:
    from photo_meta import read_photo  # noqa: E402
except Exception:
    read_photo = None

try:
    import imageio_ffmpeg  # noqa: E402
    FFMPEG_EXE = imageio_ffmpeg.get_ffmpeg_exe()
except Exception:
    FFMPEG_EXE = None

# Warna BGR untuk OpenCV (tema kuning emas durian)
BGR_DURIAN = (24, 190, 246)      # Kuning emas cerah (#F6BE18)
BGR_LAIN = (210, 155, 45)        # Biru langit hangat
BGR_UMUM = (80, 200, 120)        # Hijau segar (untuk model COCO umum)
BGR_HITAM = (18, 22, 30)


def temukan_model() -> list[dict[str, Any]]:
    """Cari semua bobot .pt yang relevan di runs/train dan models/."""
    kandidat: list[Path] = []
    for p in sorted((ROOT / "models").glob("*.pt")):
        if "yoloe" in p.name.lower():
            continue
        kandidat.append(p)
    for p in sorted((ROOT / "runs").glob("train/*/weights/best.pt")):
        kandidat.append(p)

    hasil = []
    seen = set()
    for p in kandidat:
        rp = p.resolve()
        if rp in seen:
            continue
        seen.add(rp)
        rel = p.relative_to(ROOT).as_posix()
        is_trained = "runs/" in rel
        label = (
            f"{p.parent.parent.name} — {p.name} (Model Durian)"
            if is_trained
            else f"{p.name} (YOLO11 Dasar)"
        )
        hasil.append({
            "path": rel,
            "name": p.name,
            "label": label,
            "size_mb": round(p.stat().st_size / 1e6, 1),
            "is_trained": is_trained,
        })
    # Urutkan: yolo11n.pt dan model durian terlatih paling atas
    hasil.sort(key=lambda x: (0 if x["path"] == "models/yolo11n.pt" else (1 if x["is_trained"] else 2), x["path"]))
    return hasil


def pindai_kamera(maks_indeks: int = 5) -> list[dict[str, Any]]:
    """Pindai perangkat kamera / USB-to-HDMI Capture Card yang aktif di laptop."""
    daftar = []
    backend = cv2.CAP_DSHOW if os.name == "nt" else cv2.CAP_ANY
    for idx in range(maks_indeks + 1):
        cap = cv2.VideoCapture(idx, backend)
        if not cap.isOpened():
            cap.release()
            continue
        ok, frame = cap.read()
        w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH) or (frame.shape[1] if ok and frame is not None else 0))
        h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT) or (frame.shape[0] if ok and frame is not None else 0))
        cap.release()
        if ok and frame is not None:
            peran = "Webcam Laptop / Kamera Utama" if idx == 0 else f"Kamera / USB-to-HDMI Capture Card #{idx}"
            daftar.append({
                "index": idx,
                "label": f"Device {idx} — {peran} ({w}x{h})",
                "width": w,
                "height": h,
            })
    return daftar


def gambar_anotasi(
    frame: np.ndarray,
    boxes: Any,
    names: dict[int, str],
    target_ids: set[int],
    punya_kelas_durian: bool,
) -> tuple[np.ndarray, dict[str, Any]]:
    """Gambar kotak deteksi rapi + hitung statistik frame saat ini."""
    view = frame.copy()
    durian_count = 0
    lain_count = 0
    objek_umum = 0
    max_conf = 0.0
    ids_durian: list[int] = []
    label_terdeteksi: list[str] = []

    if boxes is not None and len(boxes) > 0:
        xyxy = boxes.xyxy.int().tolist()
        clss = boxes.cls.int().tolist()
        confs = boxes.conf.float().tolist()
        tids = boxes.id.int().tolist() if boxes.id is not None else [None] * len(xyxy)

        for (x0, y0, x1, y1), c, cf, tid in zip(xyxy, clss, confs, tids):
            cname = str(names.get(c, c))
            is_durian = c in target_ids if punya_kelas_durian else False

            if punya_kelas_durian:
                if is_durian:
                    durian_count += 1
                    max_conf = max(max_conf, cf)
                    if tid is not None:
                        ids_durian.append(int(tid))
                    warna = BGR_DURIAN
                    teks_warna = BGR_HITAM
                    tebal = 3
                    tag = f"Durian {int(cf * 100)}%" + (f" #{tid}" if tid is not None else "")
                else:
                    lain_count += 1
                    warna = BGR_LAIN
                    teks_warna = (255, 255, 255)
                    tebal = 2
                    tag = f"{cname} {int(cf * 100)}%"
            else:
                objek_umum += 1
                max_conf = max(max_conf, cf)
                warna = BGR_UMUM
                teks_warna = BGR_HITAM
                tebal = 2
                tag = f"{cname} {int(cf * 100)}%"
                if cname not in label_terdeteksi:
                    label_terdeteksi.append(cname)

            cv2.rectangle(view, (x0, y0), (x1, y1), warna, tebal)
            (tw, th), _ = cv2.getTextSize(tag, cv2.FONT_HERSHEY_SIMPLEX, 0.56, 2)
            ty = max(th + 8, y0)
            cv2.rectangle(view, (x0, ty - th - 8), (x0 + tw + 10, ty), warna, -1)
            cv2.putText(view, tag, (x0 + 5, ty - 4), cv2.FONT_HERSHEY_SIMPLEX, 0.56, teks_warna, 2, cv2.LINE_AA)

    info = {
        "durian_terdeteksi": durian_count > 0,
        "durian_di_layar": durian_count,
        "pohon_lain_di_layar": lain_count,
        "objek_umum": objek_umum,
        "label_umum": label_terdeteksi[:6],
        "max_conf": round(max_conf, 3),
        "ids_durian": ids_durian,
    }
    return view, info


def konversi_h264(src_mp4: Path, dst_mp4: Path) -> Path:
    """Konversi MP4 OpenCV ke H.264 (+faststart) agar bisa diputar mulus di semua browser."""
    if not FFMPEG_EXE or not src_mp4.exists():
        return src_mp4
    cmd = [
        FFMPEG_EXE, "-y", "-i", str(src_mp4),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart",
        str(dst_mp4),
    ]
    r = subprocess.run(cmd, capture_output=True)
    if r.returncode == 0 and dst_mp4.exists() and dst_mp4.stat().st_size > 0:
        src_mp4.unlink(missing_ok=True)
        return dst_mp4
    return src_mp4


def muat_data_peta() -> dict[str, Any]:
    """Baca batas Desa Baseh dan 22 blok misi dalam koordinat WGS84 [lat, lon] untuk Leaflet/OSM."""
    data: dict[str, Any] = {
        "center": [-7.3595, 109.1850],
        "batas": [],
        "blok": [],
    }
    if read_polygons is None:
        return data

    batas_path = ROOT / "data" / "lapangan" / "batas_desa_baseh.kml"
    if batas_path.exists():
        try:
            for nama, ring in read_polygons(batas_path):
                data["batas"].append({
                    "nama": nama,
                    "coords": [[round(lat, 6), round(lon, 6)] for lon, lat in ring],
                })
        except Exception:
            pass

    blok_dir = ROOT / "data" / "lapangan" / "blok"
    ringkas: dict[str, dict[str, str]] = {}
    csv_blok = blok_dir / "ringkasan_blok.csv"
    if csv_blok.exists():
        try:
            with open(csv_blok, encoding="utf-8") as f:
                for row in csv.DictReader(f):
                    ringkas[row.get("blok", "")] = row
        except Exception:
            pass

    if blok_dir.exists():
        for kf in sorted(blok_dir.glob("blok_[0-9][0-9].kml")):
            try:
                polys = read_polygons(kf)
                nama = polys[0][0]
                r = ringkas.get(nama, {})
                data["blok"].append({
                    "nama": nama,
                    "luas_ha": r.get("luas_ha"),
                    "elev_min": r.get("elev_min_mdpl"),
                    "elev_maks": r.get("elev_maks_mdpl"),
                    "rings": [[[round(lat, 6), round(lon, 6)] for lon, lat in ring] for _, ring in polys],
                })
            except Exception:
                pass
    data["misi_kmz"] = muat_misi_kmz()
    return data


def muat_misi_kmz() -> list[dict[str, Any]]:
    """Baca jalur waypoint dan titik lepas landas dari misi KMZ terbaru (Blok 05-10)."""
    misi_dir = ROOT / "data" / "lapangan" / "misi_blok05_10_tanpa_sawah"
    if not misi_dir.exists():
        return []

    lepas_map: dict[str, dict[str, str]] = {}
    csv_ll = misi_dir / "titik_lepas_landas.csv"
    if csv_ll.exists():
        try:
            with open(csv_ll, encoding="utf-8-sig") as f:
                for row in csv.DictReader(f):
                    lepas_map[row.get("blok", "").strip().zfill(2)] = row
        except Exception:
            pass

    hasil: list[dict[str, Any]] = []
    for kmz in sorted(misi_dir.glob("Baseh_Blok_*.kmz")):
        m = re.search(r"Blok_(\d+)", kmz.name)
        kode = m.group(1).zfill(2) if m else kmz.stem
        jalur: list[list[float]] = []
        try:
            with zipfile.ZipFile(kmz) as z:
                target_xml = "wpmz/waylines.wpml" if "wpmz/waylines.wpml" in z.namelist() else None
                if not target_xml:
                    target_xml = next((n for n in z.namelist() if n.endswith((".wpml", ".kml"))), None)
                if target_xml:
                    root_xml = ET.fromstring(z.read(target_xml))
                    for coord_el in root_xml.iter():
                        if coord_el.tag.endswith("coordinates") and coord_el.text:
                            parts = coord_el.text.strip().split(",")
                            if len(parts) >= 2:
                                lon, lat = float(parts[0]), float(parts[1])
                                jalur.append([round(lat, 6), round(lon, 6)])
        except Exception:
            continue

        ll = lepas_map.get(kode, {})
        lepas = None
        if ll.get("lat") and ll.get("lon"):
            try:
                lepas = {
                    "lat": round(float(ll["lat"]), 6),
                    "lon": round(float(ll["lon"]), 6),
                    "elev_mdpl": ll.get("elev_mdpl"),
                    "max_alt_djifly": ll.get("max_altitude_djifly_m"),
                    "foto": ll.get("foto"),
                    "luas_ha": ll.get("luas_dipetakan_ha"),
                    "catatan": ll.get("catatan") or "",
                }
            except Exception:
                lepas = None

        if jalur or lepas:
            hasil.append({
                "blok": f"Blok {kode}",
                "file": kmz.name,
                "jalur": jalur,
                "lepas_landas": lepas,
            })
    return hasil


def muat_hasil_blok(sertakan_contoh: bool = False) -> dict[str, Any]:
    """Pindai outputs/*/info_blok.json untuk menampilkan titik pohon hasil proses_blok.py di peta OSM."""
    out_dir = ROOT / "outputs"
    blok_diproses: list[dict[str, Any]] = []
    titik = {"fusi": [], "yolo": [], "kandidat": []}
    if not out_dir.exists():
        return {"blok": blok_diproses, "titik": titik}

    def baca_geojson(path: Path | None, blok_nama: str, hanya_durian: bool = True) -> list[dict[str, Any]]:
        if path is None or not path.exists():
            return []
        try:
            gj = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            return []
        pts = []
        for feat in gj.get("features", []):
            geom = feat.get("geometry") or {}
            if geom.get("type") != "Point":
                continue
            coords = geom.get("coordinates") or []
            if len(coords) < 2:
                continue
            props = feat.get("properties") or {}
            kelas = str(props.get("kelas") or "durian").lower()
            if hanya_durian and "durian" not in kelas:
                continue
            pts.append({
                "lat": round(float(coords[1]), 7),
                "lon": round(float(coords[0]), 7),
                "blok": blok_nama,
                "conf": round(float(props.get("confidence") or 0), 3),
                "tinggi_m": props.get("tinggi_m"),
                "diameter_m": props.get("diameter_tajuk_m"),
                "keputusan": props.get("keputusan") or "yolo",
            })
        return pts

    for info_path in sorted(out_dir.glob("*/info_blok.json")):
        try:
            info = json.loads(info_path.read_text(encoding="utf-8"))
        except Exception:
            continue
        is_contoh = bool(info.get("contoh"))
        if is_contoh and not sertakan_contoh:
            continue
        d = info_path.parent
        nama = info.get("nama") or d.name
        f_fusi = next(iter(sorted(d.glob("*_pohon_fusi.geojson"))), None)
        f_yolo = next(iter(sorted(d.glob("*_pohon.geojson"))), None)
        f_kand = next(iter(sorted(d.glob("*_kandidat_terlewat.geojson"))), None)

        p_fusi = baca_geojson(f_fusi, nama, hanya_durian=True)
        p_yolo = baca_geojson(f_yolo, nama, hanya_durian=True)
        p_kand = baca_geojson(f_kand, nama, hanya_durian=False)

        titik["fusi"].extend(p_fusi)
        titik["yolo"].extend(p_yolo)
        titik["kandidat"].extend(p_kand)
        blok_diproses.append({
            "nama": nama,
            "folder": d.name,
            "tanggal": info.get("tanggal"),
            "contoh": is_contoh,
            "ortho": info_ortho_blok(info, d.name),
        })

    # satu pohon di tepi blok bisa terdeteksi di dua orthomosaic bertetangga
    poligon = rd.baca_blok(BLOK_DIR)
    diproses = {rd.kunci_blok(b["nama"]) for b in blok_diproses}
    titik = {k: rd.buang_dobel(v, poligon, diproses) for k, v in titik.items()}
    return {"blok": blok_diproses, "titik": titik}


def info_ortho_blok(info: dict[str, Any], folder: str) -> dict[str, Any] | None:
    """Alamat dan batas orthomosaic satu blok untuk peta web; None bila blok memang tidak punya orthomosaic."""
    if not info.get("ortho"):
        return None
    path = Path(info["ortho"])
    if not path.is_absolute():
        path = ROOT / path
    try:
        bounds = rd.info_ortho(path)["bounds"]
        versi = path.stat().st_mtime_ns
    except FileNotFoundError:
        return {"galat": f"Berkas {path.name} tidak ditemukan"}
    except (OSError, ValueError) as exc:
        return {"galat": str(exc)}
    return {"url": f"/api/ortho?folder={urllib.parse.quote(folder)}&v={versi}", "bounds": bounds}


def gambar_ortho(folder: str) -> Path:
    """Gambar web orthomosaic blok; folder harus salah satu outputs/*/ yang punya info_blok.json."""
    for info_path in (ROOT / "outputs").glob("*/info_blok.json"):
        if info_path.parent.name == folder:
            info = json.loads(info_path.read_text(encoding="utf-8"))
            if info.get("ortho"):
                path = Path(info["ortho"])
                return rd.ortho_web(path if path.is_absolute() else ROOT / path, ORTHO_CACHE)
    raise FileNotFoundError(f"Orthomosaic untuk '{folder}' tidak ada")


def muat_kebun(sertakan_contoh: bool = False) -> list[dict[str, Any]]:
    """Batas kebun asli (data/lapangan/batas_kebun*), ditambah kebun contoh bila data sintetis ditampilkan."""
    lap = ROOT / "data" / "lapangan"
    kebun = rd.baca_kebun([lap / "batas_kebun", lap / "batas_kebun_semua.kml"], FORMULIR)
    if sertakan_contoh:
        kebun += rd.baca_kebun([CONTOH_DIR / "kebun" / "kebun_contoh.kml"], CONTOH_DIR / "formulir_contoh.xlsx", contoh=True)
    return kebun


def buat_dokumen(fmt: str, metode: str, sertakan_contoh: bool) -> tuple[bytes, str, str]:
    """Unduhan rekap XLSX atau peta cetak PDF A4 dari semua blok yang sudah diproses."""
    hb = muat_hasil_blok(sertakan_contoh=sertakan_contoh)
    if not hb["blok"]:
        raise ValueError("Belum ada blok yang diproses, jadi belum ada rekap yang bisa diunduh.")
    kebun, blok = muat_kebun(sertakan_contoh), rd.baca_blok(BLOK_DIR)
    rekap, titik = rd.hitung_rekap(hb, metode, blok, kebun), hb["titik"][metode]
    nama = f"durian_baseh_{metode}_{datetime.now():%Y%m%d}{'_CONTOH' if rekap['contoh'] else ''}.{fmt}"
    if fmt == "xlsx":
        return (rd.buat_xlsx(rekap, titik, kebun),
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", nama)
    orthos = [(gambar_ortho(b["folder"]), b["ortho"]["bounds"]) for b in hb["blok"] if b["ortho"] and "url" in b["ortho"]]
    batas = [r for _, r in read_polygons(BATAS_DESA)] if read_polygons and BATAS_DESA.exists() else []
    return rd.buat_pdf(rekap, titik, blok, kebun, batas, orthos), "application/pdf", nama


def buat_ekspor(fmt: str, sumber: str, photo_proc: PhotoUploadProcessor, sertakan_contoh: bool = False) -> tuple[bytes, str, str]:
    """Bangun berkas ekspor GeoJSON / KML / CSV dari titik blok atau titik foto ber-GPS."""
    rows: list[dict[str, Any]] = []
    if sumber == "foto":
        for p in photo_proc.get_history():
            gps = p.get("gps")
            if not gps:
                continue
            rows.append({
                "nama": p["filename"],
                "sumber": "foto_gps",
                "lat": gps["lat"],
                "lon": gps["lon"],
                "durian": p.get("durian_count", 0),
                "tinggi_m": gps.get("alt"),
                "diameter_m": None,
                "confidence": round((p.get("max_conf_pct") or 0) / 100.0, 3),
                "keputusan": "durian" if p.get("durian_terdeteksi") else "bukan_durian",
            })
    else:
        hb = muat_hasil_blok(sertakan_contoh=sertakan_contoh)
        key = "yolo" if sumber == "yolo" else "fusi"
        for i, pt in enumerate(hb["titik"][key], 1):
            rows.append({
                "nama": f"Durian #{i} ({pt['blok']})",
                "sumber": pt["blok"],
                "lat": pt["lat"],
                "lon": pt["lon"],
                "durian": 1,
                "tinggi_m": pt.get("tinggi_m"),
                "diameter_m": pt.get("diameter_m"),
                "confidence": pt.get("conf"),
                "keputusan": pt.get("keputusan"),
            })

    stamp = datetime.now().strftime("%Y%m%d")
    if fmt == "csv":
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(["no", "nama", "sumber", "lat", "lon", "jumlah_durian", "tinggi_m", "diameter_tajuk_m", "confidence", "keputusan"])
        for i, r in enumerate(rows, 1):
            w.writerow([i, r["nama"], r["sumber"], r["lat"], r["lon"], r["durian"], r["tinggi_m"] or "", r["diameter_m"] or "", r["confidence"] or "", r["keputusan"] or ""])
        return buf.getvalue().encode("utf-8-sig"), "text/csv; charset=utf-8", f"durian_baseh_{sumber}_{stamp}.csv"

    if fmt == "kml":
        placemarks = []
        for r in rows:
            desc = f"Sumber: {r['sumber']} | Durian: {r['durian']} | Conf: {r['confidence']} | Tinggi: {r['tinggi_m'] or '-'} m | Status: {r['keputusan']}"
            placemarks.append(
                f"    <Placemark><name>{xml_escape(str(r['nama']))}</name>"
                f"<description>{xml_escape(desc)}</description>"
                f"<styleUrl>#durianPin</styleUrl>"
                f"<Point><coordinates>{r['lon']},{r['lat']},0</coordinates></Point></Placemark>"
            )
        kml = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<kml xmlns="http://www.opengis.net/kml/2.2"><Document>\n'
            f'  <name>Sebaran Durian Desa Baseh ({xml_escape(sumber)})</name>\n'
            '  <Style id="durianPin"><IconStyle><color>ff05b7f2</color><scale>1.0</scale></IconStyle></Style>\n'
            + "\n".join(placemarks)
            + "\n</Document></kml>\n"
        )
        return kml.encode("utf-8"), "application/vnd.google-earth.kml+xml; charset=utf-8", f"durian_baseh_{sumber}_{stamp}.kml"

    gj = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [r["lon"], r["lat"]]},
                "properties": {k: v for k, v in r.items() if k not in ("lat", "lon")},
            }
            for r in rows
        ],
    }
    return json.dumps(gj, ensure_ascii=False, indent=2).encode("utf-8"), "application/geo+json; charset=utf-8", f"durian_baseh_{sumber}_{stamp}.geojson"


class PhotoUploadProcessor:
    """Deteksi pohon durian langsung dari foto yang diunggah + ekstraksi GPS EXIF + riwayat permanen."""

    def __init__(self, models: ModelCache) -> None:
        self.models = models
        self._lock = threading.Lock()
        self.history: list[dict[str, Any]] = self._load_history()

    def _load_history(self) -> list[dict[str, Any]]:
        if not PHOTO_HIST_FILE.exists():
            return []
        try:
            data = json.loads(PHOTO_HIST_FILE.read_text(encoding="utf-8"))
            valid = []
            for item in data:
                url = item.get("image_url", "")
                if url.startswith("/media/") and (RESULT_DIR / Path(url).name).exists():
                    valid.append(item)
            return valid[:50]
        except Exception:
            return []

    def _save_history(self) -> None:
        OUT_ROOT.mkdir(parents=True, exist_ok=True)
        PHOTO_HIST_FILE.write_text(json.dumps(self.history, ensure_ascii=False, indent=2), encoding="utf-8")

    def get_history(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(self.history)

    def delete(self, item_id: str) -> list[dict[str, Any]]:
        with self._lock:
            kept = []
            for item in self.history:
                if item.get("id") == item_id:
                    url = item.get("image_url", "")
                    if url.startswith("/media/"):
                        (RESULT_DIR / Path(url).name).unlink(missing_ok=True)
                else:
                    kept.append(item)
            self.history = kept
            self._save_history()
            return list(self.history)

    def process(self, photo_path: Path, orig_name: str, model_path: str, conf: float = 0.35, imgsz: int = 1024) -> dict[str, Any]:
        img = cv2.imread(str(photo_path))
        if img is None:
            raise RuntimeError("File foto tidak dapat dibaca. Gunakan JPG, PNG, atau WEBP.")

        # Baca GPS EXIF jika foto berasal dari drone DJI / kamera ber-GPS
        gps = None
        if read_photo is not None:
            try:
                meta = read_photo(photo_path, sharpness=False)
                if "lat" in meta and "lon" in meta:
                    gps = {
                        "lat": round(float(meta["lat"]), 7),
                        "lon": round(float(meta["lon"]), 7),
                        "alt": round(float(meta["alt"]), 1) if meta.get("alt") is not None else None,
                    }
            except Exception:
                gps = None

        model, names, target_ids, punya_durian = self.models.get(model_path)
        t0 = time.perf_counter()
        res = model.predict(
            img,
            conf=float(conf),
            imgsz=int(imgsz),
            device=self.models.device,
            verbose=False,
        )[0]
        dt_ms = (time.perf_counter() - t0) * 1000.0

        view, info = gambar_anotasi(img, res.boxes, names, target_ids, punya_durian)

        detections = []
        durian_confs = []
        if res.boxes is not None and len(res.boxes) > 0:
            for c, cf in zip(res.boxes.cls.int().tolist(), res.boxes.conf.float().tolist()):
                cname = str(names.get(c, c))
                is_dur = c in target_ids if punya_durian else False
                if is_dur:
                    durian_confs.append(cf)
                detections.append({
                    "kelas": cname,
                    "conf_pct": round(cf * 100, 1),
                    "is_durian": is_dur,
                })
        detections.sort(key=lambda x: (-int(x["is_durian"]), -x["conf_pct"]))

        RESULT_DIR.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:18]
        stem = re.sub(r"[^a-zA-Z0-9_-]+", "_", Path(orig_name).stem)[:36] or "foto"
        out_name = f"foto_{stem}_{stamp}.jpg"
        out_path = RESULT_DIR / out_name
        cv2.imwrite(str(out_path), view, [int(cv2.IMWRITE_JPEG_QUALITY), 90])

        h, w = img.shape[:2]
        avg_conf = round(sum(durian_confs) / len(durian_confs) * 100, 1) if durian_confs else 0.0
        item = {
            "id": stamp,
            "filename": orig_name,
            "model": model_path,
            "conf": float(conf),
            "has_durian_class": punya_durian,
            "durian_terdeteksi": info["durian_terdeteksi"],
            "durian_count": info["durian_di_layar"],
            "pohon_lain_count": info["pohon_lain_di_layar"],
            "objek_umum": info["objek_umum"],
            "label_umum": info["label_umum"],
            "max_conf_pct": round(info["max_conf"] * 100, 1),
            "avg_conf_pct": avg_conf,
            "latency_ms": round(dt_ms, 1),
            "width": w,
            "height": h,
            "gps": gps,
            "detections": detections[:25],
            "image_url": f"/media/{out_name}",
            "waktu": datetime.now().strftime("%H:%M:%S"),
        }
        with self._lock:
            self.history.insert(0, item)
            self.history = self.history[:50]
            self._save_history()
        return item


class ModelCache:
    """Simpan model YOLO aktif agar tidak memuat ulang berulang-ulang."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._path: str | None = None
        self._model: YOLO | None = None
        ada_gpu = torch is not None and torch.cuda.is_available()
        self.device = 0 if ada_gpu else "cpu"
        self.gpu_name = torch.cuda.get_device_name(0) if ada_gpu else "CPU"

    def get(self, model_rel: str) -> tuple[YOLO, dict[int, str], set[int], bool]:
        if DETEKSI_GALAT:
            raise RuntimeError(DETEKSI_GALAT)
        p = Path(model_rel)
        if not p.is_absolute():
            p = (ROOT / p).resolve()
        if not p.exists():
            raise FileNotFoundError(f"File model tidak ditemukan: {model_rel}")
        key = str(p)
        with self._lock:
            if self._path != key or self._model is None:
                self._model = YOLO(key)
                self._path = key
            model = self._model
        names = {int(k): str(v) for k, v in model.names.items()}
        target_ids = {i for i, n in names.items() if "durian" in n.lower()}
        return model, names, target_ids, bool(target_ids)


class LiveMonitor:
    """Pengelola stream real-time dari USB-to-HDMI Capture Card / kamera / RTMP."""

    def __init__(self, models: ModelCache) -> None:
        self.models = models
        self._lock = threading.Lock()
        self._stop_evt = threading.Event()
        self._thread: threading.Thread | None = None
        self._jpeg: bytes | None = None
        self._jpeg_cond = threading.Condition()
        self._last_raw: np.ndarray | None = None
        self._last_view: np.ndarray | None = None
        self.conf = 0.35
        self.imgsz = 640
        self.seen_ids: set[int] = set()
        self.status: dict[str, Any] = self._idle_status()

    def _idle_status(self) -> dict[str, Any]:
        return {
            "running": False,
            "source": None,
            "model": None,
            "has_durian_class": True,
            "classes_sample": [],
            "durian_terdeteksi": False,
            "durian_di_layar": 0,
            "pohon_lain_di_layar": 0,
            "objek_umum": 0,
            "label_umum": [],
            "total_durian_unik": 0,
            "max_conf": 0.0,
            "fps": 0.0,
            "latency_ms": 0.0,
            "frame_count": 0,
            "conf": self.conf,
            "saved_video": None,
            "error": None,
        }

    def start(self, source: str | int, model_path: str, conf: float = 0.35, imgsz: int = 640, save_video: bool = False) -> dict[str, Any]:
        self.stop()
        self.conf = float(conf)
        self.imgsz = int(imgsz)
        self.seen_ids.clear()
        self._stop_evt.clear()
        with self._lock:
            self.status = self._idle_status()
            self.status.update({
                "running": True,
                "source": str(source),
                "model": model_path,
                "conf": self.conf,
            })
        self._thread = threading.Thread(
            target=self._loop,
            args=(source, model_path, save_video),
            daemon=True,
        )
        self._thread.start()
        return self.get_status()

    def stop(self) -> dict[str, Any]:
        self._stop_evt.set()
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=4.0)
        self._thread = None
        with self._lock:
            self.status["running"] = False
            self.status["durian_terdeteksi"] = False
            self.status["durian_di_layar"] = 0
        with self._jpeg_cond:
            self._jpeg_cond.notify_all()
        return self.get_status()

    def reset_count(self) -> dict[str, Any]:
        with self._lock:
            self.seen_ids.clear()
            self.status["total_durian_unik"] = 0
        return self.get_status()

    def update_conf(self, conf: float) -> dict[str, Any]:
        self.conf = max(0.05, min(0.95, float(conf)))
        with self._lock:
            self.status["conf"] = self.conf
        return self.get_status()

    def get_status(self) -> dict[str, Any]:
        with self._lock:
            return dict(self.status)

    def take_snapshot(self, tag: str | None = None) -> dict[str, Any]:
        """Simpan frame live saat ini (beranotasi, plus frame mentah jika diberi label dataset)."""
        with self._lock:
            if not self.status.get("running") or self._last_view is None:
                raise RuntimeError("Live monitoring belum aktif atau frame belum diterima.")
            view = self._last_view.copy()
            raw = self._last_raw.copy() if self._last_raw is not None else None
            st = dict(self.status)

        RESULT_DIR.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        out_name = f"snap_{stamp}.jpg"
        cv2.imwrite(str(RESULT_DIR / out_name), view, [int(cv2.IMWRITE_JPEG_QUALITY), 92])

        raw_rel = None
        if tag in ("durian", "bukan_durian") and raw is not None:
            ds_dir = DATASET_COLLECT_DIR / tag
            ds_dir.mkdir(parents=True, exist_ok=True)
            raw_path = ds_dir / f"snap_{stamp}.jpg"
            cv2.imwrite(str(raw_path), raw, [int(cv2.IMWRITE_JPEG_QUALITY), 95])
            raw_rel = raw_path.relative_to(ROOT).as_posix()

        return {
            "image_url": f"/media/{out_name}",
            "raw_saved": raw_rel,
            "tag": tag,
            "durian_di_layar": st.get("durian_di_layar", 0),
            "total_durian_unik": st.get("total_durian_unik", 0),
            "waktu": datetime.now().strftime("%H:%M:%S"),
        }

    def _set_frame(self, img: np.ndarray) -> None:
        ok, buf = cv2.imencode(".jpg", img, [int(cv2.IMWRITE_JPEG_QUALITY), 82])
        if ok:
            with self._jpeg_cond:
                self._jpeg = buf.tobytes()
                self._jpeg_cond.notify_all()

    def iter_mjpeg(self):
        last = None
        while True:
            with self._jpeg_cond:
                self._jpeg_cond.wait(timeout=1.0)
                frame = self._jpeg
                running = self.status.get("running", False)
            if frame is not None and frame is not last:
                last = frame
                yield b"--frame\r\nContent-Type: image/jpeg\r\n\r\n" + frame + b"\r\n"
            elif not running and frame is None:
                break

    def _loop(self, source: str | int, model_path: str, save_video: bool) -> None:
        cap = None
        writer = None
        raw_out = None
        final_out_name = None
        try:
            model, names, target_ids, punya_durian = self.models.get(model_path)
            with self._lock:
                self.status["has_durian_class"] = punya_durian
                self.status["classes_sample"] = list(names.values())[:6]

            src_val: int | str = int(source) if str(source).strip().isdigit() else str(source).strip()
            if isinstance(src_val, int) and os.name == "nt":
                cap = cv2.VideoCapture(src_val, cv2.CAP_DSHOW)
                if not cap.isOpened():
                    cap = cv2.VideoCapture(src_val)
            else:
                cap = cv2.VideoCapture(src_val)

            if not cap.isOpened():
                raise RuntimeError(
                    f"Tidak bisa membuka sumber video '{source}'. Pastikan USB-to-HDMI Capture Card terpasang "
                    "dan tidak sedang dipakai aplikasi lain."
                )

            cap.set(cv2.CAP_PROP_BUFFERSIZE, 1)
            fps_smooth = 0.0
            t_prev = time.perf_counter()

            while not self._stop_evt.is_set():
                ok, frame = cap.read()
                if not ok or frame is None:
                    time.sleep(0.03)
                    continue

                t0 = time.perf_counter()
                res = model.track(
                    frame,
                    persist=True,
                    tracker="bytetrack.yaml",
                    conf=self.conf,
                    imgsz=self.imgsz,
                    device=self.models.device,
                    verbose=False,
                )[0]
                dt_ms = (time.perf_counter() - t0) * 1000.0
                view, info = gambar_anotasi(frame, res.boxes, names, target_ids, punya_durian)

                if save_video and writer is None:
                    RESULT_DIR.mkdir(parents=True, exist_ok=True)
                    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    raw_out = RESULT_DIR / f"live_{stamp}_raw.mp4"
                    h, w = view.shape[:2]
                    writer = cv2.VideoWriter(str(raw_out), cv2.VideoWriter_fourcc(*"mp4v"), 20.0, (w, h))
                if writer is not None:
                    writer.write(view)

                now = time.perf_counter()
                inst_fps = 1.0 / max(now - t_prev, 1e-4)
                t_prev = now
                fps_smooth = inst_fps if fps_smooth == 0 else (0.85 * fps_smooth + 0.15 * inst_fps)

                self._set_frame(view)

                with self._lock:
                    self._last_raw = frame
                    self._last_view = view
                    for tid in info["ids_durian"]:
                        self.seen_ids.add(tid)
                    self.status.update({
                        "durian_terdeteksi": info["durian_terdeteksi"],
                        "durian_di_layar": info["durian_di_layar"],
                        "pohon_lain_di_layar": info["pohon_lain_di_layar"],
                        "objek_umum": info["objek_umum"],
                        "label_umum": info["label_umum"],
                        "total_durian_unik": len(self.seen_ids),
                        "max_conf": info["max_conf"],
                        "fps": round(fps_smooth, 1),
                        "latency_ms": round(dt_ms, 1),
                        "frame_count": self.status["frame_count"] + 1,
                    })
        except Exception as exc:
            with self._lock:
                self.status["error"] = str(exc)
        finally:
            if cap is not None:
                cap.release()
            if writer is not None:
                writer.release()
            if raw_out is not None and raw_out.exists():
                dst = raw_out.with_name(raw_out.name.replace("_raw.mp4", ".mp4"))
                final = konversi_h264(raw_out, dst)
                final_out_name = final.name
            with self._lock:
                self.status["running"] = False
                if final_out_name:
                    self.status["saved_video"] = f"/media/{final_out_name}"
            with self._jpeg_cond:
                self._jpeg_cond.notify_all()


class VideoUploadProcessor:
    """Proses file video yang diunggah secara manual untuk deteksi pohon durian."""

    def __init__(self, models: ModelCache) -> None:
        self.models = models
        self._lock = threading.Lock()
        self._preview_jpeg: bytes | None = None
        self.state: dict[str, Any] = {"status": "idle"}

    def get_status(self) -> dict[str, Any]:
        with self._lock:
            return dict(self.state)

    def get_preview(self) -> bytes | None:
        with self._lock:
            return self._preview_jpeg

    def start(self, video_path: Path, orig_name: str, model_path: str, conf: float = 0.35, imgsz: int = 640) -> dict[str, Any]:
        with self._lock:
            if self.state.get("status") == "processing":
                raise RuntimeError("Masih ada video yang sedang diproses. Tunggu sampai selesai.")
            self._preview_jpeg = None
            self.state = {
                "status": "processing",
                "filename": orig_name,
                "model": model_path,
                "conf": float(conf),
                "progress": 0,
                "frame_now": 0,
                "total_frames": 0,
                "has_durian_class": True,
                "durian_terdeteksi": False,
                "total_durian_unik": 0,
                "maks_durian_per_frame": 0,
                "frame_berisi_durian": 0,
                "error": None,
            }
        threading.Thread(
            target=self._run,
            args=(video_path, orig_name, model_path, float(conf), int(imgsz)),
            daemon=True,
        ).start()
        return self.get_status()

    def _run(self, video_path: Path, orig_name: str, model_path: str, conf: float, imgsz: int) -> None:
        cap = None
        writer = None
        t_start = time.perf_counter()
        try:
            model, names, target_ids, punya_durian = self.models.get(model_path)
            cap = cv2.VideoCapture(str(video_path))
            if not cap.isOpened():
                raise RuntimeError("File video tidak dapat dibaca oleh OpenCV.")

            total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
            fps = float(cap.get(cv2.CAP_PROP_FPS) or 25.0)
            if not (1.0 <= fps <= 120.0):
                fps = 25.0
            w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

            RESULT_DIR.mkdir(parents=True, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            stem = re.sub(r"[^a-zA-Z0-9_-]+", "_", Path(orig_name).stem)[:36] or "video"
            raw_out = RESULT_DIR / f"deteksi_{stem}_{stamp}_raw.mp4"
            final_mp4 = RESULT_DIR / f"deteksi_{stem}_{stamp}.mp4"
            csv_path = RESULT_DIR / f"deteksi_{stem}_{stamp}.csv"

            writer = cv2.VideoWriter(str(raw_out), cv2.VideoWriter_fourcc(*"mp4v"), fps, (w, h))

            seen_ids: set[int] = set()
            frame_idx = 0
            frame_durian = 0
            maks_per_frame = 0
            conf_vals: list[float] = []
            objek_umum_set: set[str] = set()
            log_rows: list[list[Any]] = []

            with self._lock:
                self.state["total_frames"] = total_frames
                self.state["has_durian_class"] = punya_durian

            while True:
                ok, frame = cap.read()
                if not ok or frame is None:
                    break
                frame_idx += 1

                res = model.track(
                    frame,
                    persist=True,
                    tracker="bytetrack.yaml",
                    conf=conf,
                    imgsz=imgsz,
                    device=self.models.device,
                    verbose=False,
                )[0]
                view, info = gambar_anotasi(frame, res.boxes, names, target_ids, punya_durian)
                writer.write(view)

                if info["durian_di_layar"] > 0:
                    frame_durian += 1
                    maks_per_frame = max(maks_per_frame, info["durian_di_layar"])
                    if info["max_conf"] > 0:
                        conf_vals.append(info["max_conf"])
                for tid in info["ids_durian"]:
                    seen_ids.add(tid)
                for lbl in info["label_umum"]:
                    objek_umum_set.add(lbl)

                log_rows.append([
                    frame_idx,
                    round(frame_idx / fps, 2),
                    "YA" if info["durian_terdeteksi"] else "TIDAK",
                    info["durian_di_layar"],
                    info["pohon_lain_di_layar"],
                    len(seen_ids),
                    info["max_conf"],
                ])

                if frame_idx == 1 or frame_idx % 5 == 0:
                    prev_img = view
                    if w > 960:
                        sc = 960 / w
                        prev_img = cv2.resize(view, (960, int(h * sc)))
                    ok_j, buf = cv2.imencode(".jpg", prev_img, [int(cv2.IMWRITE_JPEG_QUALITY), 75])
                    pct = min(96, int(frame_idx / max(total_frames, 1) * 96)) if total_frames > 0 else 50
                    with self._lock:
                        if ok_j:
                            self._preview_jpeg = buf.tobytes()
                        self.state.update({
                            "progress": pct,
                            "frame_now": frame_idx,
                            "durian_terdeteksi": frame_durian > 0,
                            "total_durian_unik": max(len(seen_ids), maks_per_frame),
                            "maks_durian_per_frame": maks_per_frame,
                            "frame_berisi_durian": frame_durian,
                        })

            cap.release()
            cap = None
            writer.release()
            writer = None

            with open(csv_path, "w", newline="", encoding="utf-8") as f:
                cw = csv.writer(f)
                cw.writerow(["frame", "detik", "durian_terdeteksi", "durian_di_layar", "pohon_lain", "total_durian_unik", "max_conf"])
                cw.writerows(log_rows)

            final_video = konversi_h264(raw_out, final_mp4)
            elapsed = time.perf_counter() - t_start
            total_unik = max(len(seen_ids), maks_per_frame)
            persen_durian = round(frame_durian / max(frame_idx, 1) * 100, 1)
            rata_conf = round(sum(conf_vals) / len(conf_vals) * 100, 1) if conf_vals else 0.0

            with self._lock:
                self.state.update({
                    "status": "done",
                    "progress": 100,
                    "frame_now": frame_idx,
                    "total_frames": frame_idx,
                    "durasi_detik": round(frame_idx / fps, 1),
                    "waktu_proses_detik": round(elapsed, 1),
                    "durian_terdeteksi": frame_durian > 0,
                    "total_durian_unik": total_unik,
                    "maks_durian_per_frame": maks_per_frame,
                    "frame_berisi_durian": frame_durian,
                    "persen_frame_durian": persen_durian,
                    "rata_conf_pct": rata_conf,
                    "label_umum": sorted(objek_umum_set)[:8],
                    "video_url": f"/media/{final_video.name}",
                    "csv_url": f"/media/{csv_path.name}",
                })
        except Exception as exc:
            with self._lock:
                self.state["status"] = "error"
                self.state["error"] = str(exc)
        finally:
            if cap is not None:
                cap.release()
            if writer is not None:
                writer.release()


def buat_handler(
    models: ModelCache,
    monitor: LiveMonitor,
    uploader: VideoUploadProcessor,
    photo_proc: PhotoUploadProcessor,
    map_data: dict[str, Any],
    default_model: str,
):
    class Handler(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, format: str, *args: Any) -> None:
            pass  # Jaga terminal tetap bersih

        def _send_json(self, obj: Any, status: int = 200) -> None:
            raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(raw)

        def _read_json(self) -> dict[str, Any]:
            n = int(self.headers.get("Content-Length") or 0)
            if n <= 0:
                return {}
            body = self.rfile.read(n)
            return json.loads(body.decode("utf-8"))

        def _serve_media(self, name: str) -> None:
            safe = Path(name).name
            fpath = (RESULT_DIR / safe).resolve()
            if not fpath.exists() or fpath.parent != RESULT_DIR.resolve():
                self.send_error(HTTPStatus.NOT_FOUND, "File tidak ditemukan")
                return
            size = fpath.stat().st_size
            ctype, _ = mimetypes.guess_type(str(fpath))
            ctype = ctype or "application/octet-stream"
            rng = self.headers.get("Range")
            if rng and rng.startswith("bytes="):
                start_s, _, end_s = rng[6:].partition("-")
                start = int(start_s) if start_s else 0
                end = int(end_s) if end_s else size - 1
                end = min(end, size - 1)
                if start > end or start >= size:
                    self.send_error(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
                    return
                length = end - start + 1
                self.send_response(HTTPStatus.PARTIAL_CONTENT)
                self.send_header("Content-Type", ctype)
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
                self.send_header("Content-Length", str(length))
                self.end_headers()
                with open(fpath, "rb") as f:
                    f.seek(start)
                    rem = length
                    while rem > 0:
                        chunk = f.read(min(65536, rem))
                        if not chunk:
                            break
                        self.wfile.write(chunk)
                        rem -= len(chunk)
            else:
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", ctype)
                self.send_header("Accept-Ranges", "bytes")
                self.send_header("Content-Length", str(size))
                self.end_headers()
                with open(fpath, "rb") as f:
                    while True:
                        chunk = f.read(65536)
                        if not chunk:
                            break
                        self.wfile.write(chunk)

        def _serve_vendor(self, rel_path: str) -> None:
            fpath = (VENDOR_DIR / rel_path.lstrip("/")).resolve()
            if not fpath.exists() or not fpath.is_file() or not str(fpath).startswith(str(VENDOR_DIR.resolve())):
                self.send_error(HTTPStatus.NOT_FOUND)
                return
            raw = fpath.read_bytes()
            ctype, _ = mimetypes.guess_type(str(fpath))
            self.send_response(HTTPStatus.OK)
            self.send_header("Content-Type", ctype or "application/octet-stream")
            self.send_header("Content-Length", str(len(raw)))
            self.send_header("Cache-Control", "public, max-age=86400")
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            qs = urllib.parse.parse_qs(parsed.query)

            if path.startswith("/vendor/"):
                self._serve_vendor(urllib.parse.unquote(path[len("/vendor/"):]))
                return

            if path in ("/", "/index.html"):
                html = HTML_PATH.read_bytes()
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(html)))
                self.end_headers()
                self.wfile.write(html)
                return

            if path == "/api/info":
                self._send_json({
                    "device": "GPU" if models.device != "cpu" else "CPU",
                    "gpu_name": models.gpu_name,
                    "deteksi_galat": DETEKSI_GALAT,
                    "models": temukan_model(),
                    "default_model": default_model,
                    "stream": monitor.get_status(),
                    "upload": uploader.get_status(),
                    "photos": photo_proc.get_history(),
                })
                return

            if path == "/api/map-data":
                markers = [p for p in photo_proc.get_history() if p.get("gps")]
                sertakan_contoh = qs.get("contoh", ["0"])[0] == "1"
                hasil_blok = muat_hasil_blok(sertakan_contoh=sertakan_contoh)
                kebun = muat_kebun(sertakan_contoh)
                poligon = rd.baca_blok(BLOK_DIR)
                ada_contoh = (ROOT / "outputs" / "contoh_dashboard" / "info_blok.json").exists()
                self._send_json({
                    **map_data,
                    "photo_markers": markers,
                    "hasil_blok": hasil_blok,
                    "rekap": {m: rd.hitung_rekap(hasil_blok, m, poligon, kebun) for m in ("fusi", "yolo")},
                    "kebun": [{"nama": k["nama"], "rings": [[[la, lo] for lo, la in r] for r in k["rings"]]} for k in kebun],
                    "ada_contoh": ada_contoh,
                })
                return

            if path == "/api/export":
                fmt = qs.get("format", ["geojson"])[0].lower()
                sumber = qs.get("sumber", ["fusi"])[0].lower()
                sertakan_contoh = qs.get("contoh", ["0"])[0] == "1"
                if fmt in ("xlsx", "pdf"):
                    try:
                        raw, ctype, fname = buat_dokumen(fmt, "yolo" if sumber == "yolo" else "fusi", sertakan_contoh)
                    except (OSError, ValueError) as exc:
                        self._send_json({"error": str(exc)}, HTTPStatus.CONFLICT)
                        return
                else:
                    raw, ctype, fname = buat_ekspor(fmt, sumber, photo_proc, sertakan_contoh=sertakan_contoh)
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", ctype)
                self.send_header("Content-Disposition", f'attachment; filename="{fname}"')
                self.send_header("Content-Length", str(len(raw)))
                self.end_headers()
                self.wfile.write(raw)
                return

            if path == "/api/ortho":
                try:
                    raw = gambar_ortho(qs.get("folder", [""])[0]).read_bytes()
                except (OSError, ValueError) as exc:
                    self._send_json({"error": str(exc)}, HTTPStatus.NOT_FOUND)
                    return
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "image/webp")
                self.send_header("Content-Length", str(len(raw)))
                self.send_header("Cache-Control", "private, max-age=86400")
                self.end_headers()
                self.wfile.write(raw)
                return

            if path == "/api/photo/history":
                self._send_json({"photos": photo_proc.get_history()})
                return

            if path == "/api/cameras":
                self._send_json({"cameras": pindai_kamera()})
                return

            if path == "/api/stream/status":
                self._send_json(monitor.get_status())
                return

            if path == "/api/stream/feed":
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=frame")
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                try:
                    for chunk in monitor.iter_mjpeg():
                        self.wfile.write(chunk)
                        self.wfile.flush()
                except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
                    pass
                return

            if path == "/api/upload/status":
                self._send_json(uploader.get_status())
                return

            if path == "/api/upload/preview":
                jpg = uploader.get_preview()
                if not jpg:
                    self.send_response(HTTPStatus.NO_CONTENT)
                    self.send_header("Content-Length", "0")
                    self.end_headers()
                    return
                self.send_response(HTTPStatus.OK)
                self.send_header("Content-Type", "image/jpeg")
                self.send_header("Content-Length", str(len(jpg)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(jpg)
                return

            if path.startswith("/media/"):
                self._serve_media(urllib.parse.unquote(path[len("/media/"):]))
                return

            self.send_error(HTTPStatus.NOT_FOUND)

        def do_POST(self) -> None:
            parsed = urllib.parse.urlparse(self.path)
            path = parsed.path
            qs = urllib.parse.parse_qs(parsed.query)

            try:
                if path == "/api/stream/start":
                    d = self._read_json()
                    st = monitor.start(
                        source=d.get("source", "1"),
                        model_path=d.get("model", default_model),
                        conf=float(d.get("conf", 0.35)),
                        imgsz=int(d.get("imgsz", 640)),
                        save_video=bool(d.get("save_video", False)),
                    )
                    self._send_json(st)
                    return

                if path == "/api/stream/stop":
                    self._send_json(monitor.stop())
                    return

                if path == "/api/stream/reset":
                    self._send_json(monitor.reset_count())
                    return

                if path == "/api/stream/config":
                    d = self._read_json()
                    self._send_json(monitor.update_conf(float(d.get("conf", 0.35))))
                    return

                if path == "/api/stream/snapshot":
                    d = self._read_json()
                    self._send_json(monitor.take_snapshot(tag=d.get("tag")))
                    return

                if path == "/api/photo/delete":
                    d = self._read_json()
                    hist = photo_proc.delete(str(d.get("id") or ""))
                    self._send_json({"photos": hist})
                    return

                if path == "/api/upload-photo":
                    length = int(self.headers.get("Content-Length") or 0)
                    if length <= 0:
                        self._send_json({"error": "File foto kosong."}, status=400)
                        return
                    orig_name = urllib.parse.unquote(qs.get("filename", ["foto.jpg"])[0])
                    model_path = qs.get("model", [default_model])[0]
                    conf = float(qs.get("conf", ["0.35"])[0])
                    ext = Path(orig_name).suffix.lower() or ".jpg"
                    if ext not in (".jpg", ".jpeg", ".png", ".webp", ".bmp"):
                        ext = ".jpg"

                    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
                    stamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")[:18]
                    safe_stem = re.sub(r"[^a-zA-Z0-9_-]+", "_", Path(orig_name).stem)[:36] or "foto"
                    dst = UPLOAD_DIR / f"{safe_stem}_{stamp}{ext}"

                    rem = length
                    with open(dst, "wb") as f:
                        while rem > 0:
                            chunk = self.rfile.read(min(131072, rem))
                            if not chunk:
                                break
                            f.write(chunk)
                            rem -= len(chunk)

                    res = photo_proc.process(dst, orig_name, model_path, conf=conf)
                    self._send_json(res)
                    return

                if path == "/api/upload":
                    length = int(self.headers.get("Content-Length") or 0)
                    if length <= 0:
                        self._send_json({"error": "File video kosong."}, status=400)
                        return
                    orig_name = urllib.parse.unquote(qs.get("filename", ["video.mp4"])[0])
                    model_path = qs.get("model", [default_model])[0]
                    conf = float(qs.get("conf", ["0.35"])[0])
                    ext = Path(orig_name).suffix.lower() or ".mp4"
                    if ext not in (".mp4", ".mov", ".avi", ".mkv", ".webm"):
                        ext = ".mp4"

                    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
                    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    safe_stem = re.sub(r"[^a-zA-Z0-9_-]+", "_", Path(orig_name).stem)[:36] or "upload"
                    dst = UPLOAD_DIR / f"{safe_stem}_{stamp}{ext}"

                    rem = length
                    with open(dst, "wb") as f:
                        while rem > 0:
                            chunk = self.rfile.read(min(131072, rem))
                            if not chunk:
                                break
                            f.write(chunk)
                            rem -= len(chunk)

                    st = uploader.start(dst, orig_name, model_path, conf=conf)
                    self._send_json(st)
                    return

                self.send_error(HTTPStatus.NOT_FOUND)
            except Exception as exc:
                self._send_json({"error": str(exc)}, status=400)

    return Handler


def jalankan_server(host: str = "127.0.0.1", port: int = 8080, default_model: str | None = None, buka_browser: bool = True) -> None:
    models_list = temukan_model()
    if default_model is None:
        # Prioritaskan model durian terlatih jika ada, fallback ke models/yolo11n.pt
        trained = [m["path"] for m in models_list if m["is_trained"]]
        default_model = trained[0] if trained else "models/yolo11n.pt"

    models = ModelCache()
    monitor = LiveMonitor(models)
    uploader = VideoUploadProcessor(models)
    photo_proc = PhotoUploadProcessor(models)
    map_data = muat_data_peta()
    handler = buat_handler(models, monitor, uploader, photo_proc, map_data, default_model)

    class ExclusiveHTTPServer(ThreadingHTTPServer):
        allow_reuse_address = False

    server = ExclusiveHTTPServer((host, port), handler)
    url = f"http://{host}:{port}"
    print("=" * 64)
    print("  DASHBOARD MONITORING DRONE & DETEKSI POHON DURIAN (YOLO11)")
    print("=" * 64)
    print(f"  Alamat      : {url}")
    print(f"  Perangkat   : {'GPU ' + models.gpu_name if models.device != 'cpu' else 'CPU'}")
    print(f"  Model aktif : {default_model}")
    if DETEKSI_GALAT:
        print(f"  PERHATIAN   : {DETEKSI_GALAT}")
    print("  Tekan Ctrl+C untuk menghentikan dashboard.")
    print("=" * 64, flush=True)

    if buka_browser:
        import webbrowser
        threading.Timer(0.8, lambda: webbrowser.open(url)).start()

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nMenghentikan dashboard...")
    finally:
        monitor.stop()
        server.server_close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Server Dashboard Monitoring Drone & Deteksi Durian YOLO11")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8080)
    parser.add_argument("--model", default=None, help="bobot YOLO11 default (mis. models/yolo11n.pt atau best.pt)")
    parser.add_argument("--tanpa-buka", action="store_true", help="jangan buka browser otomatis")
    args = parser.parse_args()
    jalankan_server(host=args.host, port=args.port, default_model=args.model, buka_browser=not args.tanpa_buka)


if __name__ == "__main__":
    main()
