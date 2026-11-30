"""Buat poligon "area yang dipetakan" dari garis batas sawah–hutan yang ditarik di citra satelit.

Garis ditulis sebagai titik (lon, lat) dari utara ke selatan. Area yang dipertahankan adalah sisi TIMUR garis
(hutan/kebun), sisi barat (sawah dekat sungai) dibuang. Hasilnya dipakai titik_lepas_landas.py --area.

Contoh:
    python scripts/buat_batas_pangkas.py data/lapangan/blok/area_hutan_blok05_10.kml
"""
import sys
from pathlib import Path

# batas timur sawah / awal hutan, Blok 10 (utara) sampai Blok 05 (selatan), ditarik dari citra Esri World Imagery
GARIS = [
    (109.18069, -7.3520),   # utara Blok 10
    (109.18069, -7.3550),   # Blok 10/09
    (109.18075, -7.3568),   # Blok 09/08
    (109.18091, -7.3586),   # Blok 08/07
    (109.18128, -7.3604),   # Blok 07/06
    (109.18160, -7.3622),   # Blok 06/05
    (109.18262, -7.3623),   # sawah Blok 05 lebih lebar ke timur
    (109.18262, -7.3650),   # selatan Blok 05
]
TIMUR = 109.200

out = Path(sys.argv[1] if len(sys.argv) > 1 else "data/lapangan/blok/area_hutan_blok05_10.kml")
ring = GARIS + [(TIMUR, GARIS[-1][1]), (TIMUR, GARIS[0][1]), GARIS[0]]
out.write_text(
    '<?xml version="1.0" encoding="UTF-8"?><kml xmlns="http://www.opengis.net/kml/2.2"><Document>'
    "<name>Area dipetakan Blok 05-10 (tanpa sawah barat)</name>"
    '<Style id="g"><LineStyle><color>ff0000ff</color><width>3</width></LineStyle></Style>'
    "<Placemark><name>Batas sawah-hutan</name><styleUrl>#g</styleUrl><LineString><coordinates>"
    + " ".join(f"{a},{b},0" for a, b in GARIS) + "</coordinates></LineString></Placemark>"
    "<Placemark><name>Area dipetakan</name><Polygon><outerBoundaryIs><LinearRing><coordinates>"
    + " ".join(f"{a},{b},0" for a, b in ring) + "</coordinates></LinearRing></outerBoundaryIs></Polygon></Placemark>"
    "</Document></kml>", encoding="utf-8")
print(out)
