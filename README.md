# Pemetaan Pohon Durian Desa Baseh: Drone + YOLO11 + CHM

Pipeline capstone *Rancang Bangun Sistem Pemetaan Sebaran Pohon Durian Berbasis Drone Survey dan Computer Vision* (S1 Teknik Komputer, Telkom University), dari foto drone sampai peta dan rekap jumlah pohon untuk mitra (Pemdes Baseh dan Kelompok Tani Sri Rahayu).

**Metode utama: fusi YOLO11 + CHM.** YOLO11 (2 kelas: `durian`, `pohon_lain`) mengenali *jenis* pohon dari foto. CHM (DSM − DTM dari fotogrametri) memberi *tinggi dan puncak* setiap pohon. Gabungan keduanya memecah tajuk yang menyatu, menggabungkan deteksi ganda, dan membuang tanaman pendek. Dengan cara ini, salah hitung yang menjadi kelemahan pendekatan YOLO-saja bisa ditekan.

## Persiapan (sekali saja)

```
python -m venv .venv
.venv\Scripts\activate
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu126
pip install -r requirements.txt
python scripts/check_env.py
python tests/jalankan_uji.py --cepat
```
Perintah terakhir menjalankan 11 uji otomatis. Kalau semuanya **LULUS**, instalasi benar. Pipeline sudah diuji di RTX 4050 Laptop (6 GB), PyTorch 2.14 CUDA 12.6, Ultralytics 8.4, dan Windows 11. Software fotogrametri: **WebODM 3.3** (installer Windows gratis, lihat [panduan_webodm.md](docs/panduan_webodm.md)).

## Cara pakai cepat

### A. Di lapangan, setiap malam
```
python scripts/cek_foto_drone.py data/raw/20261106/blok_A
```
Perintah ini mengecek GPS, kemiringan kamera, tinggi terbang, foto blur, overlap, dan cakupan. Buka `outputs/cek_foto/blok_A/*_jejak_foto.kml` di Google Earth untuk melihat area yang bolong. Lihat juga [checklist_terbang.md](docs/checklist_terbang.md).

### B. Membuat model durian (sekali, lalu diperbarui)
```
python scripts/tile_orthomosaic.py data/orthomosaic/blok_A.tif
python scripts/prelabel.py data/tiles/blok_A --contoh <label 1 tile berisi contoh durian & pohon_lain>.txt
     → koreksi di CVAT, simpan ke data/labels/blok_A/   (pedoman: docs/pedoman_anotasi.md)
python scripts/split_by_area.py --group grid --cell 100 --test-areas <kebun sampel cacah>
python scripts/train.py --model yolo11s.pt --epochs 100 --imgsz 1024
```

### C. Memproses satu blok: SATU PERINTAH
Setelah WebODM menghasilkan orthomosaic, DSM, dan DTM:
```
python scripts/proses_blok.py data/orthomosaic/blok_A.tif --model runs/train/durian/weights/best.pt ^
    --dsm data/orthomosaic/blok_A_dsm.tif --dtm data/orthomosaic/blok_A_dtm.tif ^
    --batas data/lapangan/batas_desa_baseh.kml --wilayah data/lapangan/batas_kebun_semua.kml
```
Perintah ini menjalankan deteksi YOLO11, CHM, puncak pohon, fusi, evaluasi lapangan, lalu peta dan rekap. Semua hasilnya ada di `outputs/blok_A/`:
- `blok_A_pohon.geojson`: hasil YOLO saja (pembanding),
- `blok_A_pohon_fusi.geojson`: hasil **fusi** (hasil utama),
- `evaluasi_yolo/` dan `evaluasi_fusi/`: perbandingan dengan cacah lapangan,
- `rekap/`: **peta PDF/PNG, Excel rekap, KML Google Earth** untuk mitra.

### Dashboard desa (satu file HTML, tanpa internet)
```
python scripts/buat_dashboard.py
```
Hasilnya `outputs/dashboard/dashboard_baseh.html`. File ini dibuka dengan browser biasa, tanpa server dan tanpa internet, jadi bisa dikirim lewat WhatsApp atau flashdisk ke Pemdes. Isinya:
- **Peta:** relief lereng dari DEM, batas desa, dan 22 blok misi. Untuk setiap blok yang sudah diproses: orthomosaic, titik durian, dan titik yang perlu dicek. Klik titik untuk melihat tinggi, lebar tajuk, dan alasan keputusannya.
- **Panel:** jumlah per blok dan per kebun (dibandingkan dengan cacah lapangan), pilihan **Fusi vs YOLO saja**, ambang keyakinan, histogram tinggi, ringkasan evaluasi, dan tombol unduh GeoJSON/CSV.

`proses_blok.py` memperbarui dashboard ini otomatis (semua `outputs/*/info_blok.json`). Untuk melihat tampilan lengkap sebelum ada hasil survei, jalankan `python tests/buat_demo_dashboard.py`. Hasilnya `outputs/dashboard/dashboard_contoh.html`, berisi data sintetis dengan tanda **"Contoh"**. Peta otomatis membuka blok yang sudah diolah (atau seluruh area blok misi kalau belum ada). Tambahkan `#desa` di akhir alamat file untuk membuka seluruh desa.

### D. Mode real-time (pemantauan di lapangan)
```
python scripts/realtime_hitung.py --source rtmp://127.0.0.1:1935/drone --model runs/train/durian/weights/best.pt --simpan
```
Video dari DJI RC 2 dikirim lewat RTMP ke laptop. Panduan lengkapnya ada di [panduan_realtime.md](docs/panduan_realtime.md).

### E. Untuk laporan (CD-2/CD-3)
| Kebutuhan | Perintah |
|---|---|
| Kalibrasi parameter fusi dengan cacah kebun | `python scripts/kalibrasi_fusi.py outputs/blok_A/blok_A_tajuk_box.geojson outputs/blok_A/blok_A_dsm_chm.tif` |
| Perbandingan varian YOLO11 (n/s/m, imgsz) | `python scripts/bandingkan_model.py --konfig yolo11n:640 yolo11s:640 yolo11s:1024 yolo11m:640` |
| Ketelitian posisi (CE90, Perka BIG 15/2014) | `python scripts/uji_ketelitian.py data/lapangan/cp_di_orthomosaic.csv --crs EPSG:32749` |
| Konsistensi antarpenganotasi | `python scripts/compare_annotations.py data/labels_A/blok_A data/labels_B/blok_A` |

## Daftar skrip

| Tahap | Skrip | Fungsi |
|---|---|---|
| Lapangan | `buat_formulir.py` | Formulir Excel: titik acuan, GCP/CP, log terbang, cacah kebun, wawancara mitra |
| | `cek_foto_drone.py` | Cek kualitas foto DJI + jejak foto (KML) + peta cakupan |
| | `video_ke_frame_geotag.py` | Video DJI + SRT → foto JPG bergeotag (metode video) |
| | `extract_frames.py` | Ambil frame video tanpa GPS (untuk dataset) |
| Fotogrametri | `buat_gcp_list.py` | `gcp_list.txt` untuk WebODM dari formulir + perkiraan posisi marka di foto |
| Dataset | `tile_orthomosaic.py` | Potong orthomosaic menjadi tile + `tiles_index.json` |
| | `siapkan_foto_dataset.py` | Foto drone biasa → tile ber-GSD target (dataset luar, mis. InterDuPa-UAV) |
| | `prelabel.py` | Label awal otomatis (YOLOE visual prompt / model sendiri) → zip CVAT |
| | `compare_annotations.py` | Uji konsistensi dua penganotasi (presisi, recall, F1) |
| | `split_by_area.py` | Bagi train/val/test **per area** + buang tile perbatasan (anti-bocor) |
| Model | `train.py` | Latih YOLO11 |
| | `bandingkan_model.py` | Bandingkan varian model (mAP, galat hitung, FPS) untuk CD-3 |
| Deteksi | `detect_to_geojson.py` | Deteksi pada orthomosaic besar per tile → GeoJSON/CSV |
| | `chm.py` | CHM = DSM − DTM (atau `--tanpa-dtm`) |
| | `puncak_pohon.py` | Puncak pohon (local maxima berjendela variabel) + batas tajuk (watershed) |
| | `fusi_yolo_chm.py` | **Fusi YOLO11 + CHM** (metode utama) |
| | `proses_blok.py` | **Satu perintah** untuk satu blok (deteksi → fusi → evaluasi → peta) |
| | `realtime_hitung.py` | Hitung pohon real-time dari stream/video (tracking + garis hitung) |
| Evaluasi | `evaluasi_lapangan.py` | vs cacah kebun, titik acuan, dan tinggi CHM |
| | `kalibrasi_fusi.py` | Grid search parameter fusi (kebun test tidak dipakai) |
| | `uji_ketelitian.py` | RMSE, CE90, kelas Perka BIG 15/2014 |
| Hasil | `rekap_peta.py` | Peta PDF/PNG, Excel rekap per kebun/dusun, KML, GeoJSON |
| | `buat_dashboard.py` + `dashboard_template.html` | Dashboard desa: satu file HTML offline (peta, jumlah per blok/kebun, evaluasi, unduh) |
| Bantuan | `geo_utils.py`, `photo_meta.py` | Fungsi bersama (UTM, KML/GeoJSON, metadata DJI) |
| Uji | `make_test_ortho.py`, `tests/` | Data sintetis + 14 uji otomatis |

## Dokumen

| Dokumen | Isi |
|---|---|
| [checklist_terbang.md](docs/checklist_terbang.md) | Parameter terbang (90 m, overlap 80/70%), pengaturan kamera, GCP, rutinitas malam |
| [panduan_webodm.md](docs/panduan_webodm.md) | Instalasi WebODM, preset DSM/DTM, GCP, nama file hasil |
| [pedoman_anotasi.md](docs/pedoman_anotasi.md) | Aturan anotasi 2 kelas, uji konsistensi, verifikasi lapangan |
| [panduan_coba_yolo.md](docs/panduan_coba_yolo.md) | Latihan alur YOLO11 dengan dataset terbuka InterDuPa-UAV |
| [panduan_realtime.md](docs/panduan_realtime.md) | Mode real-time DJI RC 2 → RTMP → laptop |

## Struktur folder

```
data/raw/            foto & video mentah per tanggal/blok (jangan diedit)
data/orthomosaic/    orthomosaic, DSM, DTM (GeoTIFF) dari WebODM
data/tiles/          tile JPG + tiles_index.json
data/labels/         label hasil koreksi (YOLO .txt) per orthomosaic
data/labels_awal/    label awal otomatis (belum dikoreksi)
data/lapangan/       formulir, batas desa/kebun (KML), CSV titik cek, GCP
datasets/durian/     dataset siap latih (diisi split_by_area.py)
docs/                panduan dan pedoman
models/              bobot awal (yolo11n, yoloe-11s-seg)
runs/                hasil training
outputs/             hasil deteksi, evaluasi, rekap
scripts/             semua skrip
tests/               uji otomatis
```
Folder data, model, `runs/`, dan `outputs/` **tidak** diunggah ke GitHub (lihat `.gitignore`). Simpan dan bagikan lewat Drive atau hardisk.

## Catatan penting

- **Pembagian data harus per area**, bukan acak per tile (CD-1 subbab 1.2). Kebun sampel cacah lapangan wajib masuk `test`, dan tidak dipakai untuk kalibrasi.
- **YOLOE hanya untuk label awal.** Model akhir adalah YOLO11 yang dilatih dengan data Baseh.
- **Jumlah pohon = pohon yang tampak dari udara.** Pohon yang tertutup penuh tajuk lain tidak terhitung (batasan CD-1).
- **Mode real-time adalah perkiraan cepat**: pohon yang terlihat lagi di jalur berikutnya bisa terhitung ulang. Hitungan akurat tetap dari `proses_blok.py`.
- Kalau laptop terasa berat saat training, pakai `--workers 0`. Untuk kecepatan penuh, nyalakan mode performa laptop (lihat panduan real-time).
- **Status:** semua skrip lulus 14 uji otomatis dengan data sintetis. **Belum ada yang diuji pada foto, video, atau orthomosaic asli Baseh**, dan model durian Baseh belum dilatih.

## Sumber data luar

- InterDuPa-UAV: Luu, T. H., Ngo, Q. H., Cao, H.-L., Vanderborght, B., El Makrini, I. (2025). *InterDuPa-UAV: A UAV-based Dataset for the Classification of Intercropped Durian and Papaya Trees*. Zenodo. https://doi.org/10.5281/zenodo.15234669 (CC BY 4.0).
