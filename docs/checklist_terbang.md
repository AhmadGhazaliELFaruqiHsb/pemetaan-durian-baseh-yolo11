# Checklist Pengambilan Citra Drone — Kunjungan Desa Baseh (6–7 November 2026)

Tujuannya: semua foto dan video yang diambil **langsung bisa dipakai** untuk orthomosaic dan YOLO11, supaya tidak perlu balik lagi ke lapangan. Cetak halaman ini dan centang di lapangan.

Parameter di bawah dihitung untuk kamera 12 MP (4032×3024) dengan focal length setara 24 mm, sesuai CD-1. Semua angka masih **awal** dan bisa diubah setelah uji terbang.

| Tinggi terbang | Cakupan 1 foto | GSD | Jarak antarjalur (overlap samping **70%**) | Jarak antarfoto (overlap depan 80%) |
|---|---|---|---|---|
| 70 m | 101 × 76 m | 2,5 cm | 30 m | 15 m |
| **90 m (rencana)** | **130 × 97 m** | **3,2 cm** | **39 m** | **19,5 m** |
| 120 m (batas regulasi) | 173 × 130 m | 4,3 cm | 52 m | 26 m |

> **Overlap samping dinaikkan dari 60% menjadi 70%** karena metode fusi YOLO11 + CHM butuh DSM (model permukaan 3D) yang bagus, bukan hanya orthomosaic. Konsekuensinya, jumlah jalur bertambah sekitar 33%, sehingga satu baterai mencakup kurang lebih 18–19 ha, bukan 25 ha. Untuk kebun yang tajuknya sangat rapat, pertimbangkan **jalur bersilangan** (terbang utara–selatan lalu barat–timur di blok yang sama) supaya tanah di sela pohon lebih banyak terlihat dan DTM lebih akurat.

Asumsinya: sisi panjang foto melintang terhadap arah terbang.

---

## A. H-7 sampai H-1 (sebelum berangkat)

- [ ] Drone sudah didaftarkan sesuai PM 37/2020. Surat izin dari pemdes dan persetujuan pemilik kebun sudah ada.
- [ ] Cek zona terbang di peta GEO aplikasi DJI Fly. Pastikan tidak ada kawasan terlarang atau terbatas.
- [ ] Mitra sudah menandai lokasi kebun. File **KML batas desa** sudah diunduh dari baseh.desa.id.
- [ ] Area dibagi menjadi **blok misi**. Satu blok = satu baterai, kira-kira ≤ 18 ha untuk foto (dengan overlap 80/70%).
- [ ] **Uji terbang sekali di area terbuka** (lapangan kampus) dengan pengaturan di bagian B. Jalankan `scripts/cek_foto_drone.py` pada hasilnya.
- [ ] Semua baterai (minimal 3) penuh, remote dan HP penuh, power bank siap.
- [ ] Kartu microSD cepat (U3/V30) dan kosong. Untuk 1 blok ≈ 150–300 foto ≈ 1–2 GB.
- [ ] Laptop membawa `.venv` dan skrip proyek. Siapkan hardisk eksternal untuk backup.
- [ ] Marka GCP 5–10 buah, ukuran ±50×50 cm, motif kotak-kotak hitam-putih atau silang, bernomor. Siapkan juga alat ukur koordinatnya.
- [ ] Formulir `data/lapangan/formulir_lapangan.xlsx` sudah dicetak atau ada di HP.
- [ ] Cek prakiraan cuaca dan angin.

## B. Pengaturan kamera dan drone (cek sebelum setiap penerbangan)

- [ ] **Gimbal −90°**, kamera tegak lurus ke bawah. Ini syarat utama: rekaman miring membuat tajuk yang jauh menumpuk (sudah terbukti di percobaan video stok).
- [ ] Mode foto **12 MP**, format **JPEG** (boleh JPEG+RAW kalau kartu cukup).
- [ ] **Timed shot / interval 2 detik.**
- [ ] Kecepatan **5–7 m/s**. Jarak antarfoto jadi 10–14 m, overlap depan lebih dari 80%.
- [ ] Shutter cepat, **≥ 1/1000 s** (mode Pro), supaya tidak blur dan efek rolling shutter kecil. ISO ≤ 400.
- [ ] **White balance tetap** (misalnya Sunny/5500 K), jangan Auto. Warna antarblok jadi konsisten, dan ini penting untuk deteksi.
- [ ] GPS terkunci: satelit ≥ 12, ikon GPS hijau. **Home point sudah tercatat.**
- [ ] **Return-to-Home altitude** lebih tinggi dari pohon dan bukit tertinggi di blok. Di lereng, titik yang lebih tinggi dari home point bisa ditabrak saat RTH.
- [ ] Kalau pakai video: resolusi 4K, gimbal −90°, dan **Camera → Video Subtitles = ON**. File `.SRT` menyimpan GPS per frame dan wajib ikut disalin.

### Tinggi terbang di lereng

Ketinggian di DJI Fly dihitung **dari titik lepas landas**, bukan dari tanah di bawah drone. Di lereng Baseh, jarak drone ke tanah berubah-ubah.
- Lepas landas dari titik **tertinggi** blok, atau dari titik tengah kalau beda tinggi di blok kecil.
- Kalau tinggi rencana 90 m, **tanah di blok tidak boleh turun lebih dari 30 m di bawah titik lepas landas**. Lebih dari itu, drone berada di atas 120 m dari tanah (melanggar PM 63/2021) dan GSD menjadi lebih kasar.
- Kalau ada tanah yang **lebih tinggi** dari titik lepas landas, jarak ke tanah berkurang. Pastikan masih aman dari pohon tertinggi.
- Beda tinggi tiap blok bisa dicek dulu dengan profil elevasi di Google Earth.

### Jalur terbang

- Garis bolak-balik (pola "lawnmower"), **jarak antarjalur ± 39 m** pada tinggi 90 m (overlap samping 70%).
- Tambahkan satu jalur di luar batas kebun di setiap sisi, supaya tepi kebun tetap tertutup minimal 2 jalur.
- DJI Fly tidak punya mode mapping grid. Jalurnya dibuat sebagai **waypoint** di DJI Fly, atau diterbangkan manual dengan timed shot. Sebelum mengandalkan aplikasi pihak ketiga, cek dulu apakah aplikasi itu mendukung drone kalian.

## C. Di lapangan, setiap blok

- [ ] Pasang **GCP** sebelum terbang:
  - sebar di tepi dan tengah blok, dan di **berbagai ketinggian**,
  - di tempat terbuka, tidak di bawah pohon,
  - ukur koordinatnya, foto markanya, catat di sheet `GCP` formulir.
- [ ] Sisihkan 2–3 marka sebagai **titik cek** (CP). Titik ini tidak dipakai untuk georeferensi, hanya untuk menguji ketelitian.
- [ ] Catat di sheet `Log_Penerbangan`: jam, blok, tinggi, angin, awan, baterai, dan jumlah foto.
- [ ] Waktu terbang ideal **pukul 10.00–14.00**, saat bayangan pendek. Hindari awan yang datang dan pergi, karena terang-gelap antarfoto mengganggu orthomosaic.
- [ ] **Batal terbang** kalau angin terasa kencang atau melebihi batas spesifikasi drone, hujan atau gerimis, kabut turun, atau sinyal sering putus.
- [ ] Jangan terbang di atas permukiman atau kerumunan. Drone harus tetap terlihat mata (VLOS).

## D. Setiap malam (wajib, supaya kesalahan ketahuan sebelum pulang)

- [ ] Salin isi kartu SD ke laptop dengan pola folder `data/raw/AAAAMMDD/blok_X/`. Video ikut beserta file `.SRT`.
- [ ] **Backup kedua** ke hardisk eksternal.
- [ ] Jalankan:
  ```
  python scripts/cek_foto_drone.py data/raw/AAAAMMDD/blok_X
  ```
  Cek peringatan yang muncul (GPS hilang, kamera miring, tinggi melebihi batas, foto blur, overlap kurang). Buka file `_jejak_foto.kml` di Google Earth untuk melihat area yang bolong.
- [ ] Kalau pakai video, ubah dulu jadi frame bergeotag (file `.SRT` harus ada di folder yang sama), lalu cek dengan skrip yang sama:
  ```
  python scripts/video_ke_frame_geotag.py data/raw/AAAAMMDD/blok_X/DJI_0001.MP4 --every-m 15
  python scripts/cek_foto_drone.py data/raw/AAAAMMDD/blok_X/frames_DJI_0001
  ```
- [ ] Kalau ada masalah, **jadwalkan terbang ulang besok pagi** untuk blok tersebut.
- [ ] Rekap titik acuan pohon dan cacah kebun hari itu di formulir.

## E. Data lapangan untuk YOLO (bersama mitra)

- [ ] **20–30 pohon durian acuan**: ambil koordinat GPS (berdiri di dekat batang), foto pohonnya, dan catat varietas kalau diketahui (Kusan, Susu, dll.).
- [ ] Untuk pohon acuan, **perkirakan juga tinggi pohon** (kolom `tinggi_m`), misalnya dengan aplikasi pengukur tinggi di HP atau metode bayangan/klinometer. Data ini dipakai untuk memvalidasi CHM.
- [ ] **±10 pohon mirip** yang bukan durian (nangka, rambutan, manggis, jengkol, dll.), dengan data yang sama.
- [ ] **Kebun sampel untuk cacah manual**: 2–3 kebun dihitung manual jumlah duriannya, dan batas kebunnya dicatat. Kebun ini nanti masuk split **test**, tidak boleh dipakai untuk latih.
- [ ] Wawancara mitra untuk CD-2: catat jawabannya dan minta tanda tangan atau foto bersama sebagai bukti lampiran.
