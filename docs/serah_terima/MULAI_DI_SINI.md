# Serah Terima Proyek TA: Pemetaan Pohon Durian Desa Baseh (Drone + YOLO11)

> **Untuk AI asisten (Antigravity) yang melanjutkan proyek ini:**
> - Baca file ini dulu.
> - Kalau butuh detail keputusan atau alasan, lihat `RIWAYAT_CHAT_LENGKAP.md`.
> - Kode ada di `D:\TA 2026_2027\YOLO 11` (repo GitHub privat `AhmadGhazaliELFaruqiHsb/pemetaan-durian-baseh-yolo11`, branch `main`).
> - Pengguna berkomunikasi dalam **bahasa Indonesia santai**. Jawab dalam bahasa Indonesia.

Dibuat: 30 November 2026, dari sesi Claude Code (22 Oktober – 30 November 2026).

---

## 1. Isi folder ini

| File | Isi |
|---|---|
| `MULAI_DI_SINI.md` | Ringkasan lengkap: konteks, metode, file, status, langkah berikutnya (file ini) |
| `RIWAYAT_CHAT_LENGKAP.md` | Semua pesan pengguna dan jawaban asisten (teks saja), urut waktu, dari 3 sesi |
| `transkrip_claude_code.zip` | Ekspor mentah sesi terakhir (JSONL + metadata + screenshot, ±59 MB). Hanya dibutuhkan kalau perlu detail perintah atau output |
| `CD1 - ....docx` | Dokumen CD-1 (sudah disahkan, rev. 9, 13 Okt 2026) |
| `CD2 - ....docx` / `.pdf` | Dokumen CD-2 (spesifikasi, 12 halaman, 7 batasan B-01..B-07, 20 spesifikasi S-01..S-20) |

---

## 2. Konteks proyek

- **Judul:** Rancang Bangun Sistem Pemetaan Sebaran Pohon Durian Berbasis Drone Survey dan Computer Vision (Studi Kasus Desa Baseh, Kec. Kedungbanteng, Kab. Banyumas).
- **Tim** (S1 Teknik Komputer, Telkom University):
  - Ahmad Ghazali El-Faruqi Hsb (101032330080), pengguna utama
  - Farrel Erza Farandi (101032330169)
  - Fransisco Sitepu (101032300004)
- **Pembimbing 1:** Umar Ali Ahmad, Ph.D.
- **Mitra:** Pemdes Baseh dan Kelompok Tani Sri Rahayu.
- **Perangkat:**
  - DJI Mini 4 Pro dengan **DJI RC 2** (ada layar).
  - Laptop: Windows 11, RTX 4050 6 GB. GPU sering di mode hemat daya (P3, ±9 W), jadi nyalakan mode performa sebelum training atau inferensi.
- **Tahap dokumen:** CD-1 sudah disahkan dan CD-2 sudah selesai. Berikutnya CD-3 (implementasi dan pengujian).

### Permintaan dosen

Metode harus lebih presisi daripada kelompok sebelumnya (DurianCount: YOLOv11 saja tanpa drone, presisi 82,68%, RMSE 3,70 m).

Metode yang dipilih: **fusi YOLO11 + CHM** (Canopy Height Model).
- CHM = DSM − DTM, dihasilkan WebODM/OpenDroneMap dari foto drone.
- Puncak pohon dicari dengan local maxima jendela variabel, lalu dipisah dengan watershed.
- YOLO11 mengklasifikasi **2 kelas**: `durian` dan `pohon_lain`.
- Evaluasi:
  - akurasi posisi CE90 (Perka BIG 15/2014),
  - pembagian data **per area** (bukan acak) supaya tidak bocor,
  - presisi, recall, dan MAPE jumlah pohon terhadap cacah lapangan,
  - SUS untuk kegunaan aplikasi.

---

## 3. Struktur repo `YOLO 11` (semua sudah di GitHub)

### Skrip utama (`scripts/`)

| Kelompok | Skrip | Fungsi singkat |
|---|---|---|
| Lingkungan | `check_env.py` | Cek Python, Torch, CUDA, Ultralytics |
| Dataset | `extract_frames.py`, `video_ke_frame_geotag.py`, `siapkan_foto_dataset.py`, `prelabel.py`, `compare_annotations.py`, `split_by_area.py` | Frame video (geotag dari SRT DJI), label awal, pembagian train/val/test per area |
| Training | `train.py` | Latih YOLO11 (ada `__main__` guard; `--workers` default 2 karena Windows) |
| Orthomosaic | `tile_orthomosaic.py`, `detect_to_geojson.py`, `geo_utils.py` | Potong ortho jadi tile, deteksi, gabung ke GeoJSON berkoordinat |
| CHM dan fusi | `chm.py`, `puncak_pohon.py`, `fusi_yolo_chm.py`, `kalibrasi_fusi.py` | CHM, puncak pohon, fusi YOLO + CHM, kalibrasi parameter |
| Satu perintah | `proses_blok.py` | Alur lengkap untuk satu blok |
| Evaluasi | `evaluasi_lapangan.py`, `uji_ketelitian.py`, `bandingkan_model.py` | Presisi/recall vs data lapangan, CE90, perbandingan varian YOLO11 |
| Keluaran | `rekap_peta.py` | Peta PDF/PNG, Excel, KML |
| Real-time | `realtime_hitung.py` | Hitung pohon dari siaran RTMP RC 2 (ByteTrack, fp16) |
| Lapangan | `cek_foto_drone.py`, `buat_formulir.py`, `buat_gcp_list.py`, `photo_meta.py` | Cek foto, formulir lapangan, GCP untuk ODM |
| **Perencanaan terbang** | `rencana_blok.py`, `rencana_blok_io.py`, `utm_lite.py`, `dem_dari_sampel.py` | Bagi desa jadi blok ±18 ha (di bawah 800 mdpl), DEM SRTM kustom |
| **Misi KMZ** | `cek_misi_kmz.py`, `titik_lepas_landas.py`, `buat_batas_pangkas.py`, `pangkas_blok_kml.py` | Periksa KMZ DJI, pindah titik lepas landas + koreksi tinggi, pangkas area sawah |
| Lama | `buat_kml_misi.py` | KML 19 pita untuk Drone Nation Mapper (sudah diganti AerialNav) |

### Dokumen dan uji

- **Dokumen (`docs/`):** `pedoman_anotasi.md` (v0.2, 2 kelas), `checklist_terbang.md`, `panduan_webodm.md`, `panduan_coba_yolo.md`, `panduan_realtime.md`, `panduan_coba_deteksi_bebas.md`. Ringkasan proyek ada di `README.md`.
- **Uji otomatis:** `python tests/jalankan_uji.py`. Ada 13 uji, semuanya lulus (`--cepat` menjalankan 10 uji). Datanya sintetis, dibuat oleh `tests/data_sintetis.py`.

### Data lapangan (`data/lapangan/`)

- `batas_desa_baseh.kml`: batas desa, dari https://baseh.desa.id/kml/batas_desa_rtrw.kml.
- `blok/`:
  - 22 blok misi (`blok_01..22.kml`, `blok_semua.kml`, `ringkasan_blok.csv`),
  - DEM `dem_srtm_baseh.tif` (SRTM 30 m, dipakai sebagai Custom DEM di AerialNav),
  - `blok_05..10_hutan.kml` dan `area_hutan_blok05_10.kml` (versi tanpa sawah).
- `misi/`: KMZ Blok 01–22 versi pertama, dengan titik lepas landas di jalan OSM. Ringkasan di `README_misi.md`.
- **`misi_blok05_10_tanpa_sawah/`: versi terbaru Blok 05–10** (lihat bagian 5).
- `catatan_lapangan.md`: hasil tinjau bersama mitra.
- `formulir_lapangan.xlsx`: formulir lapangan.

---

## 4. Lingkungan dan hal teknis yang perlu diketahui

- **Python venv:** `D:\TA 2026_2027\YOLO 11\.venv`.
  - Ultralytics 8.4.x, PyTorch dengan CUDA 12.6.
  - Jalankan skrip dari root repo, contoh: `.\.venv\Scripts\python.exe scripts\xxx.py`.
- **Konflik PROJ/GDAL:** PostgreSQL/PostGIS memasang variabel sistem `PROJ_LIB`/`GDAL_DATA` yang bentrok dengan rasterio.
  - Solusinya ada di file lokal `.venv\Lib\site-packages\zz_rasterio_data.pth`, yang mengarahkan ke data bawaan rasterio.
  - Variabel sistem sengaja tidak diubah. Kalau venv dibuat ulang, buat lagi file `.pth` itu.
- **WebODM 3.3.1:** terpasang native di `D:\WebODM`, port **29800** (bukan 8000).
  - Harus dibuka dari Start Menu/Explorer. Kalau dijalankan dari terminal, nodeodx gagal (ENOENT).
- **Dataset uji coba:** InterDuPa-UAV (tile di `data/tiles/idp_*`). Labelnya masih label awal, belum dikoreksi.
  - YOLOE-11 hanya dipakai untuk percobaan dan label awal. Model akhir tetap YOLO11 yang dilatih dengan data durian Baseh.
- **AerialNav** (https://aerial-nav.com): akun PRO, login di Chrome pengguna.
  - AerialNav tidak punya pengaturan titik lepas landas. Drone dianggap lepas landas di waypoint pertama, dan ketinggian dihitung `relativeToStartPoint`.
  - Karena itu titik lepas landas dipindah lewat `titik_lepas_landas.py`. Semua ketinggian digeser sebesar beda tinggi tanah (dari DEM), dan urutan jalur bisa dibalik atau dimulai dari sudut lain.
  - Setiap kali Terrain Following dinyalakan, muncul dialog peringatan. **Minta izin pengguna dulu sebelum mengklik "Saya Mengerti & Setuju".**

### Preferensi pengguna

- Setiap perubahan kode langsung di-commit dan di-push ke GitHub.
- Halaman web dibuka di browser default Windows (Chrome), bukan browser bawaan IDE.
- Jangan pernah mengisi password. Login dilakukan pengguna sendiri.
- Hapus data atau terima syarat hanya setelah pengguna setuju.

---

## 5. Rencana terbang (status 30 Nov 2026)

### Pengaturan semua misi

| Parameter | Nilai |
|---|---|
| Tinggi | 90 m di atas tanah, Terrain Following (DEM kustom) |
| GSD | ±3,1 cm/px |
| Kamera | 12 MP JPEG, 4:3 |
| Kecepatan | 7 m/s |
| Overlap | 80/70 |
| Arah jalur | Timur–barat (0°) |
| Gimbal | −90° |
| Sinyal hilang | Continue |
| Selesai | RTH |

### Blok 05–10: versi terbaru, siap dicoba

- Folder: `data/lapangan/misi_blok05_10_tanpa_sawah/`, juga di `Downloads\Misi Baseh Blok 05-10 (tanpa sawah)\`.
- **Saran mitra (28 Nov):**
  - sisi barat hanya sampai batas hutan, sawah tidak ikut,
  - lepas landas dari **jalan raya**.
- **Di AerialNav:** dibuat ulang sebagai "Baseh Blok 05..10 Hutan – Pemetaan 90 m". Misi lama Blok 5–10 sudah dihapus.
- **Pakai `Baseh_Blok_XX.kmz`, bukan `asli_AerialNav/`.**

| Blok | Lepas landas (jalan raya) | Tanah | Foto | Waktu | Max Altitude DJI Fly |
|---|---|---|---|---|---|
| 05 | −7.363653, 109.182286 | 307 mdpl | 194 | 10 mnt 16 dtk | 140 m |
| 06 | −7.362782, 109.187769 | 333 mdpl | 218 | 11 mnt 23 dtk | 150 m |
| 07 | −7.359513, 109.183788 | 385 mdpl | 223 | 11 mnt 37 dtk | 120 m |
| 08 | −7.359341, 109.183717 | 386 mdpl | 240 | 12 mnt 26 dtk | 150 m |
| 09 | −7.358111, 109.183187 | 404 mdpl | 255 | 13 mnt 8 dtk | 140 m |
| 10 | −7.355192, 109.182121 | 431 mdpl | 271 | 13 mnt 53 dtk | 130 m |

- Setiap blok berisi **6 jalur**, masing-masing 33–48 waypoint. Waypoint berjarak ±19 m, jalur berjarak ±38 m.
- Ukuran foto 12 MP: total ±7 GB untuk 6 blok.

### Blok lain

- **Blok 01:** ⛔ jangan diterbangkan dulu. Misinya dibuat dengan SRTM Online, jadi ketinggiannya kasar dan drone hanya ±37 m di atas tanah di lereng. Buat ulang di AerialNav dengan DEM kustom.
- **Blok 02–04 dan 11–22:** ada di `data/lapangan/misi/`. Titik lepas landasnya di jalan OSM dan belum dicek di lapangan.
- **Hasil tinjau mitra (30 Nov):**
  - Blok 15 bisa dijangkau, tapi **duriannya jarang**.
  - Blok **"15 ke bawah"** (kemungkinan Blok 01–14, belum dikonfirmasi) **banyak durian**, jadi itu prioritas mapping.

### Aturan keselamatan

- Lepas landas tepat di titik pada tabel, atau di tempat yang sama tinggi sampai sedikit lebih tinggi. **Jangan dari tempat yang lebih rendah.**
- Atur Max Altitude di DJI Fly per blok.
- Gunakan pengamat (VLOS) kalau waypoint lebih dari 500 m.
- Batas legal 120 m di atas tanah.

---

## 6. Yang belum selesai / langkah berikutnya

1. **Uji impor 1 KMZ di DJI RC 2.** Cek apakah jumlah waypoint 206–283 diterima, dan apakah titik awal serta tinggi sesuai tabel.
2. **Terbang uji Blok 05** (paling kecil), lalu proses di WebODM. Cek orthomosaic dan DSM di area tajuk rapat.
   - Kalau ada yang bolong, naikkan overlap samping ke 80% untuk blok berikutnya. Di puncak pohon, overlap samping efektif hanya ±59%.
3. **Buat ulang misi Blok 01** di AerialNav dengan DEM kustom.
4. **Konfirmasi ke mitra lewat WA.** Draf pertanyaannya ada di riwayat chat:
   - apakah "15 ke bawah" = Blok 01–14, dan blok mana yang paling banyak durian,
   - tempat lepas landas yang bisa dipakai, dan izin pemilik kebun,
   - kabel listrik atau tower yang perlu dihindari,
   - waktu terbang dan siapa yang mendampingi,
   - cacah pohon per kebun dan ±20–30 pohon acuan untuk ground truth.
5. Kemungkinan perlu menyesuaikan Blok 01–04 dan 11–14 juga (batas sawah dan lepas landas dari jalan raya), mengikuti cara Blok 05–10:
   1. `buat_batas_pangkas.py`
   2. `pangkas_blok_kml.py`
   3. buat misi di AerialNav dengan DEM kustom
   4. `titik_lepas_landas.py --jalan-raya`
6. **Setelah ada foto asli:**
   1. WebODM (ortho, DSM, DTM),
   2. anotasi 2 kelas sesuai `docs/pedoman_anotasi.md`,
   3. `split_by_area.py`,
   4. `train.py` (hanya kalau pengguna bilang laptop sedang tidak dipakai),
   5. `proses_blok.py`,
   6. `evaluasi_lapangan.py` dan `uji_ketelitian.py`,
   7. bahan CD-3.
7. Undang Farrel dan Fransisco sebagai kolaborator GitHub. Username mereka belum dikirim pengguna.
8. Uji real-time RTMP dari RC 2 (`realtime_hitung.py`, `docs/panduan_realtime.md`).

---

## 7. Cara cepat (perintah)

```powershell
cd "D:\TA 2026_2027\YOLO 11"
.\.venv\Scripts\python.exe scripts\check_env.py
.\.venv\Scripts\python.exe tests\jalankan_uji.py --cepat
# periksa misi KMZ
.\.venv\Scripts\python.exe scripts\cek_misi_kmz.py "data\lapangan\misi_blok05_10_tanpa_sawah\Baseh_Blok_05.kmz"
# pindah titik lepas landas ke jalan raya (folder berisi Baseh_Blok_XX.kmz + asli_AerialNav\)
.\.venv\Scripts\python.exe scripts\titik_lepas_landas.py "<folder misi>" --blok 5-10 --jalan-raya
```
