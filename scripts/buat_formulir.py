"""Buat formulir data lapangan (Excel) untuk kunjungan ke Desa Baseh.

Contoh:
    python scripts/buat_formulir.py
Hasil: data/lapangan/formulir_lapangan.xlsx
"""
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.datavalidation import DataValidation

OUT = Path("data/lapangan/formulir_lapangan.xlsx")
HEADER = PatternFill("solid", fgColor="2E7D32")
EXAMPLE = Font(italic=True, color="808080")
N_ROWS = 200  # baris yang diberi dropdown

JENIS_POHON = "durian,nangka,rambutan,manggis,jengkol,petai,alpukat,kelapa,cengkeh,lainnya"

# nama sheet: (kolom, lebar, contoh, {kolom: daftar pilihan dropdown})
SHEETS = {
    "Titik_Acuan": (
        ["id", "tanggal", "petugas", "lat", "lon", "akurasi_gps_m", "jenis_pohon", "varietas",
         "perkiraan_umur_th", "diameter_tajuk_m", "tinggi_m", "kondisi", "pemilik", "foto_file", "catatan"],
        ["A001", "2026-11-06", "Ghazali", -7.330912, 109.190218, 4, "durian", "Kusan", 25, 9, 18,
         "berbuah", "Bp. X", "IMG_0001.jpg", "berdiri di dekat batang"],
        {"jenis_pohon": JENIS_POHON, "kondisi": "sehat,berbuah,sakit,mati,muda"},
    ),
    "GCP": (
        ["id", "tipe", "tanggal", "blok", "lat", "lon", "elevasi_m", "metode_ukur", "akurasi_m",
         "foto_marka", "deskripsi_lokasi", "petugas", "catatan"],
        ["G01", "GCP", "2026-11-06", "blok_A", -7.331000, 109.190500, 312.4, "GNSS RTK", 0.03,
         "G01.jpg", "lapangan dekat balai desa", "Farrel", ""],
        {"tipe": "GCP,CP", "metode_ukur": "GNSS RTK,GNSS geodetik statik,GPS handheld,GPS HP"},
    ),
    "Log_Penerbangan": (
        ["id_terbang", "tanggal", "blok", "jam_mulai", "jam_selesai", "operator", "pengamat",
         "lat_lepas_landas", "lon_lepas_landas", "tinggi_rencana_m", "mode", "interval_s", "kecepatan_ms",
         "overlap_depan_pct", "overlap_samping_pct", "shutter", "iso", "white_balance", "baterai_no",
         "angin", "awan", "jumlah_foto", "folder_data", "status", "catatan"],
        ["F01", "2026-11-06", "blok_A", "10:05", "10:22", "Fransisco", "Ghazali", -7.3309, 109.1902, 90,
         "foto", 2, 6, 80, 60, "1/1250", 100, "Sunny", 1, "lemah", "cerah", 240,
         "data/raw/20261106/blok_A", "selesai", ""],
        {"mode": "foto,video", "angin": "tenang,lemah,sedang,kencang (batal)",
         "awan": "cerah,berawan tipis,berawan berubah-ubah,mendung", "status": "selesai,sebagian,batal,ulang"},
    ),
    "Cacah_Kebun": (
        ["id_kebun", "tanggal", "pemilik", "dusun_rt", "file_batas_kebun", "luas_perkiraan_m2",
         "jumlah_durian", "jumlah_durian_muda", "jumlah_pohon_lain", "petugas", "metode", "dipakai_untuk",
         "catatan"],
        ["K01", "2026-11-07", "Bp. Y", "RT 02/RW 01", "K01.kml", 5000, 42, 6, 15, "Ghazali, Farrel",
         "hitung keliling + tandai GPS", "test", "durian muda < 1 m tajuk dicatat terpisah"],
        {"metode": "hitung keliling + tandai GPS,hitung keliling saja,data pemilik",
         "dipakai_untuk": "test,cadangan"},
    ),
    "Wawancara_Mitra": (
        ["no", "topik", "pertanyaan", "narasumber", "jabatan", "jawaban", "kaitan_CD2"],
        None,
        {},
    ),
}

# pertanyaan wawancara: dasar angka spesifikasi CD-2 (wajib dilampirkan)
WAWANCARA = [
    ("Kebutuhan data", "Data apa saja tentang pohon durian yang paling dibutuhkan desa (jumlah, lokasi, varietas, umur, pemilik)?", "Spesifikasi fungsional"),
    ("Kebutuhan data", "Untuk apa data itu akan dipakai (perencanaan, bantuan bibit, promosi, pelestarian varietas lokal)?", "Dasar kebutuhan"),
    ("Ketelitian", "Kalau jumlah pohon dari sistem selisih dengan jumlah sebenarnya, berapa persen selisih yang masih bisa diterima?", "S6 galat jumlah pohon"),
    ("Ketelitian", "Seberapa tepat lokasi pohon perlu ditunjukkan di peta (cukup per kebun, per 10 m, atau per pohon)?", "S4 ketelitian posisi"),
    ("Cakupan", "Kebun mana saja yang menjadi prioritas, dan berapa perkiraan luas totalnya?", "Area survei"),
    ("Cakupan", "Apakah ada kebun durian di kawasan hutan atau Perhutani?", "Batasan hukum"),
    ("Penyajian", "Peta dan rekap seperti apa yang mudah dipakai (peta cetak, PDF, Google Maps, tabel Excel)?", "S7/S8 format & kemudahan"),
    ("Penyajian", "Siapa yang akan memakai hasilnya, dan perangkat apa yang dimiliki (HP, laptop)?", "S8 pengguna"),
    ("Pembaruan", "Seberapa sering data perlu diperbarui (per tahun, per musim panen)?", "Kebutuhan nonfungsional"),
    ("Privasi", "Apakah ada keberatan warga terhadap foto udara, dan aturan apa untuk penyimpanan atau pembagian data?", "Spesifikasi sosial"),
    ("Varietas", "Di mana saja pohon Durian Kusan dan Durian Susu yang diketahui, dan bisakah ditunjukkan langsung?", "Data acuan"),
    ("Kondisi", "Kapan musim berbuah atau berbunga, dan kapan waktu terbaik untuk terbang (cuaca, aktivitas kebun)?", "Jadwal survei"),
]

wb = Workbook()
wb.remove(wb.active)

info = wb.create_sheet("Petunjuk")
for r, line in enumerate([
    "FORMULIR DATA LAPANGAN — Pemetaan Pohon Durian Desa Baseh (kunjungan 6–7 November 2026)",
    "",
    "Titik_Acuan     : pohon durian dan pohon mirip yang dicatat GPS-nya (20–30 durian, ±10 non-durian). Berdiri di dekat batang.",
    "GCP             : titik kontrol tanah (GCP) dan titik cek independen (CP). CP tidak dipakai saat georeferensi.",
    "Log_Penerbangan : satu baris untuk setiap penerbangan atau baterai.",
    "Cacah_Kebun     : kebun sampel yang dihitung manual. Kebun ini masuk split TEST dan tidak dipakai melatih YOLO.",
    "Wawancara_Mitra : pertanyaan untuk Pemdes dan Kelompok Tani, sebagai dasar spesifikasi CD-2 (hasil wajib dilampirkan).",
    "",
    "Baris abu-abu miring di setiap sheet adalah CONTOH. Hapus atau timpa saat mengisi.",
    "Koordinat ditulis dalam derajat desimal (WGS84), contoh lat -7.330912, lon 109.190218. Aplikasi GPS di HP bisa dipakai.",
    "Nama file foto ditulis persis sama dengan nama file di HP atau kamera.",
], 1):
    info.cell(r, 1, line).font = Font(bold=r == 1, size=13 if r == 1 else 11)
info.column_dimensions["A"].width = 130

for name, (cols, example, choices) in SHEETS.items():
    ws = wb.create_sheet(name)
    for c, col in enumerate(cols, 1):
        cell = ws.cell(1, c, col)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = HEADER
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        ws.column_dimensions[get_column_letter(c)].width = max(12, len(col) + 2)
    ws.freeze_panes = "A2"
    if example:
        for c, v in enumerate(example, 1):
            ws.cell(2, c, v).font = EXAMPLE
    for col, options in choices.items():
        letter = get_column_letter(cols.index(col) + 1)
        dv = DataValidation(type="list", formula1=f'"{options}"', allow_blank=True)
        dv.error = "Pilih dari daftar"
        ws.add_data_validation(dv)
        dv.add(f"{letter}2:{letter}{N_ROWS}")

ws = wb["Wawancara_Mitra"]
for i, (topik, q, kaitan) in enumerate(WAWANCARA, 1):
    for c, v in enumerate([i, topik, q, "", "", "", kaitan], 1):
        ws.cell(i + 1, c, v).alignment = Alignment(wrap_text=True, vertical="top")
for letter, width in zip("ABCDEFG", (5, 16, 60, 18, 16, 60, 24)):
    ws.column_dimensions[letter].width = width

OUT.parent.mkdir(parents=True, exist_ok=True)
wb.save(OUT)
print(f"Formulir dibuat: {OUT}")
