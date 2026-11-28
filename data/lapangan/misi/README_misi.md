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

Jika letak waypoint pertama lebih jauh daripada waypoint terakhir dari titik lepas landas, urutan jalurnya dibalik.

Peta semua titik ada di `titik_lepas_landas.kml` (buka di Google Earth). Tabel lengkapnya ada di `titik_lepas_landas.csv`.

| Blok | Titik lepas landas (lat, lon) | Tanah | Jalan | Tinggi waypoint dari titik lepas landas | **Max Altitude DJI Fly** | Waypoint terjauh | Foto | Durasi (AerialNav) |
|---|---|---|---|---|---|---|---|---|
| 01 | [−7.373917, 109.182790](https://www.google.com/maps?q=-7.373917,109.182790) | 236 mdpl | residential | 90–220 m | **240 m** | 924 m ⚠ | 289 | 15 mnt 46 dtk |
| 02 | [−7.366527, 109.181841](https://www.google.com/maps?q=-7.366527,109.181841) | 283 mdpl | unclassified | 53–182 m | **200 m** | 1.001 m ⚠ | 361 | 18 mnt 15 dtk ⚠ |
| 03 | [−7.366527, 109.181841](https://www.google.com/maps?q=-7.366527,109.181841) (sama dengan 02) | 283 mdpl | unclassified | 55–179 m | **190 m** | 914 m ⚠ | 330 | 16 mnt 44 dtk |
| 04 | [−7.363668, 109.184636](https://www.google.com/maps?q=-7.363668,109.184636) | 329 mdpl | tertiary | 21–116 m | **130 m** | 642 m | 319 | 16 mnt 20 dtk |
| 05 | [−7.362967, 109.183353](https://www.google.com/maps?q=-7.362967,109.183353) | 337 mdpl | tertiary | 23–102 m | **120 m** | 557 m | 328 | 16 mnt 40 dtk |
| 06 | [−7.362772, 109.182785](https://www.google.com/maps?q=-7.362772,109.182785) | 332 mdpl | tertiary | 42–134 m | **150 m** | 560 m | 305 | 15 mnt 29 dtk |
| 07 | [−7.360340, 109.184154](https://www.google.com/maps?q=-7.360340,109.184154) | 368 mdpl | tertiary | 20–124 m | **140 m** | 765 m | 334 | 16 mnt 53 dtk |
| 08 | [−7.359841, 109.183928](https://www.google.com/maps?q=-7.359841,109.183928) | 379 mdpl | tertiary | 21–144 m | **160 m** | 781 m | 352 | 17 mnt 45 dtk |
| 09 | [−7.358110, 109.182940](https://www.google.com/maps?q=-7.358110,109.182940) | 406 mdpl | residential | 21–121 m | **140 m** | 654 m | 351 | 17 mnt 41 dtk |
| 10 | [−7.356303, 109.183212](https://www.google.com/maps?q=-7.356303,109.183212) | 420 mdpl | tertiary | 21–130 m | **140 m** | 658 m | 320 | 16 mnt 31 dtk |
| 11 | [−7.351537, 109.184708](https://www.google.com/maps?q=-7.351537,109.184708) | 426 mdpl | residential | 28–129 m | **140 m** | 455 m | 294 | 15 mnt 17 dtk |
| 12 | [−7.350142, 109.185687](https://www.google.com/maps?q=-7.350142,109.185687) | 433 mdpl | tertiary | 26–160 m | **170 m** | 414 m | 274 | 14 mnt 40 dtk |
| 13 | [−7.347818, 109.186766](https://www.google.com/maps?q=-7.347818,109.186766) | 453 mdpl | tertiary | 34–153 m | **170 m** | 471 m | 274 | 14 mnt 40 dtk |
| 14 | [−7.345178, 109.187846](https://www.google.com/maps?q=-7.345178,109.187846) | 465 mdpl | service | 37–167 m | **180 m** | 697 m | 281 | 15 mnt 5 dtk |
| 15 | [−7.341364, 109.185678](https://www.google.com/maps?q=-7.341364,109.185678) | 511 mdpl | tertiary | 21–158 m | **170 m** | 504 m | 335 | 17 mnt 19 dtk |
| 16 | [−7.337949, 109.185315](https://www.google.com/maps?q=-7.337949,109.185315) | 552 mdpl | tertiary | 21–173 m | **190 m** | 562 m | 296 | 15 mnt 45 dtk |
| 17 | [−7.337146, 109.186386](https://www.google.com/maps?q=-7.337146,109.186386) | 568 mdpl | residential | 20–181 m | **200 m** | 458 m | 289 | 15 mnt 1 dtk |
| 18 | [−7.336149, 109.185509](https://www.google.com/maps?q=-7.336149,109.185509) | 582 mdpl | tertiary | 20–177 m | **190 m** | 557 m | 321 | 16 mnt 36 dtk |
| 19 | [−7.333639, 109.185037](https://www.google.com/maps?q=-7.333639,109.185037) | 617 mdpl | residential | 25–175 m | **190 m** | 525 m | 278 | 15 mnt 3 dtk |
| 20 | [−7.333183, 109.184453](https://www.google.com/maps?q=-7.333183,109.184453) | 606 mdpl | residential | 66–196 m | **210 m** | 711 m | 290 | 15 mnt 33 dtk |
| 21 | [−7.332034, 109.186561](https://www.google.com/maps?q=-7.332034,109.186561) | 660 mdpl | tertiary | 41–202 m | **220 m** | 935 m ⚠ | 309 | 15 mnt 59 dtk |
| 22 | [−7.329669, 109.191573](https://www.google.com/maps?q=-7.329669,109.191573) | 706 mdpl | jalan setapak | 33–214 m | **230 m** | 1.433 m ⚠ | 331 | 19 mnt 0 dtk ⚠ |

Catatan tabel:

- **"Tinggi waypoint"** adalah angka yang dibaca DJI Fly, yaitu tinggi relatif terhadap titik lepas landas. Terhadap tanah di bawah drone, tingginya tetap ±90 m di semua waypoint.
- **Max Altitude** = waypoint tertinggi + 10 m cadangan, dibulatkan ke atas.
- **Titik bersama.** Blok 02 dan 03 memakai titik yang sama. Titik Blok 05 dan 06 hanya berjarak ±60 m, begitu juga Blok 07 dan 08.
- **Blok 22:**
  - Satu-satunya jalan yang memenuhi syarat tinggi adalah jalan setapak.
  - Waypoint terjauh berjarak 1,4 km.
  - KML blok ini berisi 4 poligon. AerialNav kemungkinan hanya mengimpor poligon terbesar (23,05 dari 25,6 ha).
  - Pertimbangkan membagi blok ini menjadi dua misi.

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
