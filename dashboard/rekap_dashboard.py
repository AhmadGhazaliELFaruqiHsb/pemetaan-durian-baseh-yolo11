"""Rekap per blok/kebun, orthomosaic untuk peta web, serta unduhan XLSX dan peta cetak PDF A4 (CD-2 S-13).

Dipakai server_dashboard.py. Sengaja tidak memakai rasterio/GDAL maupun PyTorch, supaya tetap jalan ketika
pustaka itu diblokir kebijakan keamanan Windows (Smart App Control) dan supaya bisa diuji dengan cepat.
"""
from __future__ import annotations

import hashlib
import io
import math
import re
import threading
from datetime import date
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image

import utm_lite
from geo_utils import inside, read_polygons

Image.MAX_IMAGE_PIXELS = None  # orthomosaic satu blok bisa > 178 juta piksel; berkasnya buatan sendiri

R_MERC = 6378137.0
MAKS_PX = 3000          # sisi terpanjang gambar orthomosaic untuk peta web
CATATAN = "Jumlah adalah pohon yang tampak dari udara; pohon yang tertutup penuh tajuk lain tidak terhitung."
_kunci_ortho = threading.Lock()
_kunci_pdf = threading.Lock()


def kunci_blok(nama: str) -> str:
    """'blok_05', 'Blok 5' -> 'Blok 05' (aturan yang sama dengan kunciBlok() di halaman web)."""
    m = re.search(r"\d+", str(nama or ""))
    return f"Blok {int(m.group()):02d}" if m else str(nama or "")


def luas_ha(rings: list) -> float:
    total = 0.0
    for ring in rings:
        x, y, *_ = utm_lite.to_utm([p[0] for p in ring], [p[1] for p in ring])
        x, y = x - x.mean(), y - y.mean()
        total += abs(np.dot(x, np.roll(y, 1)) - np.dot(y, np.roll(x, 1))) / 2 / 10_000
    return total


def di_dalam(rings: list, titik: list[dict]) -> np.ndarray:
    hasil = np.zeros(len(titik), bool)
    if titik:
        lon, lat = [p["lon"] for p in titik], [p["lat"] for p in titik]
        for ring in rings:
            hasil |= inside(ring, lon, lat)
    return hasil


# ------------------------------------------------------------------ blok, kebun, dan titik
def baca_blok(blok_dir: Path) -> dict[str, dict]:
    """Poligon blok misi. 'inti' memakai blok_XX_hutan.kml (tanpa sawah) bila ada."""
    hasil = {}
    for f in sorted(blok_dir.glob("blok_[0-9][0-9].kml")):
        try:
            polys = read_polygons(f)
            hutan = f.with_name(f.stem + "_hutan.kml")
            inti = [r for _, r in read_polygons(hutan)] if hutan.exists() else [r for _, r in polys]
        except (OSError, ValueError):
            continue
        hasil[kunci_blok(polys[0][0])] = {"rings": [r for _, r in polys], "inti": inti, "luas_ha": round(luas_ha(inti), 1)}
    return hasil


def buang_dobel(titik: list[dict], blok: dict[str, dict], diproses: set[str]) -> list[dict]:
    """Orthomosaic blok bertetangga saling tumpang tindih, jadi satu pohon bisa terdeteksi dua kali.

    Titik yang jatuh di poligon blok LAIN yang juga sudah diproses dibuang: pohon itu dihitung oleh blok tersebut.
    """
    simpan = np.ones(len(titik), bool)
    asal = np.array([kunci_blok(p["blok"]) for p in titik], dtype=object)
    for k in diproses & blok.keys():
        milik = di_dalam(blok[k]["rings"], titik)
        for lain in set(asal) - {k}:
            if lain in blok:
                simpan &= ~(milik & (asal == lain))
    return [p for p, s in zip(titik, simpan) if s]


def baca_cacah(formulir: Path) -> tuple[dict[str, int], dict[str, str]]:
    """Sheet Cacah_Kebun -> ({id_kebun: jumlah_durian}, {file_batas_kebun: id_kebun}); baris contoh abu-abu dilewati."""
    if not formulir.exists():
        return {}, {}
    from openpyxl import load_workbook
    wb = load_workbook(formulir)
    if "Cacah_Kebun" not in wb.sheetnames:
        return {}, {}
    ws = wb["Cacah_Kebun"]
    head = [c.value for c in ws[1]]
    cacah, berkas = {}, {}
    for r in ws.iter_rows(min_row=2):
        f = r[0].font
        if f and f.i and f.color is not None and f.color.rgb == "00808080":
            continue
        row = dict(zip(head, (c.value for c in r)))
        if not row.get("id_kebun"):
            continue
        nama = str(row["id_kebun"])
        if row.get("file_batas_kebun"):
            berkas[str(row["file_batas_kebun"])] = nama
        try:
            cacah[nama] = int(row["jumlah_durian"])
        except (TypeError, ValueError):
            pass
    return cacah, berkas


def baca_kebun(sumber: list[Path], formulir: Path, contoh: bool = False) -> list[dict]:
    """Batas kebun dari berkas KML/GeoJSON atau folder berisi berkas itu, digabung menurut nama."""
    cacah, berkas_id = baca_cacah(formulir)
    berkas: list[Path] = []
    for s in sumber:
        if s.is_dir():
            berkas += sorted(f for f in s.iterdir() if f.suffix.lower() in (".kml", ".geojson"))
        elif s.exists():
            berkas.append(s)
    kebun: dict[str, dict] = {}
    for f in berkas:
        try:
            polys = read_polygons(f)
        except (OSError, ValueError, KeyError):
            continue
        baru: dict[str, list] = {}
        for nama, ring in polys:
            baru.setdefault(berkas_id.get(f.name, nama), []).append(ring)
        for nama, rings in baru.items():
            kebun.setdefault(nama, {"nama": nama, "rings": rings, "luas_ha": round(luas_ha(rings), 2),
                                    "cacah": cacah.get(nama), "contoh": contoh})
    return list(kebun.values())


def hitung_rekap(hasil: dict[str, Any], metode: str, blok: dict[str, dict], kebun: list[dict]) -> dict[str, Any]:
    """Jumlah pohon per blok yang sudah diproses dan per kebun, dari titik keluaran muat_hasil_blok()."""
    titik = hasil["titik"][metode]
    baris_blok = []
    for b in hasil["blok"]:
        pts = [p for p in titik if p["blok"] == b["nama"]]
        info = blok.get(kunci_blok(b["nama"]))
        dalam = int(di_dalam(info["inti"], pts).sum()) if info else None
        tinggi = [float(p["tinggi_m"]) for p in pts if p.get("tinggi_m") is not None]
        baris_blok.append({
            "nama": b["nama"], "tanggal": b.get("tanggal"), "contoh": b["contoh"], "jumlah": len(pts),
            "kandidat": sum(p["blok"] == b["nama"] for p in hasil["titik"]["kandidat"]) if metode == "fusi" else 0,
            "tinggi_rata_m": round(sum(tinggi) / len(tinggi), 1) if tinggi else None,
            "luas_ha": info["luas_ha"] if info else None,
            "kerapatan_per_ha": round(dalam / info["luas_ha"], 1) if info and info["luas_ha"] else None,
        })
    baris_kebun = []
    for k in kebun:
        n = int(di_dalam(k["rings"], titik).sum())
        baris_kebun.append({
            "nama": k["nama"], "contoh": k["contoh"], "jumlah": n, "luas_ha": k["luas_ha"],
            "kerapatan_per_ha": round(n / k["luas_ha"], 1) if k["luas_ha"] else None, "cacah": k["cacah"],
            "galat_pct": round((n - k["cacah"]) / k["cacah"] * 100, 1) if k["cacah"] else None,
        })
    galat = [abs(k["galat_pct"]) for k in baris_kebun if k["galat_pct"] is not None]
    return {"metode": metode, "total": len(titik), "blok": baris_blok, "kebun": baris_kebun,
            "mape_pct": round(sum(galat) / len(galat), 1) if galat else None,
            "contoh": any(b["contoh"] for b in hasil["blok"])}


# ------------------------------------------------------------------ orthomosaic (GeoTIFF UTM -> web Mercator)
def info_ortho(path: Path) -> dict[str, Any]:
    """Georeferensi GeoTIFF tegak-utara ber-CRS UTM WGS84 (keluaran WebODM)."""
    with Image.open(path) as im:
        tag, (w, h) = im.tag_v2, im.size
        skala, ikat, geo = tag.get(33550), tag.get(33922), tag.get(34735)
        if not (skala and ikat and geo):
            raise ValueError(f"{path.name} tidak punya georeferensi")
        epsg = next((geo[i + 3] for i in range(4, len(geo) - 3, 4) if geo[i] == 3072), 0)
        if not (32601 <= epsg <= 32660 or 32701 <= epsg <= 32760):
            raise ValueError(f"CRS {path.name} harus UTM WGS84 (EPSG terbaca: {epsg or 'tidak ada'})")
        nodata = tag.get(42113)
    x0, y0 = ikat[3] - ikat[0] * skala[0], ikat[4] + ikat[1] * skala[1]
    info = {"w": w, "h": h, "x0": x0, "y0": y0, "dx": skala[0], "dy": skala[1], "zona": epsg % 100,
            "selatan": epsg > 32700, "nodata": nodata}
    x1, y1 = x0 + w * skala[0], y0 - h * skala[1]
    lon, lat = utm_lite.from_utm([x0, x1, x1, x0], [y0, y0, y1, y1], info["zona"], info["selatan"])
    info["bounds"] = [[round(float(lat.min()), 8), round(float(lon.min()), 8)],
                      [round(float(lat.max()), 8), round(float(lon.max()), 8)]]
    return info


def _baca_kecil(path: Path, info: dict, maks_px: int) -> np.ndarray:
    """GeoTIFF -> RGBA uint8 yang sudah diperkecil; alpha 0 = tanpa data."""
    f = max(1, math.ceil(max(info["w"], info["h"]) / maks_px))
    with Image.open(path) as im:
        if im.mode not in ("RGB", "RGBA", "L"):
            raise ValueError(f"{path.name}: format warna {im.mode} belum didukung (harus RGB/RGBA 8-bit)")
        kecil = im.reduce(f) if f > 1 else im.copy()
    if info["nodata"] is not None and kecil.mode != "RGBA":
        try:
            nd = float(str(info["nodata"]).strip("\x00 "))
        except ValueError:
            nd = None
        rgb = np.asarray(kecil.convert("RGB"))
        alpha = np.full(rgb.shape[:2], 255, np.uint8) if nd is None else np.where((rgb == nd).all(2), 0, 255).astype(np.uint8)
        return np.dstack([rgb, alpha])
    return np.asarray(kecil.convert("RGBA"))


def ortho_web(path: Path, cache_dir: Path, maks_px: int = MAKS_PX) -> Path:
    """Gambar WEBP transparan dalam proyeksi peta web, tepat mengisi info_ortho()['bounds']; hasilnya disimpan."""
    st = path.stat()
    kunci = hashlib.sha1(f"{path.resolve()}|{st.st_mtime_ns}|{st.st_size}|{maks_px}|v1".encode()).hexdigest()[:16]
    out = cache_dir / f"{kunci}.webp"
    with _kunci_ortho:  # satu per satu: membuka orthomosaic besar memakan RAM
        if out.exists():
            return out
        info = info_ortho(path)
        src = _baca_kecil(path, info, maks_px)
        (s, w), (n, e) = info["bounds"]

        def merc(lat):
            return math.log(math.tan(math.pi / 4 + math.radians(lat) / 2))
        W = src.shape[1]
        H = max(1, round(W * (merc(n) - merc(s)) / math.radians(e - w)))
        lon = np.radians(w + (np.arange(W) + .5) / W * (e - w))
        my = merc(n) - (np.arange(H) + .5) / H * (merc(n) - merc(s))
        lat = 2 * np.arctan(np.exp(my)) - math.pi / 2
        LON, LAT = np.meshgrid(np.degrees(lon), np.degrees(lat))
        x, y, *_ = utm_lite.to_utm(LON, LAT, info["zona"], info["selatan"])
        kolom = (x - info["x0"]) / (info["dx"] * info["w"]) * src.shape[1] - .5
        baris = (info["y0"] - y) / (info["dy"] * info["h"]) * src.shape[0] - .5
        img = cv2.remap(src, kolom.astype(np.float32), baris.astype(np.float32), cv2.INTER_LINEAR,
                        borderMode=cv2.BORDER_CONSTANT, borderValue=(0, 0, 0, 0))
        cache_dir.mkdir(parents=True, exist_ok=True)
        tmp = out.with_suffix(".tmp")
        Image.fromarray(img, "RGBA").save(tmp, "WEBP", quality=82)
        tmp.replace(out)
    return out


# ------------------------------------------------------------------ unduhan
def _label_metode(metode: str) -> str:
    return "YOLO11 + CHM (fusi)" if metode == "fusi" else "YOLO11 saja"


def buat_xlsx(rekap: dict, titik: list[dict], kebun: list[dict]) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    wb = Workbook()
    ws = wb.active
    ws.title = "Rekap"
    ws.append(["Rekap Pohon Durian Desa Baseh"])
    ws["A1"].font = Font(bold=True, size=14)
    ws.append([f"Dibuat {date.today():%d-%m-%Y} · Metode: {_label_metode(rekap['metode'])} · Total: {rekap['total']} pohon"])
    ws.append([CATATAN])
    if rekap["contoh"]:
        ws.append(["CONTOH: berisi data sintetis, bukan hasil survei."])
        ws.cell(ws.max_row, 1).font = Font(bold=True, color="C62828")

    def tabel(sheet, judul_kolom, isi):
        sheet.append(judul_kolom)
        for c in sheet[sheet.max_row]:
            c.font = Font(bold=True)
            c.fill = PatternFill("solid", fgColor="F2B705")
            c.alignment = Alignment(wrap_text=True, vertical="center")
        for r in isi:
            sheet.append(r)
            for c in sheet[sheet.max_row]:
                if c.data_type == "f":  # nama dari KML yang diawali '=' tetap teks, bukan rumus
                    c.data_type = "s"

    ws.append([])
    tabel(ws, ["Blok", "Jumlah durian", "Perlu dicek", "Luas blok (ha)", "Durian per ha (di dalam blok)", "Rata-rata tinggi (m)", "Tanggal proses"],
          [[b["nama"], b["jumlah"], b["kandidat"], b["luas_ha"], b["kerapatan_per_ha"], b["tinggi_rata_m"], b["tanggal"]]
           for b in rekap["blok"]])
    ws.append(["TOTAL", rekap["total"], sum(b["kandidat"] for b in rekap["blok"])])
    for c in ws[ws.max_row]:
        c.font = Font(bold=True)
    for kol, lebar in zip("ABCDEFG", (26, 14, 12, 14, 20, 18, 16)):
        ws.column_dimensions[kol].width = lebar

    wk = wb.create_sheet("Rekap_Kebun")
    tabel(wk, ["Kebun", "Jumlah sistem", "Cacah lapangan", "Galat (%)", "Luas (ha)", "Durian per ha"],
          [[k["nama"], k["jumlah"], k["cacah"], k["galat_pct"], k["luas_ha"], k["kerapatan_per_ha"]] for k in rekap["kebun"]])
    if rekap["mape_pct"] is not None:
        wk.append(["MAPE", None, None, rekap["mape_pct"]])
        wk.cell(wk.max_row, 1).font = Font(bold=True)
    for kol, lebar in zip("ABCDEF", (26, 14, 15, 11, 11, 14)):
        wk.column_dimensions[kol].width = lebar

    wd = wb.create_sheet("Daftar_Pohon")
    letak = np.full(len(titik), "", dtype=object)
    for k in kebun:
        letak[di_dalam(k["rings"], titik) & (letak == "")] = k["nama"]
    tabel(wd, ["No", "Blok", "Kebun", "Lintang", "Bujur", "Tinggi (m)", "Lebar tajuk (m)", "Keyakinan", "Keputusan"],
          [[i + 1, p["blok"], letak[i] or None, p["lat"], p["lon"], p.get("tinggi_m"), p.get("diameter_m"), p.get("conf"),
            p.get("keputusan")] for i, p in enumerate(titik)])
    for sheet, baris in ((wk, 2), (wd, 2)):
        sheet.freeze_panes = f"A{baris}"
    for kol, lebar in zip("ABCDEFGHI", (6, 16, 20, 13, 13, 11, 15, 11, 14)):
        wd.column_dimensions[kol].width = lebar
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def buat_pdf(rekap: dict, titik: list[dict], blok: dict[str, dict], kebun: list[dict], batas: list, orthos: list[tuple[Path, list]]) -> bytes:
    """Peta cetak A4 tegak: orthomosaic, titik pohon, batas, skala, arah utara, dan tabel rekap.

    batas: daftar cincin (lon, lat). orthos: [(gambar web, [[selatan, barat], [utara, timur]]), ...].
    """
    from matplotlib.backends.backend_pdf import PdfPages
    from matplotlib.figure import Figure

    diproses = [blok[k] for k in dict.fromkeys(kunci_blok(b["nama"]) for b in rekap["blok"]) if k in blok]
    lon = [p["lon"] for p in titik] + [v[1] for _, b in orthos for v in b]
    lat = [p["lat"] for p in titik] + [v[0] for _, b in orthos for v in b]
    for r in [r for b in diproses for r in b["rings"]] + [r for k in kebun for r in k["rings"]]:
        lon += [p[0] for p in r]
        lat += [p[1] for p in r]
    if not lon:
        raise ValueError("Belum ada hasil blok untuk dicetak.")
    lon0, lat0 = (min(lon) + max(lon)) / 2, (min(lat) + max(lat)) / 2
    mx = math.radians(1) * R_MERC * math.cos(math.radians(lat0))  # meter per derajat; cukup teliti untuk satu desa
    my = 110_574.0

    def xy(lons, lats):
        return (np.asarray(lons) - lon0) * mx, (np.asarray(lats) - lat0) * my

    with _kunci_pdf:
        fig = Figure(figsize=(8.27, 11.69))
        fig.text(.5, .965, "Peta Sebaran Pohon Durian Desa Baseh", ha="center", fontsize=16, fontweight="bold")
        fig.text(.5, .946, f"Kecamatan Kedungbanteng, Kabupaten Banyumas · {date.today():%d-%m-%Y} · {_label_metode(rekap['metode'])}",
                 ha="center", fontsize=9, color="#444")
        ax = fig.add_axes([.09, .33, .84, .60])
        maks = max(500, int(2400 / math.sqrt(max(1, len(orthos)))))
        for gambar, ((s, w), (n, e)) in orthos:
            with Image.open(gambar) as im:
                im.thumbnail((maks, maks))
                arr = np.asarray(im.convert("RGBA"))
            (x0, x1), (y0, y1) = xy([w, e], [s, n])
            ax.imshow(arr, extent=(x0, x1, y0, y1), zorder=1, interpolation="bilinear")
        for ring in batas:
            ax.plot(*xy(*zip(*ring)), color="#C62828", lw=1.3, ls="--", zorder=2)
        for i, b in enumerate(diproses):
            for ring in b["rings"]:
                ax.plot(*xy(*zip(*ring)), color="#8A6500", lw=1.2, zorder=3, label="Batas blok" if i == 0 and ring is b["rings"][0] else None)
        for i, k in enumerate(kebun):
            for ring in k["rings"]:
                ax.plot(*xy(*zip(*ring)), color="#1565C0", lw=1.2, zorder=4, label="Batas kebun" if i == 0 and ring is k["rings"][0] else None)
            cx, cy = xy([np.mean([p[0] for p in k["rings"][0]])], [np.mean([p[1] for p in k["rings"][0]])])
            ax.text(cx[0], cy[0], k["nama"], fontsize=7, ha="center", color="#0D47A1", zorder=6,
                    bbox={"boxstyle": "round,pad=.2", "fc": "white", "alpha": .8, "lw": 0})
        if titik:
            uk = 26 if len(titik) < 300 else 12 if len(titik) < 2000 else 5
            ax.scatter(*xy([p["lon"] for p in titik], [p["lat"] for p in titik]), s=uk, c="#F2B705", edgecolors="#1E2329",
                       linewidths=.6, zorder=5, label=f"Pohon durian ({len(titik)})")
        X, Y = xy([min(lon), max(lon)], [min(lat), max(lat)])
        # penuhi bingkai: rentangkan sumbu yang lebih pendek supaya skala x dan y tetap sama
        rasio = (.84 * 8.27) / (.60 * 11.69)
        lebar = max(X[1] - X[0], (Y[1] - Y[0]) * rasio, 60) * 1.1
        ax.set_xlim(-lebar / 2, lebar / 2)
        ax.set_ylim(-lebar / rasio / 2, lebar / rasio / 2)
        ax.set_aspect("equal")
        ax.xaxis.set_major_locator(_locator(4))
        ax.yaxis.set_major_locator(_locator(5))
        ax.xaxis.set_major_formatter(lambda v, _: f"{lon0 + v / mx:.5f}°")
        ax.yaxis.set_major_formatter(lambda v, _: f"{lat0 + v / my:.5f}°")
        ax.tick_params(labelsize=6.5)
        ax.grid(color="#000", alpha=.15, lw=.5, zorder=0)
        if ax.get_legend_handles_labels()[0]:
            ax.legend(loc="lower left", fontsize=8, framealpha=.92)
        # skala batang dan arah utara
        batang = 10 ** math.floor(math.log10(lebar / 4))
        batang *= 5 if lebar / 4 >= 5 * batang else 2 if lebar / 4 >= 2 * batang else 1
        kanan, bawah, tinggi = lebar / 2, -lebar / rasio / 2, lebar / rasio
        latar = {"boxstyle": "round,pad=.25", "fc": "white", "alpha": .85, "lw": 0}
        ax.plot([kanan * .94 - batang, kanan * .94], [bawah + .03 * tinggi] * 2, color="black", lw=4, zorder=8, solid_capstyle="butt")
        ax.text(kanan * .94 - batang / 2, bawah + .045 * tinggi, f"{batang:g} m", ha="center", fontsize=8, zorder=8, bbox=latar)
        ax.annotate("U", xy=(.95, .975), xytext=(.95, .90), xycoords="axes fraction", ha="center", fontsize=12, fontweight="bold",
                    arrowprops={"facecolor": "black", "width": 3, "headwidth": 10}, zorder=8, bbox=latar)
        if rekap["contoh"]:
            ax.text(.5, .5, "CONTOH\nDATA SINTETIS", transform=ax.transAxes, ha="center", va="center", fontsize=38, rotation=30,
                    color="#C62828", alpha=.35, fontweight="bold", zorder=9)

        def isi(v, akhiran=""):
            return "–" if v is None else f"{v}{akhiran}"
        baris = [[b["nama"], str(b["jumlah"]), isi(b["luas_ha"]), isi(b["kerapatan_per_ha"]), "–", "–"] for b in rekap["blok"]]
        baris.append(["TOTAL", str(rekap["total"]), "", "", "", ""])
        baris += [[k["nama"], str(k["jumlah"]), isi(k["luas_ha"]), isi(k["kerapatan_per_ha"]), isi(k["cacah"]), isi(k["galat_pct"], "%")]
                  for k in rekap["kebun"]]
        kepala = ["Blok / kebun", "Jumlah durian", "Luas (ha)", "Per ha", "Cacah lapangan", "Galat"]

        def tabel(f, kotak, bagian):
            at = f.add_axes(kotak)
            at.axis("off")
            t = at.table(cellText=bagian, colLabels=kepala, loc="upper center", cellLoc="center",
                         colWidths=[.30, .15, .13, .12, .17, .13])
            t.auto_set_font_size(False)
            t.set_fontsize(8.5)
            t.scale(1, 1.25)
            for (r, _), sel in t.get_celld().items():
                sel.set_linewidth(.5)
                sel.set_edgecolor("#BBB")
                if r == 0:
                    sel.set_facecolor("#F2B705")
                if r == 0 or bagian[r - 1][0] == "TOTAL":
                    sel.set_text_props(fontweight="bold")

        kaki = CATATAN + (" Berisi data sintetis, bukan hasil survei." if rekap["contoh"] else "")
        lembar = [fig]
        if len(baris) <= 11:
            tabel(fig, [.09, .05, .84, .235], baris)
        else:  # tabel panjang pindah ke halaman berikutnya
            fig.text(.5, .27, f"Total {rekap['total']} pohon durian. Rincian per blok dan kebun ada di halaman berikutnya.", ha="center", fontsize=10)
            for i in range(0, len(baris), 45):
                f2 = Figure(figsize=(8.27, 11.69))
                f2.text(.5, .955, "Rekap Pohon Durian per Blok dan Kebun", ha="center", fontsize=14, fontweight="bold")
                tabel(f2, [.09, .06, .84, .87], baris[i:i + 45])
                lembar.append(f2)
        buf = io.BytesIO()
        with PdfPages(buf) as pdf:
            for i, f in enumerate(lembar, 1):
                f.text(.5, .022, f"{kaki}  Halaman {i}/{len(lembar)}", ha="center", fontsize=7, color="#444")
                pdf.savefig(f, dpi=200)
    return buf.getvalue()


def _locator(n):
    from matplotlib.ticker import MaxNLocator
    return MaxNLocator(n)
