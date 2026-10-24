# Panduan WebODM: Orthomosaic + DSM + DTM untuk Metode Fusi YOLO11 + CHM

WebODM (versi 3.x, mesin pengolah **ODX**) mengubah foto drone menjadi orthomosaic, DSM (permukaan termasuk pohon), dan DTM (tanah). DSM dan DTM adalah bahan `scripts/chm.py`.

## 1. Instalasi (Windows, tanpa Docker)

- Unduh **WebODM_Setup.exe v3.3.1** (± 518 MB) dari rilis resmi: https://github.com/WebODM/WebODM/releases/download/v3.3.1/WebODM_Setup.exe (halaman unduhan: https://webodm.org/download).
- Installer resmi **gratis** dan berjalan native di Windows, **tidak butuh Docker atau WSL**.
- Hati-hati: ada versi lama berganti merek yang dijual pihak lain. Pakai yang resmi saja.
- Spesifikasi laptop ini sudah memenuhi rekomendasi: RAM 16 GB, disk kosong lebih dari 100 GB, Windows 11.
- Setelah dipasang, WebODM dibuka di browser pada **http://localhost:8000**. Buat akun admin lokal; akun ini hanya ada di laptop sendiri.

## 2. Batas jumlah foto per proses (RAM 16 GB)

Dokumentasi WebODM (perkiraan konservatif): **sekitar 250 foto per 16 GB RAM**.

Pada tinggi 90 m dengan overlap 80/70%, jarak antarfoto 19,5 m × 39 m, jadi **sekitar 13 foto per hektare**. Artinya:
- **satu blok misi ≈ 18 ha ≈ 240 foto ≈ satu proses WebODM.** Proses per blok, jangan seluruh desa sekaligus.
- Tutup aplikasi lain selama proses berjalan.
- Kalau RAM habis (proses gagal atau sangat lambat), pecah blok menjadi dua, atau aktifkan `split` (opsi split-merge) di WebODM.

## 3. Opsi proses yang dipakai

Buat preset baru di WebODM bernama **"Durian Baseh (DSM+DTM)"** dengan opsi berikut:

| Opsi | Nilai | Alasan |
|---|---|---|
| `dsm` | ✔ (true) | DSM untuk CHM |
| `dtm` | ✔ (true) | DTM untuk CHM |
| `dem-resolution` | `10` (cm/piksel) | CHM dipakai di 25 cm, jadi 10 cm sudah cukup detail dan lebih ringan |
| `orthophoto-resolution` | `3` (cm/piksel) | Sesuai GSD rencana (CD-1) |
| `feature-quality` | `high` | Pencocokan foto lebih kuat di area vegetasi yang seragam |
| `pc-quality` | `medium` | `high` butuh RAM jauh lebih besar; naikkan kalau blok kecil |
| `smrf-window` | `25` (m) | Jendela filter tanah sedikit lebih besar dari tajuk durian terbesar |
| `smrf-slope` | `0.3` | Perkiraan kemiringan lereng Baseh; naikkan sampai `0.5` kalau tanah di lereng curam terpotong |
| `dem-gapfill-steps` | `3` (bawaan) | Mengisi celah DTM di bawah tajuk rapat |

Nama dan arti opsi diambil dari https://docs.webodm.org/options-flags/. Jalankan sekali dengan nilai di atas pada data uji terbang, lalu periksa hasilnya.

## 4. GCP (titik kontrol tanah)

- WebODM membaca file **`gcp_list.txt`** yang diunggah bersama foto.
  - Baris pertama berisi proyeksi, misalnya `EPSG:32749`.
  - Baris berikutnya berformat: `geo_x geo_y geo_z im_x im_y nama_foto [label]`.
- Koordinat GCP (`geo_x geo_y geo_z`) dibuat otomatis dari formulir lapangan dengan perintah:
  ```
  python scripts/buat_gcp_list.py --blok blok_A
  ```
  Posisi piksel marka di foto (`im_x im_y`) harus ditandai manual, setiap GCP di **minimal 3 foto**. Ini dikerjakan di GCP Interface WebODM atau di editor teks.
- Minimal **5 GCP** yang tersebar per blok.
- **Titik cek (CP) jangan dimasukkan sebagai GCP biasa.** Beri label berawalan `CHK-` supaya hanya dipakai untuk pengecekan, atau jangan masukkan sama sekali, lalu uji dengan `scripts/uji_ketelitian.py`.
- Nama file foto **peka huruf besar-kecil**.

## 5. Mengambil hasil

Setelah proses selesai: **Download Assets**, lalu simpan dengan nama berikut supaya cocok dengan skrip:

| Aset WebODM | Simpan sebagai |
|---|---|
| Orthophoto (GeoTIFF) | `data/orthomosaic/blok_A.tif` |
| Surface Model / DSM (GeoTIFF) | `data/orthomosaic/blok_A_dsm.tif` |
| Terrain Model / DTM (GeoTIFF) | `data/orthomosaic/blok_A_dtm.tif` |
| Laporan kualitas (PDF) | `data/orthomosaic/blok_A_report.pdf` (lampiran laporan TA) |

Lalu lanjut ke langkah 4 dan 9a di README:
```
python scripts/tile_orthomosaic.py data/orthomosaic/blok_A.tif
python scripts/chm.py data/orthomosaic/blok_A_dsm.tif --dtm data/orthomosaic/blok_A_dtm.tif
python scripts/puncak_pohon.py data/orthomosaic/blok_A_dsm_chm.tif
```

## 6. Pemeriksaan cepat hasil DSM/DTM

- Buka DTM di QGIS. Permukaannya harus mulus mengikuti lereng. Kalau ada "gundukan" berbentuk pohon, berarti filter tanah gagal: perbesar `smrf-window` atau ubah `smrf-threshold`.
- Bandingkan tinggi pohon acuan dari formulir (kolom `tinggi_m`) dengan nilai CHM di titik yang sama. Selisih rata-rata beberapa meter masih wajar, tapi kalau CHM selalu jauh lebih rendah, DTM terlalu tinggi.
- Kalau DTM buruk karena tajuk terlalu rapat, pakai `python scripts/chm.py ... --tanpa-dtm` dan bandingkan hasilnya.
