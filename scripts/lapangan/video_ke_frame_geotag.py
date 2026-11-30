"""Ubah video drone DJI menjadi foto JPG bergeotag memakai file subtitle .SRT (metode video, CD-1 subbab 1.2).

Syarat: saat merekam, Camera -> Video Subtitles = ON di DJI Fly, sehingga ada file .SRT bernama
sama dengan videonya (DJI_0001.MP4 + DJI_0001.SRT). SRT berisi waktu, GPS, dan tinggi untuk setiap frame.

Frame bisa diambil setiap N detik (--every) atau setiap N meter perpindahan (--every-m, lebih cocok
untuk orthomosaic karena jarak antarfoto tetap walaupun kecepatan drone berubah). Setiap frame diberi
EXIF GPS + waktu + focal length dan XMP tinggi relatif, sehingga bisa langsung dibaca
cek_foto_drone.py dan software fotogrametri (WebODM/ODM, Metashape).

Catatan: SRT DJI tidak menyimpan sudut gimbal. Pastikan gimbal -90 derajat saat merekam.

Contoh:
    python scripts/video_ke_frame_geotag.py data/raw/20261106/blok_A/DJI_0001.MP4 --every-m 15
    python scripts/cek_foto_drone.py data/raw/20261106/blok_A/frames_DJI_0001
"""
import argparse
import bisect
import csv
import math
import re
from datetime import datetime, timedelta
from pathlib import Path

import cv2
from PIL import Image
from PIL.TiffImagePlugin import IFDRational

parser = argparse.ArgumentParser()
parser.add_argument("video", type=Path)
parser.add_argument("--srt", type=Path, default=None, help="default: file .SRT bernama sama dengan video")
group = parser.add_mutually_exclusive_group()
group.add_argument("--every", type=float, default=None, help="ambil frame setiap N detik")
group.add_argument("--every-m", type=float, default=None, help="ambil frame setiap N meter perpindahan")
parser.add_argument("--f35", type=float, default=None,
                    help="focal length setara 35 mm untuk EXIF (default dari SRT 'focal_len', jika ada)")
parser.add_argument("--model", default="DJI video", help="nama kamera untuk EXIF")
parser.add_argument("--out", type=Path, default=None, help="default: <folder video>/frames_<nama video>")
parser.add_argument("--quality", type=int, default=95)
args = parser.parse_args()
if args.every is None and args.every_m is None:
    args.every = 1.0

NUM = r"([-+]?\d+(?:\.\d+)?)"
# format DJI Fly baru (Mini 3/4, Air 2S/3, Mavic 3): [latitude: -7.33] [longitude: 109.19] [rel_alt: 90.0 abs_alt: 400.1]
PATTERNS = {
    "lat": re.compile(r"\[\s*latitude\s*:\s*" + NUM),
    "lon": re.compile(r"\[\s*longt?itude\s*:\s*" + NUM),  # sebagian firmware DJI menulis "longtitude"
    "rel_alt": re.compile(r"rel_alt\s*:\s*" + NUM),
    "abs_alt": re.compile(r"abs_alt\s*:\s*" + NUM),
    "focal": re.compile(r"focal_len\s*:\s*" + NUM),
    "iso": re.compile(r"\[\s*iso\s*:\s*" + NUM),
    "shutter": re.compile(r"shutter\s*:\s*1/" + NUM),
}
# format DJI lama (Phantom 4, Mavic Pro): GPS(109.19,-7.33,19) ... BAROMETER:90.1
OLD_GPS = re.compile(r"GPS\s*\(\s*" + NUM + r"\s*,\s*" + NUM + r"\s*,\s*" + NUM + r"\s*\)")
OLD_BARO = re.compile(r"BAROMETER\s*:\s*" + NUM)
TIME = re.compile(r"(\d{4}-\d{2}-\d{2})\s+(\d{2}:\d{2}:\d{2})(?:[.,](\d{1,3}))?")
CUE = re.compile(r"(\d+):(\d+):(\d+)[,.](\d+)\s*-->")


def parse_srt(path):
    """Kembalikan daftar entri SRT terurut waktu: dict(t=detik sejak awal video, lat, lon, ...)."""
    text = path.read_text(encoding="utf-8", errors="ignore")
    entries = []
    for block in re.split(r"\n\s*\n", text.replace("\r\n", "\n")):
        cue = CUE.search(block)
        if not cue:
            continue
        h, m, s, ms = map(int, cue.groups())
        e = {"t": h * 3600 + m * 60 + s + ms / 1000}
        for key, pat in PATTERNS.items():
            found = pat.search(block)
            if found:
                e[key] = float(found.group(1))
        old = OLD_GPS.search(block)
        if old and "lat" not in e:
            e["lon"], e["lat"] = float(old.group(1)), float(old.group(2))
            baro = OLD_BARO.search(block)
            if baro:
                e["rel_alt"] = float(baro.group(1))
        stamp = TIME.search(block)
        if stamp:
            frac = (stamp.group(3) or "0").ljust(3, "0")
            e["time"] = datetime.strptime(f"{stamp.group(1)} {stamp.group(2)}", "%Y-%m-%d %H:%M:%S") \
                + timedelta(milliseconds=int(frac))
        # entri tanpa fix GPS (0,0) dibuang
        if "lat" in e and "lon" in e and not (e["lat"] == 0 and e["lon"] == 0):
            entries.append(e)
    entries.sort(key=lambda e: e["t"])
    return entries


def distance_m(a, b):
    """Jarak horizontal dua titik lat/lon (pendekatan equirectangular, cukup untuk jarak pendek)."""
    k = math.cos(math.radians((a["lat"] + b["lat"]) / 2))
    return math.hypot((b["lon"] - a["lon"]) * k, b["lat"] - a["lat"]) * 111_320


def to_dms(value):
    v = abs(value)
    d, m = int(v), int(v % 1 * 60)
    s = (v - d - m / 60) * 3600
    return IFDRational(d), IFDRational(m), IFDRational(round(s * 10000), 10000)


def save_geotagged(frame_bgr, path, e, f35):
    im = Image.fromarray(cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB))
    exif = im.getexif()
    exif[271] = "DJI"
    exif[272] = args.model
    sub = exif.get_ifd(0x8769)
    if e.get("time"):
        sub[36867] = e["time"].strftime("%Y:%m:%d %H:%M:%S")
        sub[37521] = f"{e['time'].microsecond // 1000:03d}"  # SubSecTimeOriginal
    if f35:
        sub[41989] = int(round(f35))
    if e.get("iso"):
        sub[34855] = int(e["iso"])
    if e.get("shutter"):
        sub[33434] = IFDRational(1, int(round(e["shutter"])))
    gps = exif.get_ifd(0x8825)
    gps.update({0: b"\x02\x03\x00\x00", 1: "S" if e["lat"] < 0 else "N", 2: to_dms(e["lat"]),
                3: "W" if e["lon"] < 0 else "E", 4: to_dms(e["lon"])})
    if e.get("abs_alt") is not None:
        gps.update({5: 0 if e["abs_alt"] >= 0 else 1, 6: IFDRational(round(abs(e["abs_alt"]) * 1000), 1000)})
    xmp_attrs = ""
    if e.get("rel_alt") is not None:
        xmp_attrs += f' drone-dji:RelativeAltitude="{e["rel_alt"]:+.3f}"'
    if e.get("abs_alt") is not None:
        xmp_attrs += f' drone-dji:AbsoluteAltitude="{e["abs_alt"]:+.3f}"'
    if e.get("yaw") is not None:
        xmp_attrs += f' drone-dji:FlightYawDegree="{e["yaw"]:.1f}"'
    xmp = ('<x:xmpmeta xmlns:x="adobe:ns:meta/"><rdf:RDF xmlns:rdf="http://www.w3.org/1999/02/22-rdf-syntax-ns#">'
           f'<rdf:Description xmlns:drone-dji="http://www.dji.com/drone-dji/1.0/"{xmp_attrs}/>'
           "</rdf:RDF></x:xmpmeta>").encode()
    im.save(path, exif=exif, xmp=xmp, quality=args.quality)


def bearing(a, b):
    """Arah gerak (derajat dari utara, searah jarum jam) dari titik a ke b."""
    k = math.cos(math.radians((a["lat"] + b["lat"]) / 2))
    return math.degrees(math.atan2((b["lon"] - a["lon"]) * k, b["lat"] - a["lat"])) % 360


srt = args.srt or next((p for p in (args.video.with_suffix(".SRT"), args.video.with_suffix(".srt")) if p.exists()),
                       None)
if srt is None or not srt.exists():
    raise SystemExit(f"File SRT untuk {args.video.name} tidak ditemukan. Nyalakan 'Video Subtitles' di DJI Fly, "
                     "atau berikan --srt.")
entries = parse_srt(srt)
if not entries:
    raise SystemExit(f"{srt.name}: tidak ada entri GPS yang terbaca (format SRT tidak dikenal atau GPS belum fix).")
times = [e["t"] for e in entries]
f35 = args.f35 or next((e["focal"] for e in entries if e.get("focal")), None)

cap = cv2.VideoCapture(str(args.video))
fps = cap.get(cv2.CAP_PROP_FPS)
n_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
print(f"Video : {args.video.name}, {n_frames / fps:.1f} s, {fps:.2f} fps, "
      f"{int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))}x{int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))}")
print(f"SRT   : {srt.name}, {len(entries)} entri GPS, focal 35 mm = {f35 or 'tidak diketahui'}")
if not f35:
    print("PERINGATAN: focal length tidak diketahui; berikan --f35 agar GSD/jejak foto bisa dihitung.")

out = args.out or args.video.parent / f"frames_{args.video.stem}"
out.mkdir(parents=True, exist_ok=True)

rows, last, next_t, i = [], None, 0.0, 0
while True:
    if not cap.grab():  # baca berurutan: lebih akurat daripada lompat (seek) pada video H.264/H.265
        break
    t = i / fps
    i += 1
    k = bisect.bisect_right(times, t) - 1
    if k < 0:
        continue
    e = dict(entries[k])
    if args.every is not None:
        if t + 1e-6 < next_t:
            continue
        next_t += args.every
    elif last is not None and distance_m(last, e) < args.every_m:
        continue
    ok, frame = cap.retrieve()
    if not ok:
        break
    nxt = entries[min(k + 1, len(entries) - 1)]
    if distance_m(e, nxt) > 0.05:
        e["yaw"] = bearing(e, nxt)
    name = f"{args.video.stem}_{t:08.3f}s.jpg"
    save_geotagged(frame, out / name, e, f35)
    rows.append({"file": name, "t_video_s": round(t, 3), "time": e.get("time", ""), "lat": e["lat"],
                 "lon": e["lon"], "rel_alt": e.get("rel_alt"), "abs_alt": e.get("abs_alt"),
                 "jarak_dari_sebelumnya_m": round(distance_m(last, e), 1) if last else ""})
    last = e
cap.release()

if rows:
    with open(out / "frames.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
track = sum(distance_m(a, b) for a, b in zip(entries[:-1], entries[1:]))
print(f"Hasil : {len(rows)} frame bergeotag dari lintasan {track:.0f} m -> {out}")
print(f"Lanjut: python scripts/cek_foto_drone.py \"{out}\"")
