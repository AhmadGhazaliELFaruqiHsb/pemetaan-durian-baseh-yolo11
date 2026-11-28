# Misi Terbang Pemetaan Desa Baseh (Blok 01–22)

Misi dibuat di AerialNav (akun PRO) dari blok hasil `scripts/rencana_blok.py` dan diekspor sebagai KMZ waypoint DJI. Setelah itu, **titik lepas landas tiap blok dipindah ke jalan terdekat yang bisa dijangkau**, dan ketinggian waypoint disesuaikan dengan `scripts/titik_lepas_landas.py`. Salinan file juga ada di `Downloads\Misi AerialNav Baseh\` di laptop Ahmad. File asli dari AerialNav tersimpan di subfolder `asli_AerialNav\`.

## Pengaturan yang sama untuk semua blok

| Parameter | Nilai |
|---|---|
| Drone | DJI Mini 4 Pro, sensor 12 MP |
| Tinggi | **±90 m di atas tanah**, Terrain Following aktif |
| Sumber kontur | Blok 01: SRTM Online. Blok 02–22: **DEM kustom** `data/lapangan/blok/dem_srtm_baseh.tif` (SRTM 30 m) |
| GSD | 3,14 cm/piksel |
| Overlap | depan 80%, samping 70% |
| Jalur | timur–barat (sudut 0°), foto di setiap waypoint |
| Kecepatan | 7 m/s |
| Gimbal | −90° |
| Sinyal hilang | **Continue** (misi dilanjutkan) |
| Selesai | **RTH** (pulang ke titik lepas landas) |

## Titik lepas landas per blok

**Lepas landas harus dari titik di tabel ini.** Ketinggian waypoint di KMZ dihitung relatif terhadap titik ini.

Cara memilih titik:

- Titik berada di jalan atau gang OpenStreetMap, dalam radius 150 m dari blok. Jika perlu, pencarian diperluas sampai 600 m.
- Semua waypoint harus tetap ≥ 20 m di atas titik lepas landas. Karena itu, jalan di punggung bukit yang lebih tinggi daripada dasar blok tidak dipilih.
- Dari titik yang memenuhi syarat, dipilih yang jarak ke waypoint terjauhnya paling pendek, supaya drone mudah tetap terlihat (VLOS).

Jalur zig-zag boleh dimulai dari salah satu dari 4 sudut blok (asli, dibalik, arah baris dibalik, atau keduanya). Dipilih sudut yang paling dekat ke titik lepas landas, dengan syarat jarak ke tanah di sepanjang lintasan tetap ≥ 60 m.

Peta semua titik ada di `titik_lepas_landas.kml` (buka di Google Earth). Tabel lengkapnya ada di `titik_lepas_landas.csv`.

| Blok | Titik lepas landas (klik = Google Maps) | Tanah | Ke titik awal mapping | Tinggi waypoint dari titik lepas landas | **Max Altitude DJI Fly** | Waypoint terjauh | Jalur |
|---|---|---|---|---|---|---|---|
| 01 ⛔ JANGAN DITERBANGKAN DULU | [-7.373917, 109.18279](https://www.google.com/maps?q=-7.373917,109.182790) | 236 mdpl | 217 m | 90–220 m | **240 m** | 924 m | asli |
| 02 | [-7.366527, 109.181841](https://www.google.com/maps?q=-7.366527,109.181841) | 283 mdpl | 249 m | 53–182 m | **200 m** | 1001 m | dibalik |
| 03 | [-7.366006, 109.179754](https://www.google.com/maps?q=-7.366006,109.179754) | 257 mdpl | 58 m | 81–205 m | **220 m** | 1150 m | dibalik |
| 04 | [-7.366, 109.179746](https://www.google.com/maps?q=-7.366000,109.179746) | 257 mdpl | 59 m | 93–188 m | **200 m** | 1039 m | asli |
| 05 | [-7.362625, 109.187388](https://www.google.com/maps?q=-7.362625,109.187388) | 324 mdpl | 62 m | 37–116 m | **130 m** | 1002 m | dibalik + arah baris dibalik |
| 06 | [-7.362625, 109.187388](https://www.google.com/maps?q=-7.362625,109.187388) | 324 mdpl | 61 m | 50–143 m | **160 m** | 1029 m | arah baris dibalik |
| 07 | [-7.361217, 109.186846](https://www.google.com/maps?q=-7.361217,109.186846) | 325 mdpl | 118 m | 63–167 m | **180 m** | 1077 m | arah baris dibalik |
| 08 | [-7.359551, 109.179686](https://www.google.com/maps?q=-7.359551,109.179686) | 336 mdpl | 286 m | 64–187 m | **200 m** | 929 m | asli |
| 09 | [-7.357417, 109.183657](https://www.google.com/maps?q=-7.357417,109.183657) | 408 mdpl | 454 m | 20–120 m | **140 m** | 689 m | arah baris dibalik |
| 10 | [-7.356303, 109.183212](https://www.google.com/maps?q=-7.356303,109.183212) | 420 mdpl | 440 m | 21–130 m | **140 m** | 658 m | dibalik |
| 11 | [-7.352705, 109.186219](https://www.google.com/maps?q=-7.352705,109.186219) | 434 mdpl | 231 m | 20–121 m | **140 m** | 590 m | arah baris dibalik |
| 12 | [-7.350441, 109.186314](https://www.google.com/maps?q=-7.350441,109.186314) | 435 mdpl | 121 m | 24–158 m | **170 m** | 491 m | asli |
| 13 | [-7.347818, 109.186766](https://www.google.com/maps?q=-7.347818,109.186766) | 453 mdpl | 127 m | 34–153 m | **170 m** | 471 m | asli |
| 14 | [-7.345178, 109.187846](https://www.google.com/maps?q=-7.345178,109.187846) | 465 mdpl | 64 m | 37–167 m | **180 m** | 697 m | asli |
| 15 | [-7.343764, 109.188956](https://www.google.com/maps?q=-7.343764,109.188956) | 504 mdpl | 151 m | 28–165 m | **180 m** | 905 m | arah baris dibalik |
| 16 | [-7.337784, 109.184606](https://www.google.com/maps?q=-7.337784,109.184606) | 537 mdpl | 14 m | 36–189 m | **200 m** | 639 m | dibalik |
| 17 | [-7.335656, 109.182812](https://www.google.com/maps?q=-7.335656,109.182812) | 511 mdpl | 15 m | 77–238 m | **250 m** | 851 m | dibalik + arah baris dibalik |
| 18 | [-7.335656, 109.182812](https://www.google.com/maps?q=-7.335656,109.182812) | 511 mdpl | 32 m | 92–249 m | **260 m** | 825 m | asli |
| 19 | [-7.333327, 109.184749](https://www.google.com/maps?q=-7.333327,109.184749) | 612 mdpl | 309 m | 30–180 m | **200 m** | 556 m | dibalik |
| 20 | [-7.332608, 109.186107](https://www.google.com/maps?q=-7.332608,109.186107) | 651 mdpl | 238 m | 20–151 m | **170 m** | 753 m | asli |
| 21 | [-7.331999, 109.186643](https://www.google.com/maps?q=-7.331999,109.186643) | 661 mdpl | 510 m | 40–201 m | **220 m** | 938 m | arah baris dibalik |
| 22 | [-7.329669, 109.191573](https://www.google.com/maps?q=-7.329669,109.191573) | 706 mdpl | 540 m | 33–214 m | **230 m** | 1433 m | arah baris dibalik |

Catatan tabel:

- **"Tinggi waypoint"** adalah angka yang dibaca DJI Fly, yaitu tinggi relatif terhadap titik lepas landas. Terhadap tanah di bawah drone, tingginya tetap ±90 m di semua waypoint.
- **Max Altitude** = waypoint tertinggi + 10 m cadangan, dibulatkan ke atas.
- **Titik bersama.** Blok 02 dan 03 memakai titik yang sama. Titik Blok 05 dan 06 hanya berjarak ±60 m, begitu juga Blok 07 dan 08.
- **Blok 22:**
  - Satu-satunya jalan yang memenuhi syarat tinggi adalah jalan setapak.
  - Waypoint terjauh berjarak 1,4 km.
  - KML blok ini berisi 4 poligon. AerialNav kemungkinan hanya mengimpor poligon terbesar (23,05 dari 25,6 ha).
  - Pertimbangkan membagi blok ini menjadi dua misi.

## ⛔ Blok 01: jangan diterbangkan dulu

Blok 01 dibuat dengan *SRTM Online*, sedangkan blok lain memakai DEM kustom. Ketinggiannya kasar: satu baris memakai satu nilai tinggi. Di lereng, drone hanya ±37 m di atas tanah. **Buat ulang Blok 01 di AerialNav dengan DEM kustom sebelum diterbangkan.**

## ⚠ Syarat keselamatan

1. **Lepas landas tepat di titik pada tabel.**
   - Ketinggian waypoint dihitung relatif terhadap titik lepas landas (`relativeToStartPoint`).
   - Lepas landas dari tempat yang **lebih rendah** membuat drone terbang lebih dekat ke tanah, dan **bisa menabrak lereng atau pohon**.
   - Lepas landas dari tempat yang **lebih tinggi** bisa membuat drone melewati 120 m di atas tanah.
   - Kalau titiknya tidak bisa dipakai (pagar, kabel listrik di atas, pohon tinggi), cari tempat terbuka di dekatnya yang **ketinggian tanahnya sama, toleransi ±5 m**.
   - Kalau tidak ada, jalankan ulang skrip dengan titik lain atau buat ulang misinya.
2. **Atur Max Altitude di DJI Fly (*Safety → Max Altitude*) sesuai tabel, sebelum setiap misi.**
   - Kalau batasnya terlalu rendah, drone tertahan di bawah waypoint padahal tanah terus naik, dan **bisa menabrak lereng**.
   - Cek juga zona GEO DJI.
3. **VLOS.**
   - Blok berbentuk pita sepanjang ±1–1,3 km, jadi jarak 500–1.000 m ke ujung blok tidak bisa dihindari.
   - Untuk blok bertanda ⚠, tempatkan seorang pengamat di ujung blok yang jauh. Pantau terus video dan sinyal di RC 2.
4. **Signal Lost = Continue.**
   - Kalau sinyal RC putus, drone tetap menyelesaikan jalur lalu kembali (RTH).
   - Pastikan baterai cukup untuk satu misi penuh ditambah perjalanan pulang.
   - **Blok 02 dan 22 lebih dari 18 menit.** Pakai baterai penuh dan pantau sisa baterai.
5. **Data kontur SRTM (±30 m) tidak mencatat pohon, gedung, dan kabel listrik.**
   - Ketinggian titik lepas landas juga diambil dari SRTM, sehingga bisa meleset beberapa meter dari kenyataan.
   - Di lapangan, bandingkan ketinggian titik lepas landas dengan tabel. Cara cepatnya: lihat elevasi lokasi itu di aplikasi peta di HP.
6. Setelah uji terbang dan DSM dari WebODM tersedia, misi bisa dibuat ulang memakai DSM itu sebagai **Custom DEM** di AerialNav supaya konturnya lebih akurat.

## Belum diverifikasi

- Apakah DJI Fly di RC 2 menerima misi dengan **292–373 waypoint** (AerialNav menandai jumlah ini merah).
  - **Uji impor satu misi di RC 2 sebelum hari-H.**
  - Cek juga bahwa titik pertama dan ketinggiannya tampil sesuai tabel.
- **Titik lepas landas dipilih dari data jalan OSM dan SRTM, belum dicek langsung di lokasi** (akses, tempat terbuka, kabel listrik). Konfirmasi dengan mitra atau lewat Google Maps Street View dan citra satelit.
- **Blok disusun dari batas desa, bukan dari lokasi kebun yang ditandai mitra.** Sesuaikan setelah mitra menandai kebun.
- Belum ada misi yang diuji terbang.
