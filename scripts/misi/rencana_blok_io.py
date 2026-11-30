"""Bagian bersama rencana_blok.py dan dem_dari_sampel.py: baca batas desa dan buat grid titik sampel ketinggian.

Grid harus identik di kedua skrip karena urutan titiknya dipakai sebagai kunci cache ketinggian.
"""
import re
import sys
from pathlib import Path

import numpy as np
from shapely import contains_xy
from shapely.geometry import Polygon

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from utm_lite import from_utm, to_utm  # noqa: E402


def read_polygons(path):
    """Poligon pertama dari KML (cincin luar) -> [(nama, [(lon, lat), ...])]."""
    text = Path(path).read_text(encoding="utf-8", errors="ignore")
    mark = re.search(r"<Placemark\b.*?</Placemark>", text, re.S).group(0)
    nm = re.search(r"<name>\s*(.*?)\s*</name>", mark, re.S)
    coords = re.search(r"<outerBoundaryIs>.*?<coordinates>(.*?)</coordinates>", mark, re.S).group(1)
    return [(nm.group(1) if nm else Path(path).stem, [tuple(map(float, c.split(",")[:2])) for c in coords.split()])]


def desa_utm(batas):
    """-> (nama, poligon desa dalam UTM, zona, belahan selatan?)."""
    name, ring = read_polygons(batas)[0]
    x, y, zone, south = to_utm([p[0] for p in ring], [p[1] for p in ring])
    return name, Polygon(zip(x, y)).buffer(0), zone, south


def grid_utm(desa, grid):
    """Titik pusat sel grid (UTM) yang berada di dalam desa, urut baris demi baris."""
    x0, y0, x1, y1 = desa.bounds
    gx, gy = np.meshgrid(np.arange(x0, x1, grid) + grid / 2, np.arange(y0, y1, grid) + grid / 2)
    m = contains_xy(desa, gx.ravel(), gy.ravel())
    return gx.ravel()[m], gy.ravel()[m]


def grid_sampel(batas, grid):
    """Titik sampel ketinggian (lon, lat) persis seperti yang dipakai rencana_blok.py."""
    _, desa, zone, south = desa_utm(batas)
    px, py = grid_utm(desa, grid)
    lon, lat = from_utm(px, py, zone, south)
    return np.asarray(lon), np.asarray(lat)
