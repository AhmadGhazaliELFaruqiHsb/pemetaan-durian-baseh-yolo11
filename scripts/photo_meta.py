"""Fungsi bantu bersama untuk metadata foto drone DJI (EXIF GPS + XMP drone-dji) dan jejak foto di tanah.

Dipakai cek_foto_drone.py dan buat_gcp_list.py. Jejak foto dihitung dengan asumsi kamera tegak lurus
(gimbal -90) di atas tanah datar setinggi RelativeAltitude, sehingga hanya perkiraan.
"""
import math
import re
from datetime import datetime

import cv2
import numpy as np
from PIL import Image

XMP_ATTR = re.compile(rb'drone-dji:(\w+)="([^"]*)"')
XMP_ELEM = re.compile(rb"<drone-dji:(\w+)>([^<]*)</drone-dji:\1>")
SENSOR_DIAG_35MM = 43.27  # diagonal film 35 mm, untuk menghitung sudut pandang dari focal length setara 35 mm


def dms_to_deg(dms, ref):
    deg = float(dms[0]) + float(dms[1]) / 60 + float(dms[2]) / 3600
    return -deg if ref in ("S", "W") else deg


def read_photo(path, sharpness=True):
    info = {"file": path.name, "path": path}
    with Image.open(path) as im:
        info["width"], info["height"] = im.size
        exif = im.getexif()
        gps = exif.get_ifd(0x8825)
        sub = exif.get_ifd(0x8769)
    info["model"] = exif.get(272, "")
    if 2 in gps and 4 in gps:
        info["lat"] = dms_to_deg(gps[2], gps.get(1, "N"))
        info["lon"] = dms_to_deg(gps[4], gps.get(3, "E"))
    t = sub.get(36867) or exif.get(306)
    info["time"] = datetime.strptime(t, "%Y:%m:%d %H:%M:%S") if t else None
    info["f35"] = float(sub.get(41989) or 0) or None
    exposure = sub.get(33434)
    info["shutter"] = f"1/{round(1 / float(exposure))}" if exposure else ""
    info["iso"] = sub.get(34855, "")
    # metadata DJI (tinggi relatif, sudut gimbal) ada di blok XMP di awal file
    head = path.read_bytes()[:256 * 1024]
    xmp = {k.decode(): v.decode() for k, v in XMP_ATTR.findall(head) + XMP_ELEM.findall(head)}
    for key, name in [("RelativeAltitude", "alt"), ("GimbalPitchDegree", "pitch"),
                      ("GimbalYawDegree", "yaw"), ("FlightYawDegree", "flight_yaw")]:
        if key in xmp:
            info[name] = float(xmp[key])
    if "yaw" not in info and "flight_yaw" in info:
        info["yaw"] = info["flight_yaw"]
    if sharpness:
        # ketajaman: varians Laplacian pada gambar yang diperkecil
        gray = cv2.imread(str(path), cv2.IMREAD_REDUCED_GRAYSCALE_4)
        info["sharpness"] = float(cv2.Laplacian(gray, cv2.CV_64F).var()) if gray is not None else None
    return info


def footprint_size(p):
    """Lebar dan tinggi cakupan foto di tanah (meter), dari tinggi relatif dan focal length setara 35 mm."""
    if not p.get("f35") or not p.get("alt"):
        return None
    half_diag = SENSOR_DIAG_35MM / (2 * p["f35"])
    aspect_diag = math.hypot(p["width"], p["height"])
    w = 2 * p["alt"] * half_diag * p["width"] / aspect_diag
    h = 2 * p["alt"] * half_diag * p["height"] / aspect_diag
    return w, h


def corners(p):
    """Sudut jejak foto dalam UTM; sisi atas foto menghadap arah yaw gimbal (searah jarum jam dari utara)."""
    w, h = p["fw"], p["fh"]
    yaw = math.radians(p.get("yaw", 0.0))
    local = np.array([[-w / 2, h / 2], [w / 2, h / 2], [w / 2, -h / 2], [-w / 2, -h / 2]])
    east = local[:, 0] * math.cos(yaw) + local[:, 1] * math.sin(yaw)
    north = -local[:, 0] * math.sin(yaw) + local[:, 1] * math.cos(yaw)
    return np.stack([p["x"] + east, p["y"] + north], axis=1)


def ground_to_pixel(p, gx, gy):
    """Perkiraan posisi piksel (kolom, baris) titik tanah UTM (gx, gy) pada foto p; kebalikan dari corners()."""
    yaw = math.radians(p.get("yaw", 0.0))
    de, dn = gx - p["x"], gy - p["y"]
    u = de * math.cos(yaw) - dn * math.sin(yaw)  # ke kanan foto
    v = de * math.sin(yaw) + dn * math.cos(yaw)  # ke atas foto
    return p["width"] / 2 + u / p["fw"] * p["width"], p["height"] / 2 - v / p["fh"] * p["height"]
