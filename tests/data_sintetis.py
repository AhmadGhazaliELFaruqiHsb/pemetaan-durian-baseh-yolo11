"""Pembuat data sintetis untuk uji otomatis (tests/jalankan_uji.py). Bukan data untuk training."""
import csv
import json
from datetime import datetime, timedelta
from pathlib import Path

import cv2
import numpy as np
import rasterio
from openpyxl import load_workbook
from PIL import Image
from PIL.TiffImagePlugin import IFDRational as R
from rasterio.transform import from_origin
from rasterio.warp import transform

CRS = "EPSG:32749"
ORIGIN_LONLAT = (109.19, -7.33)  # sekitar Desa Baseh


def origin_utm():
    (x0,), (y0,) = transform("EPSG:4326", CRS, [ORIGIN_LONLAT[0]], [ORIGIN_LONLAT[1]])
    return x0, y0


def to_lonlat(xs, ys):
    lon, lat = transform(CRS, "EPSG:4326", list(xs), list(ys))
    return list(zip(lon, lat))


def kml(path, polys):
    """polys: list of (nama, [(lon, lat), ...])."""
    pm = "".join(f"<Placemark><name>{n}</name><Polygon><outerBoundaryIs><LinearRing><coordinates>"
                 + " ".join(f"{a},{b},0" for a, b in ring)
                 + "</coordinates></LinearRing></outerBoundaryIs></Polygon></Placemark>" for n, ring in polys)
    Path(path).write_text(f'<?xml version="1.0"?><kml xmlns="http://www.opengis.net/kml/2.2"><Document>{pm}'
                          "</Document></kml>", encoding="utf-8")


def isi_formulir(template, out, sheet_rows):
    """Salin formulir kosong lalu tambahkan baris: {nama_sheet: [list nilai, ...]}."""
    wb = load_workbook(template)
    for sheet, rows in sheet_rows.items():
        for r in rows:
            wb[sheet].append(r)
    wb.save(out)


def _dms(v):
    v = abs(v)
    d, m = int(v), int(v % 1 * 60)
    return R(d), R(m), R(round((v - d - m / 60) * 3600 * 10000), 10000)


def foto_dji(folder, n_jalur=3, per_jalur=12, anomali=True):
    """Foto JPG mirip DJI (EXIF GPS + XMP drone-dji) pola bolak-balik 90 m. Kembalikan nama foto bermasalah."""
    folder.mkdir(parents=True, exist_ok=True)
    x0, y0 = origin_utm()
    rng = np.random.default_rng(0)
    t, n, bad = datetime(2026, 11, 6, 10, 0, 0), 0, {}
    for li in range(n_jalur):
        north = li % 2 == 0
        for k in range(per_jalur):
            n += 1
            x = x0 + li * 52
            y = y0 + (k * 10 if north else (per_jalur - 1 - k) * 10)
            pitch, alt, gps = -90.0, 90.0, True
            img = (rng.normal(0, 40, (300, 400, 3)) + [70, 110, 60]).clip(0, 255).astype(np.uint8)
            if anomali and n == 5:
                pitch = -60.0
                bad[n] = "miring"
            if anomali and n == 9:
                alt = 130.0
                bad[n] = "tinggi"
            if anomali and n == 14:
                gps = False
                bad[n] = "gps"
            if anomali and n == 20:
                img = cv2.GaussianBlur(img, (15, 15), 6)
                bad[n] = "blur"
            im = Image.fromarray(img)
            ex = im.getexif()
            ex[272] = "FC8482"
            sub = ex.get_ifd(0x8769)
            sub[36867] = t.strftime("%Y:%m:%d %H:%M:%S")
            sub[41989] = 24
            sub[33434] = R(1, 1250)
            if gps:
                (lon, lat), = to_lonlat([x], [y])
                ex.get_ifd(0x8825).update({1: "S", 2: _dms(lat), 3: "E", 4: _dms(lon)})
            yaw = 0.0 if north else 180.0
            xmp = ('<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
                   f'<rdf:Description xmlns:drone-dji="http://www.dji.com/drone-dji/1.0/" drone-dji:RelativeAltitude="+{alt:.2f}" '
                   f'drone-dji:GimbalPitchDegree="{pitch:.2f}" drone-dji:GimbalYawDegree="{yaw:.2f}"/></rdf:RDF></x:xmpmeta>').encode()
            im.save(folder / f"DJI_{n:04d}.JPG", exif=ex, xmp=xmp, quality=92)
            t += timedelta(seconds=2)
    return {f"DJI_{k:04d}.JPG": v for k, v in bad.items()}


def video_srt(folder, ortho="data/orthomosaic/uji_sintetis.tif", speed=5.0, fps=30):
    """Video drone 2 jalur di atas orthomosaic uji + SRT format DJI Fly. Kembalikan panjang lintasan (m)."""
    folder.mkdir(parents=True, exist_ok=True)
    src = rasterio.open(ortho)
    img = np.transpose(src.read([1, 2, 3]), (1, 2, 0))[..., ::-1].copy()
    gsd, W, H = abs(src.transform.a), 640, 360
    scale = 40.0 / W / gsd
    vw = cv2.VideoWriter(str(folder / "DJI_0001.MP4"), cv2.VideoWriter_fourcc(*"mp4v"), fps, (W, H))
    t0, srt, n, track = datetime(2026, 11, 6, 10, 15), [], 0, 0.0
    for xm, ya, yb in [(25.0, 20.0, 70.0), (65.0, 70.0, 20.0)]:
        steps = int(abs(yb - ya) / speed * fps)
        track += abs(yb - ya)
        for k in range(steps):
            ym = ya + (yb - ya) * k / steps
            cx, cy = xm / gsd, ym / gsd
            M = cv2.getRotationMatrix2D((cx, cy), 0 if yb < ya else 180, 1 / scale)
            M[:, 2] += [W / 2 - cx, H / 2 - cy]
            vw.write(cv2.warpAffine(img, M, (W, H)))
            ex, ny = src.transform * (cx, cy)
            (lon, lat), = to_lonlat([ex], [ny])
            t = n / fps
            ts = t0 + timedelta(seconds=t)
            n += 1
            f = lambda s: f"{int(s // 3600):02d}:{int(s % 3600 // 60):02d}:{int(s % 60):02d},{int(s % 1 * 1000):03d}"
            srt.append(f"{n}\n{f(t)} --> {f(t + 1 / fps)}\n<font size=\"28\">FrameCnt: {n}\n"
                       f"{ts:%Y-%m-%d %H:%M:%S}.{ts.microsecond // 1000:03d}\n[iso: 100] [shutter: 1/1000.0] "
                       f"[focal_len: 24.00] [latitude: {lat:.6f}] [longitude: {lon:.6f}] "
                       f"[rel_alt: 90.000 abs_alt: 402.517] </font>\n")
    vw.release()
    (folder / "DJI_0001.SRT").write_text("\n".join(srt), encoding="utf-8")
    return track


def video_objek_bergerak(path, n_objek=3, bus="data/raw/bus.jpg"):
    """Video 640x360: n_objek bus tegak bergantian bergerak dari atas ke bawah melewati garis tengah."""
    obj = cv2.resize(cv2.imread(bus), (180, 240))
    W, H, fps = 640, 360, 30
    vw = cv2.VideoWriter(str(path), cv2.VideoWriter_fourcc(*"mp4v"), fps, (W, H))
    bg = np.full((H, W, 3), (60, 110, 70), np.uint8)
    for i in range(n_objek):
        x = 100 + i * 170
        for y in np.linspace(-240, H, 90).astype(int):
            fr = bg.copy()
            y0, y1 = max(0, y), min(H, y + 240)
            if y1 > y0:
                fr[y0:y1, x:x + 180] = obj[y0 - y:y1 - y]
            vw.write(fr)
        for _ in range(10):
            vw.write(bg)
    vw.release()
    return n_objek


def chm_kebun(folder):
    """DSM/DTM lereng 30% berisi 16 durian (2 pasang tajuk menyatu), pisang, nangka + box 'YOLO' berkesalahan khas.

    Kembalikan dict jumlah sebenarnya dan harapan hasil fusi.
    """
    folder.mkdir(parents=True, exist_ok=True)
    res, N = 0.05, 2400
    x0, y0 = origin_utm()
    tf = from_origin(x0, y0, res, res)
    yy, xx = np.mgrid[0:N, 0:N] * res
    ground = 300 + 0.30 * yy + 2 * np.sin(xx / 15)
    rng = np.random.default_rng(7)
    iso = [(15, 15), (40, 12), (70, 18), (100, 15), (20, 45), (55, 40), (95, 45), (15, 75), (45, 80), (80, 70),
           (105, 100), (30, 105)]
    trees = [(x, y, rng.uniform(15, 25), rng.uniform(4, 5), "durian") for x, y in iso]
    for cx, cy in [(65, 100), (95, 75)]:
        trees += [(cx - 3, cy, rng.uniform(17, 22), 4.5, "durian"), (cx + 3, cy, rng.uniform(17, 22), 4.5, "durian")]
    trees += [(x, y, 3.0, 2.0, "pisang") for x, y in [(30, 60), (60, 60), (85, 30)]]
    trees += [(x, y, 14.0, 4.0, "nangka") for x, y in [(110, 60), (50, 20)]]
    canopy = np.zeros((N, N), np.float32)
    for x, y, h, Rr, _ in trees:
        r2 = ((xx - x) ** 2 + (yy - y) ** 2) / Rr ** 2
        canopy = np.maximum(canopy, np.where(r2 < 1, h * np.clip(1 - r2, 0, None) ** 0.6 + 0.3 * h, 0))
    dsm = ground + canopy + rng.normal(0, 0.1, (N, N))
    for name, arr in [("dsm", dsm), ("dtm", ground)]:
        with rasterio.open(folder / f"uji_{name}.tif", "w", driver="GTiff", width=N, height=N, count=1,
                           dtype="float32", crs=CRS, transform=tf, compress="deflate") as d:
            d.write(arr.astype(np.float32), 1)

    def box(x, y, hw, hh, kelas, conf):
        X = [x - hw, x + hw, x + hw, x - hw, x - hw]
        Y = [y - hh, y - hh, y + hh, y + hh, y - hh]
        ring = to_lonlat([x0 + v for v in X], [y0 - v for v in Y])
        return {"type": "Feature", "properties": {"kelas": kelas, "confidence": conf},
                "geometry": {"type": "Polygon", "coordinates": [[list(p) for p in ring]]}}

    F = [box(x, y, Rr, Rr, "durian", 0.85) for k, (x, y, h, Rr, _) in enumerate(trees[:12]) if k != 11]
    F.append(box(16.5, 16, 3.5, 3.5, "durian", 0.55))                            # box ganda
    F += [box(cx, cy, 7.5, 4.5, "durian", 0.7) for cx, cy in [(65, 100), (95, 75)]]  # tajuk menyatu
    F += [box(x, y, 2, 2, "durian", 0.45) for x, y in [(30, 60), (60, 60), (85, 30)]]  # pisang
    F.append(box(110, 60, 4, 4, "pohon_lain", 0.8))
    F.append(box(50, 20, 4, 4, "durian", 0.6))                                     # nangka salah kelas
    (folder / "uji_tajuk_box.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": F}))
    durian_xy = [(x0 + x, y0 - y) for x, y, *_ , j in trees if j == "durian"]
    return {"durian_asli": 16, "box_yolo_durian": 18, "fusi_harapan": 16, "kandidat_harapan": 1,
            "durian_xy": durian_xy}


def ground_truth_ortho(path="data/orthomosaic/uji_sintetis_ground_truth.csv"):
    return [(float(r["x"]), float(r["y"])) for r in csv.DictReader(open(path))]
