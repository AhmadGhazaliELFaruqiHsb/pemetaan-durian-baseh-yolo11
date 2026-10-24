# Pedoman Anotasi Pohon Durian — Desa Baseh

Versi 0.1 (23 Oktober 2026). Pedoman ini dipakai bersama oleh semua penganotasi agar hasil anotasi konsisten (CD-1 subbab 1.2: "diperlukan pedoman anotasi yang tertulis, pemeriksaan konsistensi antarpenganotasi, dan verifikasi sebagian anotasi di lapangan"). Setiap perubahan aturan dicatat di bagian **Riwayat Perubahan**.

---

## 1. Alat anotasi

**Rekomendasi: CVAT** (https://app.cvat.ai, atau dipasang sendiri dengan Docker).
- Bisa dipakai bertiga dalam satu proyek, dan tugas bisa dibagi per penganotasi.
- Bisa ekspor langsung ke format **YOLO** sesuai kebutuhan `datasets/durian`.
- Ada mode *review* untuk pemeriksaan silang.

Alternatif lain:
- **Label Studio** (`pip install label-studio`, jalan lokal di browser). Pasang di environment terpisah supaya tidak bentrok dengan `.venv` YOLO.
- **X-AnyLabeling** (aplikasi desktop). Bisa memberi label awal pakai model YOLO11 hasil training sementara, sehingga anotasi tahap berikutnya lebih cepat.

Pengaturan proyek:
- **Dua label**: `durian` (kelas 0) dan `pohon_lain` (kelas 1). Tipe anotasi: **bounding box (rectangle)**.
  - `pohon_lain` = pohon **tinggi** yang bukan durian dan mudah tertukar dengan durian: nangka, rambutan, manggis, kelapa, jengkol, petai, alpukat, dan sejenisnya.
  - Tujuannya supaya model belajar membedakan, sehingga pohon lain tidak ikut terhitung sebagai durian. Salah hitung jenis ini adalah sumber kesalahan terbesar kelompok capstone sebelumnya (presisi 82,7%).
  - Semak, pisang, kopi, dan tanaman pendek lain **tidak dianotasi sama sekali**, karena sudah tersaring otomatis oleh CHM (lebih pendek dari 5 m).
- Tambahkan atribut pada box (CVAT: *attribute*, checkbox):
  - `ragu` (ya/tidak): diisi "ya" kalau tidak yakin itu durian.
  - `terpotong` (ya/tidak): diisi "ya" kalau tajuknya terpotong tepi tile.
- Gambar yang diunggah adalah tile hasil `scripts/tile_orthomosaic.py`. **Jangan mengganti nama file tile**, karena nama itu dipakai untuk melacak posisi tile di peta.

Ekspor:
- CVAT: *Export dataset → YOLO 1.1*. File `.txt` di folder `obj_train_data/` disalin ke `data/labels/<nama_orthomosaic>/`.
- **Tile yang sudah diperiksa dan memang tidak ada durian tetap harus punya file `.txt` kosong.** CVAT membuatnya otomatis untuk tile yang ditandai selesai. Tile tanpa file `.txt` dianggap **belum dianotasi** dan tidak ikut ke dataset.

---

## 2. Apa yang dianotasi

| Dianotasi sebagai `durian` | Tidak dianotasi |
|---|---|
| Tajuk pohon durian yang tampak dari atas, termasuk pohon muda kalau tajuknya sudah jelas terlihat | Pohon lain: kelapa, nangka, rambutan, manggis, cengkeh, pinus, bambu, dan sebagainya |
| Durian yang sebagian tajuknya tertutup pohon lain, selama **lebih dari ±30% tajuknya tampak** | Durian yang tertutup penuh dan tidak terlihat dari atas (sesuai batasan CD-1) |
| Durian di tepi kebun, pekarangan, atau tepi jalan di dalam area survei | Bayangan pohon, semak, dan tanaman bawah |
| | Bibit yang tajuknya lebih kecil dari ±1 m (sekitar 30 piksel pada GSD 3 cm) |

**Ciri durian dari atas** (perlu diperkuat dengan foto acuan dari lapangan, lihat bagian 5):
- Tajuknya cenderung lonjong atau meruncing ke atas, sehingga dari atas terlihat membulat dengan pusat yang jelas.
- Daun bagian atas hijau tua mengilap. Sisi bawah daun berwarna cokelat keemasan dan kadang terlihat saat tertiup angin.
- Teksturnya lebih halus dan rapat dibanding tajuk nangka yang kasar atau kelapa yang berbentuk bintang.

---

## 3. Cara menggambar box

1. **Box mengikuti tepi luar tajuk** yang tampak, serapat mungkin. Bayangan di tanah tidak ikut dimasukkan.
2. **Satu pohon = satu box.** Kalau satu pohon bercabang besar, tetap dihitung satu pohon (lihat batang atau pusat tajuk).
3. **Tajuk yang menyatu:** cari pusat-pusat tajuk, yaitu titik paling terang atau tinggi dengan pola daun memancar dari tengah. Setiap pusat dihitung satu pohon. Garis batas antar box ditarik di "lembah" antar tajuk. Box **boleh saling tumpang tindih**.
4. **Tidak yakin itu satu atau dua pohon?** Gambar sesuai dugaan terbaik, beri atribut `ragu = ya`, lalu catat nama file di lembar catatan untuk dicek ke lapangan.
5. **Tajuk terpotong tepi tile:** tetap dianotasi kalau bagian yang tampak lebih dari ±30% tajuk. Box dipotong sampai tepi gambar, dan diberi atribut `terpotong = ya`.
6. **Area nodata** (hitam atau transparan di tepi orthomosaic) tidak dianotasi.

---

## 4. Pembagian kerja dan pemeriksaan konsistensi

- Tile dibagi per **blok misi atau area**, bukan diacak, supaya satu orang memegang satu area utuh.
- **Uji konsistensi:** sekitar 10% tile (diambil dari setiap area) dianotasi **dua kali oleh dua orang yang berbeda** secara terpisah, tanpa saling melihat hasil.
- Hasil kedua anotasi dibandingkan dengan perintah ini:

  ```
  python scripts/compare_annotations.py data/labels_A/<orthomosaic> data/labels_B/<orthomosaic>
  ```

  Target sementara: **F1 ≥ 0,80 pada IoU 0,5** dan selisih jumlah pohon ≤ 10%. Angka final ditetapkan di CD-2.
- Kalau target belum tercapai, bahas bersama tile-tile yang paling berbeda. Lalu perjelas pedoman ini, catat di Riwayat Perubahan, dan perbaiki anotasi yang terdampak.

---

## 5. Verifikasi lapangan

- Sebelum anotasi besar-besaran, ambil **foto acuan** bersama mitra: tandai sekitar 20–30 pohon durian dan sekitar 10 pohon non-durian yang mirip (nangka, rambutan, dan sebagainya) dengan GPS ponsel. Simpan koordinatnya di `data/lapangan/acuan.csv`.
- Titik-titik acuan itu ditampilkan di atas orthomosaic (misalnya pakai QGIS) untuk melatih mata penganotasi.
- Tile yang ditandai `ragu` diprioritaskan untuk dicek di lapangan. Hasil ceknya dipakai untuk memperbaiki label.
- Sampel kebun untuk **pencacahan lapangan** (validasi akhir sesuai CD-1) **tidak boleh** dipakai sebagai data latih. Masukkan area tersebut ke split `test`.

---

## 6. Pembagian train/val/test

- Pembagian dilakukan **per area**, bukan per tile acak, supaya tile yang bertetangga dan saling tumpang tindih tidak terpecah ke train dan test.
- Perintahnya:

  ```
  python scripts/split_by_area.py --group grid --cell 100
  ```

  Opsi `--group raster` membuat satu orthomosaic = satu area. Opsi `--test-areas` memaksa area tertentu (misalnya kebun sampel cacah lapangan) masuk ke `test`.

---

## Riwayat Perubahan

| Versi | Tanggal | Perubahan |
|---|---|---|
| 0.1 | 23 Okt 2026 | Draf awal |
| 0.2 | 23 Okt 2026 | Ditambah kelas `pohon_lain` untuk metode fusi YOLO11 + CHM |
