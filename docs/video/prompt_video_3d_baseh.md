# Prompt video 3D Desa Baseh

Acuan: reel "Jakarta, rebuilt in code" dari zaldintech (62 detik, 16:9, three.js + OpenStreetMap + ElevenLabs). Yang ditiru tekniknya. Isi videonya menjelaskan capstone ini: masalah di CD-1, spesifikasi di CD-2, dan misi terbang.

- **Bagian A**: prompt siap pakai untuk Baseh, 120 detik. Jalankan di Claude Code dari folder proyek ini.
- **Bagian B**: templat umum untuk tempat lain.

Sumber isi: CD-1 (berkas 20 November 2026), CD-2 (berkas 17 November 2026), dan `data/lapangan/`. CD-3.1 belum masuk; tempatnya sudah disediakan di dalam prompt.

## A. Prompt versi Baseh

```text
Buat film penjelasan 3D berdurasi 120 detik tentang capstone "Sistem Pemetaan
Sebaran Pohon Durian Berbasis Drone Survey dan Computer Vision" di Desa Baseh.
Seluruh gambar dibuat dari kode three.js dan data peta asli. Teks layar dan narasi
berbahasa Indonesia, bisa diikuti orang yang belum membaca dokumennya.
Hasil akhir: MP4 1920x1080, 30 fps, H.264, dengan audio stereo.

ALUR
Masalah -> batasan -> misi terbang -> pengolahan data -> target -> status sekarang.
Semuanya disampaikan sambil terbang di atas Desa Baseh, tanpa slide.
Penutupnya jujur: jumlah pohon durian belum ada, lalu drone lepas landas.

DATA (baca dari repo, jangan mengarang)
- Batas desa: data/lapangan/batas_desa_baseh.kml
- Elevasi: data/lapangan/blok/dem_srtm_baseh.tif (SRTM 30 m, 76x396 piksel).
  Baca dengan Pillow, karena rasterio diblokir Application Control di laptop ini.
- 22 blok: data/lapangan/blok/blok_01.kml sampai blok_22.kml.
  Untuk Blok 05-10 pakai blok_05_hutan.kml sampai blok_10_hutan.kml.
- Jalur terbang: KMZ di data/lapangan/misi/. Untuk Blok 05-10 pakai KMZ di
  data/lapangan/misi_blok05_10_tanpa_sawah/.
- Catatan mitra: data/lapangan/catatan_lapangan.md
- Bangunan, jalan, sungai, dan hutan: OpenStreetMap lewat Overpass API, kotak
  -7.3745,109.176,-7.258,109.196. Unduh sekali, simpan sebagai JSON lokal.
- Rujukan tampilan vegetasi: beberapa frame dari
  data/raw/20261107/rekaman_avata_crop.mp4 (sawah berteras, kelapa, hutan campuran).
  Hanya rujukan, jangan ditampilkan di film.

ANGKA YANG BOLEH TAMPIL
CD-1  8.789 kuintal durian, Kecamatan Kedungbanteng, 2024 (tulis "Sumber: BPS")
CD-1  desa memanjang sekitar 12 km, 246 sampai 2.193 mdpl
CD-1  sekitar 458 ha berada di bawah 800 mdpl
CD-2  rencana awal 19 pita terbang (P01 sampai P19)
CD-2  terbang satu ketinggian per pita: 157-231 m di atas lembah. Batas: 120 m
CD-2  tumpang tindih foto 80% depan, 70% samping; GSD sekitar 3 cm per piksel
CD-2  TARGET S-05: ketelitian horizontal CE90 maksimal 1,0 m
CD-2  TARGET S-07: presisi dan recall minimal 0,90
CD-2  TARGET S-08: galat jumlah pohon per kebun maksimal 10%
Misi  22 blok, sekitar 90 m di atas tanah
Misi  6.272 foto dan 126 km lintasan. Hitung ulang dari ringkasan_misi.csv
      dengan Blok 05-10 versi tanpa sawah. Beri label RENCANA.
Koordinat dan elevasi di HUD dihitung langsung dari posisi kamera di DEM.

ATURAN ISI
- Setiap angka target harus disertai kata TARGET. Jangan terbaca sebagai hasil.
- Jangan menampilkan jumlah pohon, akurasi, atau skor deteksi di adegan mana pun.
- Letak pohon di film hanya ilustrasi. Tulis "VEGETASI: ILUSTRASI" di HUD selama
  pohon terlihat.
- Istilah orthomosaic, CHM, presisi, dan recall diberi arti singkat di layar saat
  pertama muncul, paling banyak 8 kata.
- Jangan menampilkan kontak, NIM, nama pemilik kebun, atau hasil kelompok lain.

DUNIA 3D
- Terrain dari DEM, diperhalus dengan interpolasi bikubik, skala vertikal 1:1.
  DEM hanya selebar 2,5 km, jadi tutup tepinya dengan kabut dan punggung bukit
  jauh. Tepi terrain tidak boleh terlihat.
- Bangunan: ekstrusi tapak OSM setinggi 3-4 m, atap pelana genting merah kusam.
- Pohon: InstancedMesh, minimal 4 bentuk (tajuk lebar, tajuk kerucut, kelapa,
  pisang). Rapat di area hutan, jarang di dekat rumah.
- Sawah berteras di sisi barat Blok 05-10, airnya memantulkan langit.
- Sungai Logawa dari data OSM.
- Suasana: subuh berkabut, lalu matahari terbit menjelang akhir. Palet hijau tua,
  biru kabut, dan aksen kuning durian #E8B923. Tanpa hujan dan tanpa neon.
- Pasca-proses: motion blur saat kamera cepat, bloom tipis, vignette, grain halus.

HUD (font monospace, tipis, di keempat sudut)
- Kiri atas: judul bab dan nama lokasi
- Kanan atas: lintang, bujur, elevasi mdpl
- Kiri bawah: daftar MASALAH, BATASAN, MISI, OLAH DATA, TARGET, STATUS.
  Bab yang sedang berjalan menyala kuning.
- Kanan bawah: satu angka yang sesuai adegan beserta sumbernya (CD-1, CD-2, MISI)
- Tengah bawah: subtitle yang diketik per kata mengikuti suara, kata kunci kuning

ADEGAN DAN NARASI
BAB 1. MASALAH
0-8     Kabut putih tersibak. Kamera melesat dari selatan mengikuti Sungai Logawa.
        Teks kecil: "Dibangun dari kode dan data peta asli".
        N: "Ini Desa Baseh, di lereng selatan Gunung Slamet."
8-16    Melintas rendah di atas atap rumah dan kebun. Angka 8.789 kuintal muncul.
        N: "Tahun 2024, kecamatannya menghasilkan 8.789 kuintal durian."
16-25   Masuk ke sela tajuk. Penanda pohon berkedip, lalu padam satu per satu.
        N: "Tapi berapa pohonnya, dan di mana letaknya? Data itu belum kami temukan."

BAB 2. BATASAN
25-35   Naik tinggi. Seluruh desa terlihat memanjang 12 km ke arah gunung.
        N: "Menghitung satu per satu di lereng seperti ini lama, dan mudah terlewat.
        Jadi kami memetakannya dengan drone."
35-42   Garis 800 mdpl menyala. Hutan di atasnya meredup.
        N: "Hanya di bawah 800 meter, di kebun yang ditunjuk mitra."

BAB 3. MISI
42-49   Sembilan belas pita tergambar dari selatan ke utara.
        N: "Di rencana awal, ada sembilan belas pita terbang."
49-60   Potongan melintang lereng. Garis terbang mendatar, jarak ke lembah memanjang
        sampai 231 m dan melewati garis merah 120 m.
        N: "Masalahnya, lereng ini terus naik. Di satu ketinggian, drone bisa berada
        231 meter di atas lembah. Batasnya 120."
60-70   Garis terbang melentur mengikuti lereng. Pita berubah menjadi 22 blok.
        N: "Sekarang ada dua puluh dua blok. Drone mengikuti kontur, sekitar sembilan
        puluh meter di atas tanah."
70-80   Blok 05-10: sawah meredup, hutan menyala. Kamera melintas ke Blok 15.
        N: "Atas saran mitra, sawah dilewati. Blok lima belas bisa dijangkau,
        tapi duriannya jarang."

BAB 4. OLAH DATA
80-87   Kamera mengikuti drone di jalur zig-zag asli Blok 07. Tapak foto jatuh ke
        tanah dan saling menumpuk. Angka: 6.272 FOTO (RENCANA).
        N: "Foto yang saling menumpuk disatukan menjadi satu peta."
87-94   Hutan pecah menjadi titik-titik 3D, lalu diwarnai menurut tinggi tajuk.
        N: "Tinggi tajuk memisahkan pohon yang berdempetan."
94-101  Kotak muncul di tajuk: "durian" kuning, "pohon_lain" abu-abu. HUD: SIMULASI.
        Kotak menyusut menjadi titik koordinat.
        N: "YOLO11 mengenali duriannya. Satu pohon, satu titik di peta."

BAB 5. TARGET
101-111 Tiga batang target berdiri di atas lereng: S-07, S-08, S-05.
        N: "Target kami: presisi dan recall 90 persen, dengan selisih hitungan paling
        banyak 10 persen. Pembandingnya hitungan langsung di kebun."

BAB 6. STATUS
111-115 Penghitung POHON DURIAN berputar cepat, berhenti di "---". Musik putus.
        N: "Jumlah duriannya belum ada."
115-120 Kamera mundur sampai terlihat drone kecil di tepi jalan, di titik lepas landas
        Blok 05 (-7.363653, 109.182286). Baling-baling berputar, drone naik ke cahaya
        pagi. Kartu penutup:
        "Pemetaan Sebaran Pohon Durian Desa Baseh"
        "Farrel Erza Farandi, Ahmad Ghazali El-Faruqi Hsb, Fransisco Sitepu"
        "S1 Teknik Komputer, Universitas Telkom"
        "Mitra: Pemerintah Desa Baseh dan Kelompok Tani Sri Rahayu"
        "Data peta © kontributor OpenStreetMap | Elevasi: SRTM"
        N: "Sekarang giliran drone-nya."

Transisi antaradegan harus berupa satu gerak kamera yang menyambung.
Percepat kamera dan motion blur di titik sambungan.
Waktu di atas adalah rencana. Kunci waktunya setelah narasi jadi.

TAMBAHAN DARI CD-3.1
[belum ada. Bila bagian ini masih kosong, jangan membahas alternatif solusi, alasan
pemilihan solusi, atau hasil pengujian. Beri tahu saya bahwa bagian ini kosong.]

SUARA
- Buat narasi lebih dulu, ambil waktu tiap kata, baru kunci waktu adegan.
- Pakai ElevenLabs bila ELEVENLABS_API_KEY tersedia di environment. Bila tidak,
  pakai edge-tts suara id-ID-ArdiNeural. Nada tenang, tidak seperti iklan.
- "Baseh", "YOLO11", dan "recall" harus terucap benar. Perdengarkan contohnya dulu.
- Efek suara: angin, dengung drone, bunyi pindai, serangga hutan. Musik pelan yang
  berhenti total saat penghitung menampilkan "---". Semuanya bebas lisensi atau
  buatan kode.

TEKNIS
- Kerjakan di video/baseh_3d/. Simpan hasil render di outputs/video/.
- Animasi harus deterministik: fungsi renderAt(t) tanpa jam sistem dan tanpa
  Math.random tak ber-seed, supaya setiap frame bisa diulang.
- Render frame demi frame lewat Chrome headless, gabungkan dengan ffmpeg.
- GPU: RTX 4050 6 GB. Jaga jumlah draw call dengan instancing dan LOD.

URUTAN KERJA (berhenti dan minta persetujuan saya di tanda [CEK])
1. Siapkan data. Cetak tabel semua angka yang akan tampil beserta sumbernya. [CEK]
2. Terrain, bangunan, jalan, sungai. Kirim 3 gambar diam. [CEK]
3. Narasi dan waktu tiap kata. Kirim audionya. [CEK]
4. Semua adegan dalam kualitas rendah 960x540. Kirim lembar 36 frame. [CEK]
5. Render akhir, lalu periksa sendiri: durasi, sinkron suara, teks terpotong,
   tepi terrain terlihat, objek menembus tanah, target tanpa kata TARGET, dan angka
   yang tidak ada di daftar. Perbaiki dulu sebelum menyerahkan MP4.
```

## B. Templat umum

Ganti semua isi dalam kurung siku.

```text
Buat film pendek 3D [62] detik tentang [tempat], seluruhnya dari kode three.js dan
data OpenStreetMap asli. Hasil: MP4 [1920x1080], 30 fps. Bahasa: [Indonesia].

Cerita: penonton mengira [dugaan awal]. Di akhir terungkap [kejutan].
Rute kamera: [lokasi 1] -> [lokasi 2] -> [lokasi 3] -> [lokasi 4], menyambung
sebagai satu penerbangan.
Tiap lokasi punya cara pindai sendiri: [gelombang radar / peta panas / wireframe /
lampu padam].

Suasana: [waktu, cuaca, tiga warna].
HUD: nama lokasi, koordinat asli, daftar lokasi dengan status, satu penghitung,
subtitle per kata yang sinkron dengan suara.
Narasi: paling banyak [75] kata, kalimat pendek. Suara: [ElevenLabs / edge-tts].

Angka di layar hanya boleh berasal dari data yang benar-benar dimuat. Objek yang
tidak ada di data diberi label ilustrasi. Cantumkan "© kontributor OpenStreetMap".

Teknis: renderAt(t) deterministik, Chrome headless per frame, gabung dengan ffmpeg.
Urutan: data -> 3 gambar diam -> narasi -> pratinjau 540p -> render akhir.
Minta persetujuan saya di tiap tahap. Periksa lembar frame sebelum render akhir.
```
