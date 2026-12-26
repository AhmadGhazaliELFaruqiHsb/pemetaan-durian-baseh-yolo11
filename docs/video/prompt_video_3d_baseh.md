# Prompt video 3D Desa Baseh

Acuan: reel "Jakarta, rebuilt in code" dari zaldintech (62 detik, 16:9, three.js + OpenStreetMap + ElevenLabs). Yang ditiru tekniknya. Isi videonya menjelaskan capstone ini: masalah di CD-1, spesifikasi di CD-2, pemilihan solusi dan uji coba di CD-3, serta misi terbang.

- **Bagian A**: prompt siap pakai untuk Baseh, 150 detik. Jalankan di Claude Code dari folder proyek ini.
- **Bagian B**: templat umum untuk tempat lain.

Sumber isi: CD-1 (berkas 20 November 2026), CD-2 (berkas 17 November 2026), CD-3 revisi 5 (8 Desember 2026), `data/lapangan/`, dan EXIF foto uji coba 29 November 2026.

## A. Prompt versi Baseh

```text
Buat film penjelasan 3D berdurasi 150 detik tentang capstone "Sistem Pemetaan
Sebaran Pohon Durian Berbasis Drone Survey dan Computer Vision" di Desa Baseh.
Gambarnya dibuat dari kode three.js, data peta asli, dan foto drone asli Blok 5.
Teks layar dan narasi berbahasa Indonesia, bisa diikuti orang yang belum membaca
dokumennya. Hasil akhir: MP4 1920x1080, 30 fps, H.264, dengan audio stereo.

ALUR
Masalah -> tiga pilihan solusi -> uji coba -> pengolahan data -> target -> status.
Semuanya disampaikan sambil terbang di atas Desa Baseh, tanpa slide.
Penutupnya jujur: jumlah pohon durian belum ada, dan penerbangan masih berlanjut.

DATA (jangan mengarang)
- Batas desa: data/lapangan/batas_desa_baseh.kml
- Elevasi: data/lapangan/blok/dem_srtm_baseh.tif (SRTM 30 m, 76x396 piksel).
  Baca dengan Pillow, karena rasterio diblokir Application Control di laptop ini.
- 22 blok: data/lapangan/blok/blok_01.kml sampai blok_22.kml.
  Untuk Blok 05-10 pakai blok_05_hutan.kml sampai blok_10_hutan.kml.
- Jalur rencana Blok 05-10: KMZ di data/lapangan/misi_blok05_10_tanpa_sawah/.
- Foto uji coba 29 November 2026: D:/Indramayu/Hasill pemetaam foto/, semua
  DJI_20261129*_D.JPG di subfolder poINT 13 dan Point 14. Ada 208 berkas dengan 206
  nama unik. Hanya baca, jangan memindah atau mengubah berkasnya. Ambil posisi dan
  waktunya dari EXIF.
- Bangunan, jalan, sungai, dan hutan: OpenStreetMap lewat Overpass API, kotak
  -7.3745,109.176,-7.258,109.196. Unduh sekali, simpan sebagai JSON lokal.
- Rujukan tampilan vegetasi: foto uji coba di atas dan beberapa frame dari
  data/raw/20261107/rekaman_avata_crop.mp4.

ANGKA YANG BOLEH TAMPIL
CD-1  8.789 kuintal durian, Kecamatan Kedungbanteng, 2025 (tulis "Sumber: BPS")
CD-1  desa memanjang sekitar 12 km, 246 sampai 2.193 mdpl
CD-3  Alternatif 1, satu ketinggian: 80-194 m di atas tanah pada Blok 5-10
      (SIMULASI), melewati batas 120 m di lima dari enam blok
CD-3  Alternatif 2, mengikuti lereng: sekitar 90 m di atas tanah (RANCANGAN)
CD-3  skor akhir: Alternatif 1 = 65, Alternatif 2 = 86, Alternatif 3 = 61
CD-3  uji coba 29 November 2026: 206 foto
CD-3  jarak antarfoto 19 m menjadi 14 m (RANCANGAN)
CD-3  Blok 6-10: sekitar 1.700 foto (RENCANA)
CD-2  TARGET S-05: ketelitian horizontal CE90 maksimal 1,0 m
CD-2  TARGET S-07: presisi dan recall minimal 0,90
CD-2  TARGET S-08: galat jumlah pohon per kebun maksimal 10%
Koordinat dan elevasi di HUD dihitung langsung dari posisi kamera di DEM.

ATURAN ISI
- Angka target disertai kata TARGET, angka rancangan disertai kata RENCANA atau
  RANCANGAN. Jangan terbaca sebagai hasil.
- Terbang mengikuti lereng BELUM pernah dilakukan. Beri label "BELUM DITERBANGKAN".
- Untuk uji coba, gambar hanya titik foto yang ada di EXIF. Titik itu berada di
  jalur 5-1, 5-2, dan 5-3. Jangan menulis atau menggambarkan bahwa seluruh Blok 5
  atau enam jalurnya sudah selesai.
- Orthomosaic, CHM, dan deteksi belum ada hasilnya. Adegannya diberi label SIMULASI.
- Jangan menampilkan jumlah pohon, akurasi, atau skor deteksi di adegan mana pun.
- Letak pohon 3D hanya ilustrasi. Tulis "VEGETASI: ILUSTRASI" di HUD selama terlihat.
- Istilah orthomosaic, CHM, presisi, dan recall diberi arti singkat di layar saat
  pertama muncul, paling banyak 8 kata.
- Foto asli memperlihatkan rumah warga. Tampilkan paling besar 512 piksel per foto,
  dan jangan menyorot satu rumah, orang, atau pelat kendaraan.
- Jangan menampilkan kontak, NIM, anggaran, nama pemilik kebun, atau hasil kelompok lain.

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
  biru kabut, dan aksen kuning durian #E8B923. Tanpa neon.
- Pasca-proses: motion blur saat kamera cepat, bloom tipis, vignette, grain halus.

HUD (font monospace, tipis, di keempat sudut)
- Kiri atas: judul bab dan nama lokasi
- Kanan atas: lintang, bujur, elevasi mdpl
- Kiri bawah: daftar MASALAH, PILIHAN, UJI COBA, OLAH DATA, TARGET, STATUS.
  Bab yang sedang berjalan menyala kuning.
- Kanan bawah: satu angka yang sesuai adegan beserta sumbernya (CD-1, CD-2, CD-3)
- Tengah bawah: subtitle yang diketik per kata mengikuti suara, kata kunci kuning

ADEGAN DAN NARASI
BAB 1. MASALAH
0-7     Kabut putih tersibak. Kamera melesat dari selatan mengikuti Sungai Logawa.
        Teks kecil: "Dibangun dari kode dan data peta asli".
        N: "Ini Desa Baseh, di lereng selatan Gunung Slamet."
7-14    Melintas rendah di atas atap rumah dan kebun. Angka 8.789 kuintal muncul.
        N: "Tahun 2025, kecamatannya menghasilkan 8.789 kuintal durian."
14-22   Masuk ke sela tajuk. Penanda pohon berkedip, lalu padam satu per satu.
        N: "Tapi berapa pohonnya, dan di mana letaknya? Data itu belum kami temukan."
22-32   Naik tinggi. Seluruh desa terlihat memanjang ke arah gunung.
        N: "Menghitung satu per satu di lereng seperti ini lama, dan mudah terlewat.
        Jadi kami memetakannya dengan drone."

BAB 2. PILIHAN
32-36   Tiga garis cahaya muncul di atas lereng yang sama.
        N: "Ada tiga cara yang kami bandingkan."
36-48   Potongan melintang Blok 8. Garis pertama mendatar, jaraknya ke lembah
        memanjang sampai 194 m dan melewati garis merah 120 m.
        N: "Pertama, memotret dari satu ketinggian. Di Blok delapan, drone bisa berada
        194 meter di atas lembah. Batasnya 120."
48-55   Garis kedua melentur mengikuti lereng. Label: BELUM DITERBANGKAN.
        N: "Kedua, drone mengikuti lereng, sekitar 90 meter di atas tanah."
55-62   Garis ketiga menjadi pita video lebar. Pohon di bawahnya rata tanpa tinggi.
        N: "Ketiga, merekam video. Lebih cepat, tapi tinggi pohonnya tidak terukur."
62-69   Tiga batang skor naik dari tanah: 65, 86, 61. Batang kedua menyala kuning.
        N: "Dari tujuh kriteria, cara kedua unggul dengan skor 86 dari 100."

BAB 3. UJI COBA
69-79   Kamera turun ke Blok 5. Drone lepas landas dari -7.363945, 109.185348.
        N: "Awal November, drone-nya galat. Tanggal 29, kami akhirnya terbang di
        Blok lima."
79-87   Foto asli jatuh ke tanah satu per satu di posisi EXIF-nya, sesuai urutan
        waktu. Penghitung FOTO berhenti di 206.
        N: "Hasilnya 206 foto pertama dari udara Baseh."
87-96   Satu misi besar pecah menjadi satu misi per jalur.
        N: "Misi yang terlalu besar membuat remote-nya tersendat. Jadi, satu misi cukup
        satu jalur."
96-105  Awan menutup Blok 6-10. Garis jalurnya putus-putus, titik fotonya merapat.
        N: "Blok enam sampai sepuluh tertunda cuaca. Nanti fotonya kami rapatkan."

BAB 4. OLAH DATA (label SIMULASI)
105-112 Foto Blok 5 saling menumpuk dan menyatu menjadi satu permukaan.
        N: "Semua foto itu akan disatukan menjadi satu peta."
112-119 Permukaan pecah menjadi titik-titik 3D, diwarnai menurut tinggi tajuk.
        N: "Tinggi tajuk memisahkan pohon yang berdempetan."
119-126 Kotak muncul di tajuk: "durian" kuning, "pohon_lain" abu-abu. Kotak menyusut
        menjadi titik koordinat.
        N: "Lalu YOLO11 mengenali duriannya. Satu pohon, satu titik di peta."

BAB 5. TARGET
126-138 Tiga batang target berdiri di atas lereng: S-07, S-08, S-05.
        N: "Target kami: presisi dan recall 90 persen, dengan selisih hitungan paling
        banyak 10 persen. Pembandingnya hitungan langsung di kebun."

BAB 6. STATUS
138-143 Penghitung POHON DURIAN berputar cepat, berhenti di "---". Musik putus.
        N: "Jumlah duriannya belum ada."
143-150 Matahari terbit. Drone naik dari tepi jalan menuju Blok 6-10. Kartu penutup:
        "Pemetaan Sebaran Pohon Durian Desa Baseh"
        "Farrel Erza Farandi, Ahmad Ghazali El-Faruqi Hsb, Fransisco Sitepu"
        "S1 Teknik Komputer, Universitas Telkom"
        "Mitra: Pemerintah Desa Baseh dan Kelompok Tani Sri Rahayu"
        "Data peta © kontributor OpenStreetMap | Elevasi: SRTM"
        N: "Februari 2027, kami terbang lagi."

Transisi antaradegan harus berupa satu gerak kamera yang menyambung.
Percepat kamera dan motion blur di titik sambungan.
Waktu di atas adalah rencana. Kunci waktunya setelah narasi jadi.

SUARA
- Buat narasi lebih dulu, ambil waktu tiap kata, baru kunci waktu adegan.
- Pakai ElevenLabs bila ELEVENLABS_API_KEY tersedia di environment. Bila tidak,
  pakai edge-tts suara id-ID-ArdiNeural. Nada tenang, tidak seperti iklan.
- "Baseh", "YOLO11", dan "recall" harus terucap benar. Perdengarkan contohnya dulu.
- Efek suara: angin, dengung drone, bunyi rana, serangga hutan. Musik pelan yang
  berhenti total saat penghitung menampilkan "---". Semuanya bebas lisensi atau
  buatan kode.

TEKNIS
- Kerjakan di video/baseh_3d/. Simpan hasil render dan salinan kecil foto di
  outputs/video/, supaya tidak ikut masuk GitHub.
- Animasi harus deterministik: fungsi renderAt(t) tanpa jam sistem dan tanpa
  Math.random tak ber-seed, supaya setiap frame bisa diulang.
- Render frame demi frame lewat Chrome headless, gabungkan dengan ffmpeg.
- GPU: RTX 4050 6 GB. Jaga jumlah draw call dengan instancing dan LOD.

URUTAN KERJA (berhenti dan minta persetujuan saya di tanda [CEK])
1. Siapkan data. Cetak tabel semua angka yang akan tampil beserta sumbernya. [CEK]
2. Terrain, bangunan, jalan, sungai, titik foto. Kirim 3 gambar diam. [CEK]
3. Narasi dan waktu tiap kata. Kirim audionya. [CEK]
4. Semua adegan dalam kualitas rendah 960x540. Kirim lembar 36 frame. [CEK]
5. Render akhir, lalu periksa sendiri: durasi, sinkron suara, teks terpotong,
   tepi terrain terlihat, objek menembus tanah, label TARGET, RENCANA, dan SIMULASI
   yang hilang, serta angka yang tidak ada di daftar. Perbaiki dulu sebelum
   menyerahkan MP4.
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
