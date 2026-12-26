# Pemetaan Pohon Durian Desa Baseh: Drone + YOLO11 + CHM

Pipeline capstone *Rancang Bangun Sistem Pemetaan Sebaran Pohon Durian Berbasis Drone Survey dan Computer Vision* (S1 Teknik Komputer, Telkom University), dari foto drone sampai peta, dashboard interaktif offline, dan rekap jumlah pohon untuk mitra (Pemdes Baseh dan Kelompok Tani Sri Rahayu).

**Metode utama: fusi YOLO11 + CHM.** YOLO11 (2 kelas: `durian`, `pohon_lain`) mengenali *jenis* pohon dari foto. CHM (DSM − DTM dari fotogrametri) memberi *tinggi dan puncak* setiap pohon. Gabungan keduanya memecah tajuk yang menyatu, menggabungkan deteksi ganda, dan membuang tanaman pendek.

## Persiapan (sekali saja)

```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu126
pip install -r requirements.txt
python scripts/common/check_env.py
python tests/jalankan_uji.py --cepat
```

Perintah terakhir menjalankan 11 uji otomatis cepat (total 14 uji lengkap). Kalau semuanya **LULUS**, instalasi benar. Software fotogrametri: **WebODM 3.3** (lihat [panduan_webodm.md](docs/panduan_webodm.md)).

## Menjalankan Dashboard Deteksi Pohon Durian

Dashboard lokal bertema kuning durian dengan dua fitur utama:
1. **Monitoring Drone Real-Time** dari remote drone via **USB-to-HDMI Capture Card** (terbaca sebagai input kamera di Windows) menggunakan **YOLO11**.
2. **Upload Video Manual** (`.mp4`, `.mov`, `.avi`, `.mkv`) untuk mendeteksi apakah ada pohon durian atau tidak, lengkap dengan pemutar video hasil deteksi dan unduh log CSV.

```powershell
# 1. Jalankan dashboard Monitoring Drone & Upload Video (http://127.0.0.1:8080)
.\.venv\Scripts\python.exe dashboard\jalankan_dashboard.py

# 2. Jalankan langsung dengan model spesifik (mis. models/yolo11n.pt)
.\.venv\Scripts\python.exe dashboard\jalankan_dashboard.py --model models/yolo11n.pt

# 3. Opsional: buka peta sebaran durian offline Desa Baseh / versi demo sintetis
.\.venv\Scripts\python.exe dashboard\jalankan_dashboard.py --peta
.\.venv\Scripts\python.exe dashboard\jalankan_dashboard.py --demo
```

Atau klik ganda file launcher di folder `launchers/`:
- `launchers\buka_dashboard.bat` (dashboard Monitoring Drone & Upload Video)
- `launchers\buka_dashboard_demo.bat` (peta offline contoh data sintetis)

### Hasil blok di dashboard
Setiap blok yang selesai diproses `proses_blok.py` muncul otomatis di halaman Peta setelah halaman dimuat ulang:
- **Orthomosaic drone** sebagai lapisan peta (GeoTIFF RGB/RGBA 8-bit, CRS UTM WGS84). Saat pertama dibuka, gambarnya disiapkan dulu lalu disimpan di `outputs/dashboard/cache_ortho/`.
- **Rekap** jumlah pohon per blok dan per kebun. Pohon di tepi dua blok yang sama-sama sudah diproses dihitung sekali.
- **Unduhan** GeoJSON, KML, CSV, rekap XLSX, dan peta cetak PDF A4 (CD-2 S-13).

Batas kebun dibaca dari `data/lapangan/batas_kebun/*.kml` atau `data/lapangan/batas_kebun_semua.kml` (tidak ikut ke GitHub). Cacah lapangan dibaca dari sheet `Cacah_Kebun` di `formulir_lapangan.xlsx`: `file_batas_kebun` harus sama dengan nama berkas KML, atau `id_kebun` sama dengan nama poligonnya.

Untuk mencoba tanpa data asli, centang **Contoh hasil blok (data sintetis)**. Uji otomatis: `python tests/uji_rekap_dashboard.py`.

## Cara pakai cepat

### A. Di lapangan, setiap malam
```powershell
python scripts/lapangan/cek_foto_drone.py data/raw/20261106/blok_A
```
Mengecek GPS, kemiringan kamera, tinggi terbang, foto blur, overlap, dan cakupan. Buka `outputs/cek_foto/blok_A/*_jejak_foto.kml` di Google Earth. Lihat juga [checklist_terbang.md](docs/checklist_terbang.md).

### B. Membuat model durian (sekali, lalu diperbarui)
```powershell
python scripts/dataset/tile_orthomosaic.py data/orthomosaic/blok_A.tif
python scripts/dataset/prelabel.py data/tiles/blok_A --contoh <label 1 tile>.txt
# → koreksi di CVAT, simpan ke data/labels/blok_A/ (pedoman: docs/pedoman_anotasi.md)
python scripts/dataset/split_by_area.py --group grid --cell 100 --test-areas <kebun sampel cacah>
python scripts/model/train.py --model yolo11s.pt --epochs 100 --imgsz 1024
```

### C. Memproses satu blok: SATU PERINTAH
Setelah WebODM menghasilkan orthomosaic, DSM, dan DTM:
```powershell
python scripts/pipeline/proses_blok.py data/orthomosaic/blok_A.tif --model runs/train/durian/weights/best.pt `
    --dsm data/orthomosaic/blok_A_dsm.tif --dtm data/orthomosaic/blok_A_dtm.tif `
    --batas data/lapangan/batas_desa_baseh.kml --wilayah data/lapangan/batas_kebun_semua.kml
```
Hasilnya ada di `outputs/blok_A/` (`*_pohon.geojson`, `*_pohon_fusi.geojson`, `evaluasi_yolo/`, `evaluasi_fusi/`, `rekap/`), sekaligus memperbarui `outputs/dashboard/dashboard_baseh.html`.

### D. Mode real-time (pemantauan di lapangan)
```powershell
python scripts/realtime/realtime_hitung.py --source rtmp://127.0.0.1:1935/drone --model runs/train/durian/weights/best.pt --simpan
```
Panduan lengkap: [panduan_realtime.md](docs/panduan_realtime.md).

### E. Untuk laporan (CD-2/CD-3)
| Kebutuhan | Perintah |
|---|---|
| Kalibrasi parameter fusi | `python scripts/evaluasi/kalibrasi_fusi.py outputs/blok_A/blok_A_tajuk_box.geojson outputs/blok_A/blok_A_dsm_chm.tif` |
| Perbandingan varian YOLO11 | `python scripts/model/bandingkan_model.py --konfig yolo11n:640 yolo11s:640 yolo11s:1024 yolo11m:640` |
| Ketelitian posisi (CE90) | `python scripts/evaluasi/uji_ketelitian.py data/lapangan/cp_di_orthomosaic.csv --crs EPSG:32749` |
| Konsistensi antarpenganotasi | `python scripts/dataset/compare_annotations.py data/labels_A/blok_A data/labels_B/blok_A` |

## Struktur folder

```text
YOLO 11/
├── dashboard/                  Dashboard HTML offline Desa Baseh
│   ├── buat_dashboard.py       Generator dashboard asli (outputs/dashboard/dashboard_baseh.html)
│   ├── buat_demo_dashboard.py  Generator dashboard contoh data sintetis
│   ├── dashboard_template.html Template antarmuka peta & grafik interaktif
│   └── jalankan_dashboard.py   Runner CLI (bangun + buka browser / --demo / --serve)
├── launchers/                  Skrip klik-ganda Windows (.bat)
│   ├── buka_dashboard.bat
│   ├── buka_dashboard_demo.bat
│   ├── coba_deteksi_bebas.bat
│   └── jalankan_deteksi_video.bat
├── scripts/
│   ├── common/                 Utilitas bersama (check_env, geo_utils, photo_meta, utm_lite)
│   ├── misi/                   Perencanaan blok terbang, DEM SRTM, pemeriksaan & edit KMZ DJI
│   │   └── legacy/             Skrip lama (buat_kml_misi.py untuk Drone Nation Mapper)
│   ├── lapangan/               Formulir lapangan, cek foto drone, frame geotag video, GCP WebODM
│   ├── dataset/                Tiling orthomosaic, ekstraksi frame, prelabel, konsistensi, split per area
│   ├── model/                  Training YOLO11 & perbandingan varian model
│   ├── pipeline/               Deteksi, CHM, puncak pohon, fusi YOLO+CHM, proses_blok, rekap peta
│   ├── evaluasi/               Evaluasi lapangan, kalibrasi fusi, uji ketelitian CE90
│   └── realtime/               Hitung pohon real-time RTMP & uji deteksi bebas
├── data/                       Data mentah, orthomosaic, tiles, labels, & data lapangan/misi
├── datasets/                   Dataset siap latih YOLO11
├── docs/                       Panduan teknis, pedoman anotasi, dan dokumen serah terima
├── models/                     Bobot awal (yolo11n, yolo11s, yoloe-11s-seg, mobileclip)
├── outputs/                    Hasil deteksi, evaluasi, rekap, dan dashboard HTML
├── runs/                       Hasil training & inferensi Ultralytics
└── tests/                      Data sintetis dan 14 uji otomatis (jalankan_uji.py)
```

Folder data mentah, model, `runs/`, dan `outputs/` **tidak** diunggah ke GitHub (lihat `.gitignore`).

## Dokumen

| Dokumen | Isi |
|---|---|
| [checklist_terbang.md](docs/checklist_terbang.md) | Parameter terbang (90 m, overlap 80/70%), kamera, GCP, rutinitas malam |
| [panduan_webodm.md](docs/panduan_webodm.md) | Instalasi WebODM, preset DSM/DTM, GCP, nama file hasil |
| [pedoman_anotasi.md](docs/pedoman_anotasi.md) | Aturan anotasi 2 kelas, uji konsistensi, verifikasi lapangan |
| [panduan_coba_yolo.md](docs/panduan_coba_yolo.md) | Latihan alur YOLO11 dengan dataset terbuka InterDuPa-UAV |
| [panduan_realtime.md](docs/panduan_realtime.md) | Mode real-time DJI RC 2 → RTMP → laptop |
| [docs/serah_terima/MULAI_DI_SINI.md](docs/serah_terima/MULAI_DI_SINI.md) | Ringkasan status proyek, jadwal terbang, dan rencana lanjutan |

## Sumber data luar

- InterDuPa-UAV: Luu, T. H., Ngo, Q. H., Cao, H.-L., Vanderborght, B., El Makrini, I. (2025). *InterDuPa-UAV: A UAV-based Dataset for the Classification of Intercropped Durian and Papaya Trees*. Zenodo. https://doi.org/10.5281/zenodo.15234669 (CC BY 4.0).
