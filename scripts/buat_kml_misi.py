"""Buat KML area misi mapping (19 pita terbang) + titik lepas landas dari CD-2.

Sumber data: CD-2 Tabel 15 (pita, luas, ketinggian medan, titik lepas landas acuan,
ketinggian waypoint) dan Tabel 11 (ketinggian minimum titik lepas landas pengganti).

Setiap pita selebar 300 m (utara-selatan). Karena KML batas desa RTRW belum ada di
folder data, batas barat-timur pita DIPERKIRAKAN sebagai persegi panjang yang
berpusat di titik lepas landas acuan dengan lebar = luas / 300 m. Bila file
batas desa tersedia, pakai --batas untuk memotong pita mengikuti batas desa.

Keluaran (default outputs/misi_dronenation/):
  - rencana_misi_baseh.kml      : semua pita + titik take-off + kantor desa (Google Earth)
  - pita/Pxx.kml                : satu poligon per pita, untuk diimpor ke Drone Nation Mapper
  - parameter_misi.csv          : parameter terbang per pita

Contoh:
  python scripts/buat_kml_misi.py
  python scripts/buat_kml_misi.py --batas data/lapangan/batas_desa_rtrw.kml
"""
import argparse
import csv
import math
from pathlib import Path

LEBAR_PITA_M = 300.0
KANTOR_DESA = (-7.36344, 109.18600, 330)

# kode, luas ha, medan min, medan max, lat, lon, elev take-off, waypoint m, baterai
PITA = [
    ("P01", 20, 246, 374, -7.37060, 109.18530, 338, 116, 1),
    ("P02", 33, 246, 374, -7.36808, 109.18512, 373, 81, 2),
    ("P03", 30, 276, 362, -7.36539, 109.18439, 350, 92, 2),
    ("P04", 30, 276, 368, -7.36269, 109.18331, 329, 119, 2),
    ("P05", 30, 309, 400, -7.35999, 109.18258, 387, 93, 2),
    ("P06", 33, 324, 428, -7.35729, 109.18258, 428, 80, 2),
    ("P07", 31, 349, 460, -7.35459, 109.18331, 437, 103, 2),
    ("P08", 23, 364, 460, -7.35190, 109.18512, 426, 114, 1),
    ("P09", 20, 364, 485, -7.34920, 109.18566, 437, 128, 1),
    ("P10", 20, 396, 476, -7.34650, 109.18603, 432, 124, 1),
    ("P11", 21, 419, 549, -7.34380, 109.18621, 482, 147, 1),
    ("P12", 26, 460, 588, -7.34110, 109.18584, 519, 149, 2),
    ("P13", 22, 511, 588, -7.33841, 109.18675, 531, 137, 1),
    ("P14", 24, 522, 641, -7.33571, 109.18639, 598, 123, 1),
    ("P15", 24, 531, 682, -7.33301, 109.18584, 644, 118, 1),
    ("P16", 19, 578, 702, -7.33031, 109.18584, 625, 157, 1),
    ("P17", 23, 609, 714, -7.32761, 109.18494, 660, 134, 1),
    ("P18", 24, 632, 761, -7.32492, 109.18439, 706, 135, 1),
    ("P19", 6, 703, 781, -7.32294, 109.18331, 749, 112, 1),
]

# Tabel 11: titik lepas landas minimum (mdpl) agar waypoint <= 120 m
TAKEOFF_MIN = {"P09": 445, "P10": 436, "P11": 509, "P12": 548, "P13": 548,
               "P14": 601, "P16": 662, "P17": 674, "P18": 721}

M_PER_DEG_LAT = 110574.0


def m_per_deg_lon(lat):
    return 111320.0 * math.cos(math.radians(lat))


def ketinggian_misi(p):
    """Waypoint relatif take-off = (titik tertinggi - take-off) + 80, maks 120 m."""
    kode, _, _, mx, *_ , tko, wp, _ = p
    if kode in TAKEOFF_MIN:
        return 120, TAKEOFF_MIN[kode]
    return wp, tko


def kotak_pita(p):
    kode, luas, _, _, lat, lon, *_ = p
    dlat = LEBAR_PITA_M / 2 / M_PER_DEG_LAT
    lebar_ew = luas * 10000 / LEBAR_PITA_M
    dlon = lebar_ew / 2 / m_per_deg_lon(lat)
    return [(lon - dlon, lat - dlat), (lon + dlon, lat - dlat), (lon + dlon, lat + dlat),
            (lon - dlon, lat + dlat), (lon - dlon, lat - dlat)]


def potong_batas(ring, batas_kml):
    from shapely.geometry import Polygon
    import xml.etree.ElementTree as ET
    ns = {"k": "http://www.opengis.net/kml/2.2"}
    root = ET.parse(batas_kml).getroot()
    polys = []
    for c in root.iter("{http://www.opengis.net/kml/2.2}coordinates"):
        pts = [tuple(map(float, t.split(",")[:2])) for t in c.text.split()]
        if len(pts) >= 4:
            polys.append(Polygon(pts))
    if not polys:
        return ring
    batas = max(polys, key=lambda g: g.area)
    g = Polygon(ring).intersection(batas)
    if g.is_empty:
        return ring
    if g.geom_type == "MultiPolygon":
        g = max(g.geoms, key=lambda x: x.area)
    return list(g.exterior.coords)


def coords_str(ring):
    return " ".join(f"{x:.6f},{y:.6f},0" for x, y in ring)


def deskripsi(p):
    kode, luas, mn, mx, lat, lon, tko, wp, bat = p
    h, tko_pakai = ketinggian_misi(p)
    s = (f"Luas {luas} ha | medan {mn}-{mx} mdpl | baterai metode A: {bat}\n"
         f"Take-off acuan: {lat:.5f}, {lon:.5f} (±{tko} mdpl)\n"
         f"Ketinggian misi relatif take-off: {h} m\n")
    if kode in TAKEOFF_MIN:
        s += (f"PERHATIAN: dari take-off acuan waypoint {wp} m (>120 m). Cari titik "
              f"take-off pengganti >= {tko_pakai} mdpl di dalam pita (Tabel 11), lalu "
              f"pakai ketinggian = ({mx} - elevasi take-off baru) + 80 m.\n")
    s += "Overlap depan/samping 80/70%, kecepatan 8 m/s, gimbal -90°, jalur barat-timur."
    return s


STYLE = """
<Style id="pita"><LineStyle><color>ff00a5ff</color><width>2</width></LineStyle>
<PolyStyle><color>3300a5ff</color></PolyStyle></Style>
<Style id="pita_cek"><LineStyle><color>ff0000ff</color><width>2</width></LineStyle>
<PolyStyle><color>330000ff</color></PolyStyle></Style>
<Style id="takeoff"><IconStyle><color>ffff8800</color><scale>1.1</scale>
<Icon><href>http://maps.google.com/mapfiles/kml/shapes/airports.png</href></Icon></IconStyle></Style>
<Style id="kantor"><IconStyle><color>ff0000ff</color><scale>1.3</scale>
<Icon><href>http://maps.google.com/mapfiles/kml/paddle/red-stars.png</href></Icon></IconStyle></Style>
"""


def placemark_poly(nama, desc, ring, style):
    return (f"<Placemark><name>{nama}</name><description><![CDATA[{desc}]]></description>"
            f"<styleUrl>#{style}</styleUrl><Polygon><outerBoundaryIs><LinearRing><coordinates>"
            f"{coords_str(ring)}</coordinates></LinearRing></outerBoundaryIs></Polygon></Placemark>")


def placemark_titik(nama, desc, lat, lon, style):
    return (f"<Placemark><name>{nama}</name><description><![CDATA[{desc}]]></description>"
            f"<styleUrl>#{style}</styleUrl><Point><coordinates>{lon:.6f},{lat:.6f},0"
            f"</coordinates></Point></Placemark>")


def dokumen(nama, isi):
    return ('<?xml version="1.0" encoding="UTF-8"?>\n'
            '<kml xmlns="http://www.opengis.net/kml/2.2"><Document>'
            f"<name>{nama}</name>{STYLE}{isi}</Document></kml>\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--batas", help="KML batas desa (opsional) untuk memotong pita")
    ap.add_argument("--out", default="outputs/misi_dronenation")
    a = ap.parse_args()

    out = Path(a.out)
    (out / "pita").mkdir(parents=True, exist_ok=True)

    poly_xml, titik_xml, rows = [], [], []
    for p in PITA:
        kode, luas, mn, mx, lat, lon, tko, wp, bat = p
        ring = kotak_pita(p)
        if a.batas:
            ring = potong_batas(ring, a.batas)
        desc = deskripsi(p)
        style = "pita_cek" if kode in TAKEOFF_MIN else "pita"
        pm = placemark_poly(kode, desc, ring, style)
        poly_xml.append(pm)
        tk = placemark_titik(f"TO-{kode}", desc, lat, lon, "takeoff")
        titik_xml.append(tk)
        (out / "pita" / f"{kode}.kml").write_text(dokumen(f"Baseh {kode}", pm + tk), encoding="utf-8")
        h, tko_pakai = ketinggian_misi(p)
        rows.append({"pita": kode, "luas_ha": luas, "medan_mdpl": f"{mn}-{mx}",
                     "takeoff_lat": lat, "takeoff_lon": lon, "takeoff_acuan_mdpl": tko,
                     "takeoff_min_mdpl": TAKEOFF_MIN.get(kode, ""),
                     "ketinggian_misi_m": h, "overlap_depan": 80, "overlap_samping": 70,
                     "kecepatan_ms": 8, "gimbal": -90, "baterai": bat,
                     "catatan": "cari take-off lebih tinggi" if kode in TAKEOFF_MIN else ""})

    kantor = placemark_titik("Kantor Desa Baseh (basecamp)", "±330 mdpl",
                             KANTOR_DESA[0], KANTOR_DESA[1], "kantor")
    isi = (f"<Folder><name>Pita terbang (P01-P19)</name>{''.join(poly_xml)}</Folder>"
           f"<Folder><name>Titik lepas landas acuan</name>{''.join(titik_xml)}</Folder>{kantor}")
    (out / "rencana_misi_baseh.kml").write_text(dokumen("Rencana Misi Mapping Baseh", isi), encoding="utf-8")

    with open(out / "parameter_misi.csv", "w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), delimiter=";")
        w.writeheader()
        w.writerows(rows)

    print(f"Selesai: {out.resolve()}")
    print(f"  rencana_misi_baseh.kml, pita/P01..P19.kml, parameter_misi.csv")
    if not a.batas:
        print("  Catatan: batas barat-timur pita masih perkiraan (tanpa --batas).")


if __name__ == "__main__":
    main()
