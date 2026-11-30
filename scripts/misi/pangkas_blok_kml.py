"""Potong poligon blok (blok_XX.kml) dengan area yang dipetakan (mis. tanpa sawah), untuk diimpor ke AerialNav.

Contoh:
    python scripts/pangkas_blok_kml.py --blok 5-10 --area data/lapangan/blok/area_hutan_blok05_10.kml
Keluaran: data/lapangan/blok/blok_XX_hutan.kml
"""
import argparse
import re
import sys
from pathlib import Path

import numpy as np
from shapely.geometry import Polygon
from shapely.ops import unary_union

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from utm_lite import from_utm, to_utm  # noqa: E402

p = argparse.ArgumentParser()
p.add_argument("--blok", default="5-10")
p.add_argument("--area", type=Path, default=Path("data/lapangan/blok/area_hutan_blok05_10.kml"))
p.add_argument("--blok-dir", type=Path, default=Path("data/lapangan/blok"))
p.add_argument("--akhiran", default="hutan")
args = p.parse_args()
a, _, b = args.blok.partition("-")


def rings(path):
    t = Path(path).read_text(encoding="utf-8")
    return [[tuple(map(float, c.split(",")[:2])) for c in m.split()]
            for m in re.findall(r"<outerBoundaryIs>.*?<coordinates>(.*?)</coordinates>", t, re.S)]


r0 = rings(args.area)[0]
_, _, Z, S = to_utm([q[0] for q in r0], [q[1] for q in r0])


def poly(r):
    x, y, _, _ = to_utm([q[0] for q in r], [q[1] for q in r], Z, S)
    return Polygon(zip(np.atleast_1d(x), np.atleast_1d(y))).buffer(0)


area = unary_union([poly(r) for r in rings(args.area)])
for n in range(int(a), int(b or a) + 1):
    g = unary_union([poly(r) for r in rings(args.blok_dir / f"blok_{n:02d}.kml")]).intersection(area)
    g = g.buffer(-8, join_style=2).buffer(8, join_style=2)  # buang ekor/serpihan sempit (< 16 m) di tepi potongan
    parts = [g] if g.geom_type == "Polygon" else [q for q in getattr(g, "geoms", []) if q.geom_type == "Polygon"]
    parts = [q for q in parts if q.area > 2000]  # buang serpihan kecil (< 0,2 ha)
    pm = []
    for q in parts:
        ex = np.array(q.simplify(1).exterior.coords)
        lo, la = from_utm(ex[:, 0], ex[:, 1], Z, S)
        pm.append(f"<Placemark><name>Blok {n:02d} {args.akhiran}</name><Polygon><outerBoundaryIs><LinearRing><coordinates>"
                  + " ".join(f"{x:.7f},{y:.7f},0" for x, y in zip(lo, la)) + "</coordinates></LinearRing></outerBoundaryIs></Polygon></Placemark>")
    out = args.blok_dir / f"blok_{n:02d}_{args.akhiran}.kml"
    out.write_text('<?xml version="1.0" encoding="UTF-8"?><kml xmlns="http://www.opengis.net/kml/2.2"><Document>'
                   f"<name>Baseh Blok {n:02d} {args.akhiran}</name>" + "".join(pm) + "</Document></kml>", encoding="utf-8")
    print(out, f"{sum(q.area for q in parts) / 1e4:.1f} ha, {len(parts)} poligon")
