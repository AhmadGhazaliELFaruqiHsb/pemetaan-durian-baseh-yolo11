"""Uji rekap, orthomosaic, XLSX, dan PDF dashboard dengan jawaban yang sudah diketahui.

Tidak butuh rasterio, PyTorch, maupun data lapangan; selesai dalam beberapa detik:
    python tests/uji_rekap_dashboard.py
"""
import io
import sys
import tempfile
from pathlib import Path

import numpy as np
from PIL import Image, TiffImagePlugin

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "dashboard"), str(ROOT / "scripts" / "common")]
import rekap_dashboard as rd  # noqa: E402
import utm_lite  # noqa: E402

X0, Y0 = 300000.0, 9187000.0  # UTM 49S, sekitar Desa Baseh


def ll(x, y):
    lon, lat = utm_lite.from_utm(x, y, 49, True)
    return float(lon), float(lat)


def kotak(x, y, s=100):
    return [ll(x + a * s, y + b * s) for a, b in ((0, 0), (1, 0), (1, 1), (0, 1), (0, 0))]


def titik(blok, x, y):
    lon, lat = ll(x, y)
    return {"blok": blok, "lon": lon, "lat": lat, "conf": .9, "tinggi_m": 10.0, "diameter_m": 5.0, "keputusan": "cocok"}


def tulis_tif(path, arr, piksel, epsg=32749, nodata=None):
    ifd = TiffImagePlugin.ImageFileDirectory_v2()
    for t, jenis, isi in ((33550, 12, (piksel, piksel, 0.0)), (33922, 12, (0.0, 0.0, 0.0, X0, Y0, 0.0)),
                          (34735, 3, (1, 1, 0, 1, 3072, 0, 1, epsg))):
        ifd.tagtype[t] = jenis
        ifd[t] = isi
    if nodata is not None:
        ifd.tagtype[42113] = 2
        ifd[42113] = str(nodata)
    Image.fromarray(arr).save(path, tiffinfo=ifd, compression="tiff_adobe_deflate")


def uji_rekap():
    blok = {"Blok 05": {"rings": [kotak(X0, Y0)], "inti": [kotak(X0, Y0)], "luas_ha": 1.0},
            "Blok 06": {"rings": [kotak(X0 + 100, Y0)], "inti": [kotak(X0 + 100, Y0)], "luas_ha": 1.0}}
    assert abs(rd.luas_ha([kotak(X0, Y0)]) - 1) < 1e-3
    # pohon di (110, 50) milik Blok 06 tetapi terlihat juga di orthomosaic Blok 05
    semua = [titik("blok_05", X0 + 50, Y0 + 50), titik("blok_05", X0 + 110, Y0 + 50), titik("blok_05", X0 + 50, Y0 - 10),
             titik("Blok 06", X0 + 110, Y0 + 50), titik("Blok 06", X0 + 150, Y0 + 50)]
    bersih = rd.buang_dobel(semua, blok, {"Blok 05", "Blok 06"})
    assert len(bersih) == 4, "pohon di tepi blok harus dihitung sekali"
    assert len(rd.buang_dobel(semua[:3], blok, {"Blok 05"})) == 3, "tetangga belum diproses: titik tidak boleh dibuang"
    kebun = [{"nama": "K1", "rings": [kotak(X0 + 40, Y0 + 40, 80)], "luas_ha": .64, "cacah": 4, "contoh": False},
             {"nama": "K2", "rings": [kotak(X0 + 500, Y0)], "luas_ha": 1.0, "cacah": None, "contoh": False}]
    hasil = {"blok": [{"nama": n, "contoh": False} for n in ("blok_05", "Blok 06")],
             "titik": {"fusi": bersih, "yolo": [], "kandidat": [titik("Blok 06", X0 + 120, Y0 + 20)]}}
    r = rd.hitung_rekap(hasil, "fusi", blok, kebun)
    assert [b["jumlah"] for b in r["blok"]] == [2, 2] and r["total"] == 4
    assert r["blok"][0]["kerapatan_per_ha"] == 1.0, "kerapatan hanya memakai titik di dalam poligon"
    assert [b["kandidat"] for b in r["blok"]] == [0, 1]
    assert [(k["jumlah"], k["galat_pct"]) for k in r["kebun"]] == [(2, -50.0), (0, None)] and r["mape_pct"] == 50.0
    return blok, kebun, bersih, r


def uji_ortho(T):
    """Titik hitam di koordinat UTM yang diketahui harus muncul di lintang/bujur yang benar pada gambar web."""
    arr = np.full((2000, 1600, 3), 255, np.uint8)
    arr[:, 1200:] = 0                         # tanpa data
    arr[1195:1206, 395:406] = (255, 0, 0)     # pusat piksel 400.5, 1200.5
    tulis_tif(T / "o.tif", arr, .25, nodata=0)
    info = rd.info_ortho(T / "o.tif")
    web = rd.ortho_web(T / "o.tif", T / "cache", maks_px=1000)
    img = np.asarray(Image.open(web).convert("RGBA")).astype(int)
    merah = (img[..., 0] > 150) & (img[..., 1] < 120) & (img[..., 3] > 200)
    baris, kolom = (v.mean() + .5 for v in np.nonzero(merah))
    (s, w), (n, e) = info["bounds"]
    m = lambda la: np.log(np.tan(np.pi / 4 + np.radians(la) / 2))  # noqa: E731
    lon = w + kolom / img.shape[1] * (e - w)
    lat = np.degrees(2 * np.arctan(np.exp(m(n) - baris / img.shape[0] * (m(n) - m(s)))) - np.pi / 2)
    x, y, *_ = utm_lite.to_utm([lon], [lat], 49, True)
    geser = float(np.hypot(x[0] - (X0 + 400.5 * .25), y[0] - (Y0 - 1200.5 * .25)))
    assert geser < .5, f"orthomosaic bergeser {geser:.2f} m"
    assert img[img.shape[0] // 2, -40, 3] == 0, "area tanpa data harus transparan"
    assert rd.ortho_web(T / "o.tif", T / "cache", maks_px=1000) == web, "hasil harus diambil dari cache"
    tulis_tif(T / "salah.tif", arr[:10, :10], .25, epsg=3857)
    try:
        rd.info_ortho(T / "salah.tif")
        raise AssertionError("CRS selain UTM harus ditolak")
    except ValueError:
        pass
    return web, info["bounds"], geser


def uji_unduhan(blok, kebun, pts, rekap, ortho):
    from openpyxl import load_workbook
    kebun = [dict(kebun[0], nama="=1+1"), kebun[1]]
    rekap = dict(rekap, kebun=[dict(rekap["kebun"][0], nama="=1+1"), rekap["kebun"][1]])
    wb = load_workbook(io.BytesIO(rd.buat_xlsx(rekap, pts, kebun)))
    assert wb.sheetnames == ["Rekap", "Rekap_Kebun", "Daftar_Pohon"]
    assert wb["Daftar_Pohon"].max_row == len(pts) + 1
    assert [r[1] for r in wb["Rekap"].iter_rows(values_only=True) if r[0] == "TOTAL"] == [len(pts)]
    assert wb["Rekap_Kebun"]["A2"].data_type == "s", "nama kebun tidak boleh menjadi rumus"
    for r, halaman in ((rekap, 1), (dict(rekap, blok=rekap["blok"] * 25), 3)):
        pdf = rd.buat_pdf(r, pts, blok, kebun, [kotak(X0 - 50, Y0 - 50, 300)], [ortho])
        assert pdf.startswith(b"%PDF") and pdf.count(b"/Type /Page ") == halaman, "jumlah halaman PDF salah"
        assert b"595.44 841.68" in pdf, "halaman harus A4 tegak"
    kosong = {"metode": "fusi", "total": 0, "blok": [], "kebun": [], "mape_pct": None, "contoh": False}
    try:
        rd.buat_pdf(kosong, [], {}, [], [], [])
        raise AssertionError("PDF tanpa hasil harus ditolak")
    except ValueError:
        pass


def main():
    with tempfile.TemporaryDirectory() as tmp:
        blok, kebun, pts, rekap = uji_rekap()
        web, bounds, geser = uji_ortho(Path(tmp))
        uji_unduhan(blok, kebun, pts, rekap, (web, bounds))
    print(f"LULUS: rekap tanpa hitung ganda, orthomosaic bergeser {geser:.2f} m, XLSX, PDF A4")


if __name__ == "__main__":
    main()
