# Prompt video 3D Desa Baseh

Acuan: reel "Jakarta, rebuilt in code" dari zaldintech (62 detik, 16:9, three.js + OpenStreetMap + ElevenLabs). Yang ditiru tekniknya. Cerita dan suasananya dibuat berbeda.

- **Bagian A**: prompt siap pakai untuk Baseh. Jalankan di Claude Code dari folder proyek ini.
- **Bagian B**: templat umum untuk tempat lain.

## A. Prompt versi Baseh

```text
Buat film pendek 3D berdurasi 62 detik tentang Desa Baseh, seluruhnya dari kode
three.js dan data peta asli. Teks layar dan narasi berbahasa Indonesia.
Hasil akhir: MP4 1920x1080, 30 fps, H.264, dengan audio stereo.

CERITA
Penonton mengira sedang melihat drone mencari pohon durian. Di akhir terungkap
bahwa semua yang mereka lihat baru rencana terbang, lalu drone aslinya lepas landas.

DATA (baca dari repo, jangan mengarang)
- Batas desa: data/lapangan/batas_desa_baseh.kml
- Elevasi: data/lapangan/blok/dem_srtm_baseh.tif (SRTM 30 m, 76x396 piksel).
  Baca dengan Pillow, karena rasterio diblokir Application Control di laptop ini.
- 22 blok: data/lapangan/blok/blok_01.kml sampai blok_22.kml.
  Untuk Blok 05-10 pakai blok_05_hutan.kml sampai blok_10_hutan.kml.
- Jalur terbang: KMZ di data/lapangan/misi/. Untuk Blok 05-10 pakai KMZ di
  data/lapangan/misi_blok05_10_tanpa_sawah/.
- Bangunan, jalan, sungai, dan hutan: OpenStreetMap lewat Overpass API, kotak
  -7.3745,109.176,-7.258,109.196. Unduh sekali, simpan sebagai JSON lokal.
- Rujukan tampilan vegetasi: ambil beberapa frame dari
  data/raw/20261107/rekaman_avata_crop.mp4 (sawah berteras, kelapa, hutan campuran).
  Rekaman ini hanya rujukan, jangan ditampilkan di film.

ANGKA YANG BOLEH TAMPIL (hitung ulang dari data sebelum dipakai)
- 1.042 bangunan OSM di dalam batas desa
- 22 blok, 90 m di atas tanah
- 6.272 foto dan 126 km lintasan. Beri label RENCANA.
- Koordinat dan elevasi kamera, dihitung langsung dari posisi kamera di DEM
Jumlah pohon durian BELUM ADA. Jangan menampilkan angka jumlah pohon, akurasi,
atau tingkat keyakinan di adegan mana pun.
Letak pohon di film hanya ilustrasi. Tulis "VEGETASI: ILUSTRASI" di HUD selama
pohon terlihat.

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
- Kiri atas: nama lokasi dan status
- Kanan atas: T+detik, lintang, bujur, elevasi mdpl
- Kiri bawah: daftar BLOK 05-10, BLOK 15, TAJUK, DURIAN dengan status
  TUNGGU / PINDAI / SELESAI
- Kanan bawah: satu penghitung yang sesuai adegan
- Tengah bawah: subtitle yang diketik per kata mengikuti suara, kata kunci kuning

ADEGAN DAN NARASI
 0-3   Kabut putih. Teks "Claude + three.js + OpenStreetMap". Kabut tersibak.
 3-8   Kamera melesat dari selatan mengikuti Sungai Logawa, lereng menanjak ke utara.
       "Ini Desa Baseh. Dibangun ulang dengan kode."
 8-13  Menukik ke atap rumah, lalu masuk ke sela tajuk hutan.
       "Di antara pohon-pohon ini ada durian. Berapa jumlahnya?"
13-20  Naik tinggi. Garis 22 blok menyala berurutan dari selatan ke utara.
       "Kami membagi wilayahnya jadi dua puluh dua blok."
20-28  Blok 05-10. Sawah meredup, hutan menyala. Kamera lalu melintas cepat ke Blok 15.
       "Sawah dilewati. Hutan dipindai."
28-36  Kamera mengikuti drone di jalur zig-zag asli Blok 07. Tapak foto jatuh ke tanah
       satu per satu. Penghitung: FOTO (RENCANA), berhenti di 6.272.
       "Sembilan puluh meter di atas tanah. Rencananya, enam ribu foto lebih."
36-44  Hutan pecah menjadi titik-titik 3D, lalu diwarnai menurut tinggi tajuk.
       "Tinggi tajuk memisahkan pohon satu per satu."
44-50  Kotak deteksi muncul di tajuk: "durian" kuning, "pohon_lain" abu-abu.
       HUD: SIMULASI. Tanpa skor.
       "YOLO mencari mana yang durian."
50-55  Penghitung POHON DURIAN berputar cepat, lalu berhenti di "---". Musik putus.
       "Angkanya belum ada."
55-59  Dunia luruh menjadi garis rencana terbang. Kamera mundur sampai terlihat drone
       kecil di tepi jalan, di titik lepas landas Blok 05 (-7.363653, 109.182286).
       "Semua ini baru rencana terbang."
59-62  Baling-baling berputar, drone naik ke cahaya pagi. Kartu penutup:
       "Pemetaan Pohon Durian Desa Baseh"
       "Data peta © kontributor OpenStreetMap | Elevasi: SRTM"
       "Sekarang giliran drone-nya."

Transisi antaradegan harus berupa satu gerak kamera yang menyambung.
Percepat kamera dan motion blur di titik sambungan.

SUARA
- Buat narasi lebih dulu, ambil waktu tiap kata, baru kunci waktu adegan.
- Pakai ElevenLabs bila ELEVENLABS_API_KEY tersedia di environment. Bila tidak,
  pakai edge-tts suara id-ID-ArdiNeural. Nada tenang, tidak seperti iklan.
- "Baseh" dan "YOLO" harus terucap benar. Perdengarkan contohnya kepada saya dulu.
- Efek suara: angin, dengung drone, bunyi pindai, serangga hutan. Musik tegang
  pelan yang berhenti total di detik 50-55. Semuanya bebas lisensi atau buatan kode.

TEKNIS
- Kerjakan di video/baseh_3d/. Simpan hasil render di outputs/video/.
- Animasi harus deterministik: fungsi renderAt(t) tanpa jam sistem dan tanpa
  Math.random tak ber-seed, supaya setiap frame bisa diulang.
- Render frame demi frame lewat Chrome headless, gabungkan dengan ffmpeg.
- GPU: RTX 4050 6 GB. Jaga jumlah draw call dengan instancing dan LOD.

URUTAN KERJA (berhenti dan minta persetujuan saya di tanda [CEK])
1. Siapkan data dan cetak semua angka yang akan tampil.
2. Terrain, bangunan, jalan, sungai. Kirim 3 gambar diam. [CEK]
3. Narasi dan waktu tiap kata. Kirim audionya. [CEK]
4. Semua adegan dalam kualitas rendah 960x540. Kirim lembar 24 frame. [CEK]
5. Render akhir, lalu periksa sendiri: durasi, sinkron suara, teks terpotong,
   tepi terrain terlihat, objek menembus tanah, dan angka yang tidak ada di daftar.
   Perbaiki dulu sebelum menyerahkan MP4.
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
