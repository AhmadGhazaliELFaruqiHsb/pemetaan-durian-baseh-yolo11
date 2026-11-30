"""Buat peta sebaran dan rekap jumlah pohon untuk mitra (CD-1 kebutuhan 5 dan luaran 4).

Masukan : titik pohon GeoJSON (keluaran detect_to_geojson.py, boleh lebih dari satu blok),
          batas desa (KML dari baseh.desa.id), dan opsional poligon wilayah rekap (kebun/dusun/blok).
Keluaran (outputs/rekap/):
    peta_sebaran.png / .pdf   peta siap cetak: orthomosaic (opsional), titik pohon, batas, skala, arah utara
    rekap_pohon.xlsx          sheet Rekap (jumlah, luas, kerapatan per wilayah) + Daftar_Pohon
    pohon_durian.kml          dibuka di Google Earth / Google Maps (paling mudah untuk pengguna nonteknis)
    pohon_durian.geojson      untuk QGIS

Contoh:
    python scripts/rekap_peta.py outputs/blok_A_pohon.geojson outputs/blok_B_pohon.geojson \
        --batas data/lapangan/batas_desa_baseh.kml --wilayah data/lapangan/batas_kebun_semua.kml \
        --ortho data/orthomosaic/blok_A.tif
"""
import argparse
import json
import sys
from datetime import date
from pathlib import Path

import matplotlib
import numpy as np
import rasterio
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from rasterio.enums import Resampling
from rasterio.warp import transform as reproject_points

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "common"))
from geo_utils import inside, read_points_geojson, read_polygons, to_utm  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

parser = argparse.ArgumentParser()
parser.add_argument("deteksi", type=Path, nargs="+", help="GeoJSON titik pohon")
parser.add_argument("--batas", type=Path, default=None, help="batas desa (KML/GeoJSON); titik di luar dibuang")
parser.add_argument("--wilayah", type=Path, default=None, help="poligon wilayah rekap: kebun, dusun, atau blok")
parser.add_argument("--ortho", type=Path, nargs="*", default=[], help="orthomosaic untuk latar peta (opsional)")
parser.add_argument("--min-conf", type=float, default=0.0)
parser.add_argument("--kelas", default="durian", help="hanya titik berkelas ini (properti 'kelas')")
parser.add_argument("--judul", default="Peta Sebaran Pohon Durian Desa Baseh")
parser.add_argument("--out", type=Path, default=Path("outputs/rekap"))
args = parser.parse_args()


def area_ha(ring_xy):
    x, y = np.asarray(ring_xy).T
    return abs(np.dot(x, np.roll(y, 1)) - np.dot(y, np.roll(x, 1))) / 2 / 10_000


# 1. kumpulkan titik dari semua blok
lon, lat, props = [], [], []
for path in args.deteksi:
    lo, la, pr = read_points_geojson(path)
    keep = [i for i, p in enumerate(pr)
            if (p.get("confidence") or 0) >= args.min_conf and p.get("kelas", args.kelas) == args.kelas]
    lon += list(lo[keep])
    lat += list(la[keep])
    props += [dict(pr[i], sumber=path.stem) for i in keep]
lon, lat = np.array(lon), np.array(lat)
print(f"Titik masuk: {len(lon)} dari {len(args.deteksi)} file")

batas = read_polygons(args.batas) if args.batas else []
if batas:
    mask = np.zeros(len(lon), bool)
    for _, ring in batas:
        mask |= inside(ring, lon, lat)
    print(f"Di dalam batas desa: {mask.sum()} (dibuang {len(lon) - mask.sum()} di luar batas)")
    lon, lat, props = lon[mask], lat[mask], [p for p, m in zip(props, mask) if m]

x, y, crs = to_utm(lon, lat)

# 2. rekap per wilayah
wilayah = read_polygons(args.wilayah) if args.wilayah else []
zona = np.array(["(di luar wilayah)"] * len(lon), dtype=object)
rekap = []
for name, ring in wilayah:
    m = inside(ring, lon, lat)
    zona[m & (zona == "(di luar wilayah)")] = name
    rx, ry, _ = to_utm([p[0] for p in ring], [p[1] for p in ring], crs)
    ha = area_ha(np.column_stack([rx, ry]))
    rekap.append({"wilayah": name, "jumlah_pohon": int(m.sum()), "luas_ha": round(ha, 2),
                  "kerapatan_per_ha": round(m.sum() / ha, 1) if ha else None})
if batas:
    tot_ha = sum(area_ha(np.column_stack(to_utm([p[0] for p in r], [p[1] for p in r], crs)[:2])) for _, r in batas)
else:
    tot_ha = None
total = {"wilayah": "TOTAL (dalam batas desa)" if batas else "TOTAL", "jumlah_pohon": len(lon),
         "luas_ha": round(tot_ha, 2) if tot_ha else None,
         "kerapatan_per_ha": round(len(lon) / tot_ha, 2) if tot_ha else None}

print("\n=== Rekap jumlah pohon ===")
for r in rekap + [total]:
    extra = f", {r['luas_ha']} ha, {r['kerapatan_per_ha']} pohon/ha" if r["luas_ha"] else ""
    print(f"  {r['wilayah']}: {r['jumlah_pohon']} pohon{extra}")

args.out.mkdir(parents=True, exist_ok=True)

# 3. Excel
wb = Workbook()
ws = wb.active
ws.title = "Rekap"
ws.append([args.judul])
ws["A1"].font = Font(bold=True, size=13)
ws.append([f"Dibuat {date.today():%d-%m-%Y} dari {len(args.deteksi)} file deteksi; "
           f"jumlah = pohon yang tampak dari udara (pohon tertutup tajuk lain tidak terhitung)."])
ws.append([])
head = ["wilayah", "jumlah_pohon", "luas_ha", "kerapatan_per_ha"]
ws.append(head)
for c in ws[4]:
    c.font = Font(bold=True, color="FFFFFF")
    c.fill = PatternFill("solid", fgColor="2E7D32")
for r in rekap + [total]:
    ws.append([r[h] for h in head])
ws[ws.max_row][0].font = Font(bold=True)
for col, wdt in zip("ABCD", (34, 14, 10, 18)):
    ws.column_dimensions[col].width = wdt
ws2 = wb.create_sheet("Daftar_Pohon")
cols = ["no", "lat", "lon", "x_utm", "y_utm", "wilayah", "confidence", "diameter_tajuk_m", "sumber"]
ws2.append(cols)
for c in ws2[1]:
    c.font = Font(bold=True)
for i in range(len(lon)):
    p = props[i]
    ws2.append([i + 1, round(float(lat[i]), 7), round(float(lon[i]), 7), round(float(x[i]), 2), round(float(y[i]), 2),
                zona[i], p.get("confidence"), p.get("diameter_tajuk_m"), p.get("sumber")])
ws2.freeze_panes = "A2"
wb.save(args.out / "rekap_pohon.xlsx")

# 4. GeoJSON + KML
feats = [{"type": "Feature", "geometry": {"type": "Point", "coordinates": [float(lon[i]), float(lat[i])]},
          "properties": {"no": i + 1, "wilayah": zona[i], **{k: props[i].get(k) for k in
                                                               ("confidence", "diameter_tajuk_m", "sumber")}}}
         for i in range(len(lon))]
(args.out / "pohon_durian.geojson").write_text(json.dumps({"type": "FeatureCollection", "features": feats}))
kml = ['<?xml version="1.0" encoding="UTF-8"?>', '<kml xmlns="http://www.opengis.net/kml/2.2"><Document>',
       f"<name>{args.judul}</name>",
       '<Style id="pohon"><IconStyle><color>ff00c8ff</color><scale>0.5</scale><Icon>'
       "<href>http://maps.google.com/mapfiles/kml/shapes/shaded_dot.png</href></Icon></IconStyle></Style>",
       '<Style id="batas"><LineStyle><color>ff0000ff</color><width>2</width></LineStyle>'
       "<PolyStyle><fill>0</fill></PolyStyle></Style>"]
for name, ring in batas + wilayah:
    coords = " ".join(f"{a},{b},0" for a, b in ring)
    kml.append(f"<Placemark><name>{name}</name><styleUrl>#batas</styleUrl><Polygon><outerBoundaryIs><LinearRing>"
               f"<coordinates>{coords}</coordinates></LinearRing></outerBoundaryIs></Polygon></Placemark>")
kml.append(f"<Folder><name>Pohon ({len(lon)})</name>")
for i in range(len(lon)):
    d = props[i].get("diameter_tajuk_m")
    desc = f"Wilayah: {zona[i]}" + (f"; diameter tajuk ~{d} m" if d else "")
    kml.append(f"<Placemark><name>{i + 1}</name><description>{desc}</description><styleUrl>#pohon</styleUrl>"
               f"<Point><coordinates>{lon[i]:.7f},{lat[i]:.7f},0</coordinates></Point></Placemark>")
kml.append("</Folder></Document></kml>")
(args.out / "pohon_durian.kml").write_text("\n".join(kml), encoding="utf-8")

# 5. peta
fig, ax = plt.subplots(figsize=(8.27, 11.69))  # A4 tegak
extent_pts = [(x.min(), x.max(), y.min(), y.max())] if len(x) else []
for ortho in args.ortho:
    with rasterio.open(ortho) as src:
        f = max(1, int(max(src.width, src.height) / 2000))  # perkecil supaya ringan
        img = src.read([1, 2, 3], out_shape=(3, src.height // f, src.width // f), resampling=Resampling.average)
        alpha = src.dataset_mask(out_shape=(src.height // f, src.width // f)) > 0
        l, b, r, t = src.bounds
        (l, r), (b, t) = reproject_points(src.crs, crs, [l, r], [b, t])
    rgba = np.dstack([np.transpose(img, (1, 2, 0)), (alpha * 255).astype(np.uint8)])
    ax.imshow(rgba, extent=(l, r, b, t), zorder=0)
    extent_pts.append((l, r, b, t))
for name, ring in batas:
    bx, by, _ = to_utm([p[0] for p in ring], [p[1] for p in ring], crs)
    ax.plot(bx, by, "r-", lw=1.5, zorder=2, label="Batas desa" if name == batas[0][0] else None)
    extent_pts.append((bx.min(), bx.max(), by.min(), by.max()))
for k, (name, ring) in enumerate(wilayah):
    wx, wy, _ = to_utm([p[0] for p in ring], [p[1] for p in ring], crs)
    ax.plot(wx, wy, "-", color="#1565C0", lw=1, zorder=2, label="Wilayah rekap" if k == 0 else None)
    ax.annotate(name, (wx.mean(), wy.mean()), fontsize=7, color="#0D47A1", ha="center", zorder=4,
                bbox=dict(boxstyle="round,pad=0.2", fc="white", alpha=0.7, lw=0))
ax.scatter(x, y, s=10, c="#FFC107", edgecolors="k", linewidths=0.4, zorder=3, label=f"Pohon durian ({len(x)})")
if extent_pts:
    e = np.array(extent_pts)
    x0, x1, y0, y1 = e[:, 0].min(), e[:, 1].max(), e[:, 2].min(), e[:, 3].max()
    pad = 0.05 * max(x1 - x0, y1 - y0, 50)
    ax.set_xlim(x0 - pad, x1 + pad)
    ax.set_ylim(y0 - pad, y1 + pad)
ax.set_aspect("equal")
ax.ticklabel_format(useOffset=False, style="plain")
ax.tick_params(labelsize=7)
ax.set_xlabel(f"Easting (m), {crs}", fontsize=8)
ax.set_ylabel("Northing (m)", fontsize=8)
ax.set_title(args.judul, fontsize=12, fontweight="bold")
ax.legend(loc="lower left", fontsize=8, framealpha=0.9)
# skala batang dan arah utara
xmin, xmax = ax.get_xlim()
ymin, ymax = ax.get_ylim()
span = xmax - xmin
bar = 10 ** np.floor(np.log10(span / 4))
bar *= 5 if span / 4 >= 5 * bar else 2 if span / 4 >= 2 * bar else 1
bx0, by0 = xmax - 0.05 * span - bar, ymin + 0.04 * (ymax - ymin)
ax.plot([bx0, bx0 + bar], [by0, by0], "k-", lw=3, zorder=5)
ax.text(bx0 + bar / 2, by0 + 0.01 * (ymax - ymin), f"{bar:g} m", ha="center", va="bottom", fontsize=8, zorder=5)
ax.annotate("U", xy=(xmax - 0.06 * span, ymax - 0.04 * (ymax - ymin)),
            xytext=(xmax - 0.06 * span, ymax - 0.12 * (ymax - ymin)),
            arrowprops=dict(facecolor="black", width=3, headwidth=10), ha="center", fontsize=11, fontweight="bold")
fig.text(0.5, 0.02, f"Total {len(x)} pohon terdeteksi dari citra drone (YOLO11). Dibuat {date.today():%d-%m-%Y}. "
         "Pohon yang tertutup penuh tajuk lain tidak terhitung.", ha="center", fontsize=7)
fig.tight_layout(rect=(0, 0.03, 1, 1))
fig.savefig(args.out / "peta_sebaran.png", dpi=200)
fig.savefig(args.out / "peta_sebaran.pdf")
plt.close(fig)
print(f"\nKeluaran: {args.out} (peta_sebaran.png/.pdf, rekap_pohon.xlsx, pohon_durian.kml/.geojson)")
