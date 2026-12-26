"""Fungsi bantu bersama: tiling orthomosaic (GeoTIFF), batas wilayah (KML/GeoJSON), dan UTM."""
import json
import re
from pathlib import Path

import numpy as np
from matplotlib.path import Path as MplPath

try:
    from rasterio.warp import transform as reproject_points
    from rasterio.windows import Window
except ImportError:  # DLL rasterio kadang diblokir Smart App Control; poligon, titik, dan UTM tetap bisa dipakai
    reproject_points = Window = None
    try:
        from . import utm_lite
    except ImportError:
        import utm_lite


def tile_offsets(length, tile, overlap):
    """Posisi awal tile sepanjang satu sumbu; tile terakhir digeser agar menempel tepi raster."""
    if length <= tile:
        return [0]
    step = int(tile * (1 - overlap))
    offsets = list(range(0, length - tile, step))
    offsets.append(length - tile)
    return offsets


def iter_windows(width, height, tile, overlap):
    """Hasilkan (row, col, Window) untuk seluruh raster."""
    if Window is None:
        raise ImportError("rasterio tidak bisa dimuat (periksa apakah diblokir Windows), padahal dibutuhkan untuk tiling")
    for row in tile_offsets(height, tile, overlap):
        for col in tile_offsets(width, tile, overlap):
            yield row, col, Window(col, row, min(tile, width), min(tile, height))


def read_rgb(src, window):
    """Baca 3 band pertama sebagai array HxWx3 uint8 beserta mask piksel valid (HxW bool)."""
    data = src.read([1, 2, 3], window=window)
    # mask dari alpha/nodata GeoTIFF; 0 = tidak valid
    mask = src.dataset_mask(window=window) > 0
    if data.dtype != np.uint8:
        # orthomosaic 16-bit: rentangkan ke 0-255 per tile
        lo, hi = np.percentile(data[:, mask], [1, 99]) if mask.any() else (0, 1)
        data = np.clip((data - lo) / max(hi - lo, 1e-6) * 255, 0, 255).astype(np.uint8)
    return np.transpose(data, (1, 2, 0)), mask


def utm_crs(lon, lat):
    """Kode EPSG zona UTM untuk sebuah titik (Desa Baseh: EPSG:32749, UTM 49S)."""
    zone = int((lon + 180) // 6) + 1
    return f"EPSG:{(32600 if lat >= 0 else 32700) + zone}"


def to_utm(lons, lats, crs=None):
    """Ubah lon/lat WGS84 ke UTM; kembalikan (x, y, crs)."""
    lons, lats = list(lons), list(lats)
    crs = crs or utm_crs(float(np.mean(lons)), float(np.mean(lats)))
    if reproject_points is None:
        kode = int(str(crs).split(":")[-1])
        if not (32601 <= kode <= 32660 or 32701 <= kode <= 32760):
            raise ImportError(f"rasterio tidak bisa dimuat, dan tanpa rasterio hanya CRS UTM WGS84 yang didukung (bukan {crs})")
        x, y, *_ = utm_lite.to_utm(lons, lats, kode % 100, kode > 32700)
        return x, y, crs
    x, y = reproject_points("EPSG:4326", crs, lons, lats)
    return np.array(x), np.array(y), crs


def read_polygons(path):
    """Baca poligon dari KML atau GeoJSON -> list of (nama, [(lon, lat), ...]).

    Dipakai untuk batas desa (KML dari baseh.desa.id), batas kebun, atau batas dusun.
    Hanya cincin luar yang dibaca; lubang poligon diabaikan.
    """
    path = Path(path)
    polygons = []
    if path.suffix.lower() == ".kml":
        text = path.read_text(encoding="utf-8", errors="ignore")
        for i, mark in enumerate(re.findall(r"<Placemark\b.*?</Placemark>", text, re.S)):
            name = re.search(r"<name>\s*(.*?)\s*</name>", mark, re.S)
            name = re.sub(r"<!\[CDATA\[(.*?)\]\]>", r"\1", name.group(1)) if name else f"{path.stem}_{i + 1}"
            for outer in re.findall(r"<outerBoundaryIs>.*?<coordinates>(.*?)</coordinates>", mark, re.S):
                ring = [tuple(map(float, c.split(",")[:2])) for c in outer.split()]
                polygons.append((name, ring))
    else:
        data = json.loads(path.read_text(encoding="utf-8"))
        feats = data["features"] if data.get("type") == "FeatureCollection" else [data]
        for i, f in enumerate(feats):
            geom = f.get("geometry", f)
            props = f.get("properties") or {}
            name = str(props.get("name") or props.get("nama") or props.get("id") or f"{path.stem}_{i + 1}")
            if geom["type"] == "Polygon":
                rings = [geom["coordinates"][0]]
            elif geom["type"] == "MultiPolygon":
                rings = [p[0] for p in geom["coordinates"]]
            else:
                continue
            polygons += [(name, [tuple(c[:2]) for c in r]) for r in rings]
    if not polygons:
        raise ValueError(f"Tidak ada poligon di {path}")
    return polygons


def inside(ring_lonlat, lons, lats):
    """Mask titik (lon, lat) yang berada di dalam poligon."""
    return MplPath(np.asarray(ring_lonlat)).contains_points(np.column_stack([lons, lats]))


def read_points_geojson(path):
    """Baca titik dari GeoJSON (keluaran detect_to_geojson.py) -> (lon, lat, list properties)."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    pts = [f for f in data["features"] if f["geometry"]["type"] == "Point"]
    lon = np.array([f["geometry"]["coordinates"][0] for f in pts])
    lat = np.array([f["geometry"]["coordinates"][1] for f in pts])
    return lon, lat, [f["properties"] for f in pts]
