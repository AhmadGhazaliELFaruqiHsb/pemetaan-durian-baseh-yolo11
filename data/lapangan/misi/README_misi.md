# Misi Terbang Pemetaan Desa Baseh

Dibuat di AerialNav (akun PRO) dari blok hasil `scripts/rencana_blok.py`.

## Blok 01: `Baseh_Blok_1_-_Pemetaan_90_m.kmz`

| Parameter | Nilai |
|---|---|
| Drone | DJI Mini 4 Pro (droneEnumValue 68), sensor 12 MP |
| Area | Blok 01, ujung selatan Desa Baseh, 19,46 ha, tanah 231–361 mdpl (SRTM) |
| Tinggi | 90 m di atas tanah, **Terrain Following aktif** (SRTM 30 m) |
| GSD | 3,14 cm/piksel |
| Overlap | depan 80%, samping 70% |
| Jalur | timur–barat (sudut 0°), mode *Full* (foto di setiap waypoint) |
| Kecepatan | 7 m/s |
| Gimbal | −90° |
| Estimasi | 289 foto, 305 waypoint, ±15 menit 46 detik, 1 baterai |
| Sinyal hilang | **Continue** (melanjutkan misi) |
| Selesai | **RTH** |

Titik **Start** (waypoint pertama): **−7.371961, 109.182896**, di sudut barat daya blok, titik terendah dekat sungai.

## ⚠ Syarat keselamatan

1. **Lepas landas harus tepat di titik Start, atau di tempat yang ketinggian tanahnya sama.**
   - Ketinggian di file misi dihitung *relatif terhadap titik lepas landas* (`relativeToStartPoint`, 90–220 m). AerialNav mengasumsikan drone lepas landas di ketinggian titik Start (±231 mdpl).
   - Kalau lepas landas dari tempat yang **lebih rendah** daripada Start, jarak ke tanah berkurang sebesar selisihnya, dan drone **bisa menabrak lereng atau pohon**.
   - Kalau lepas landas dari tempat yang **lebih tinggi**, jarak ke tanah bertambah dan bisa melewati batas 120 m (PM 63/2021).
   - Cek ketinggian titik lepas landas dengan GPS HP. Kalau titik Start sulit dijangkau, buat ulang misi di AerialNav dengan titik Start yang dipindah ke tempat lepas landas sebenarnya.
2. **Naikkan batas ketinggian maksimum di DJI Fly** (*Safety → Max Altitude*) menjadi **minimal 230 m** sebelum misi dimulai.
   - Waypoint tertinggi berada 220 m di atas titik lepas landas, walaupun jarak ke tanahnya tetap ±90 m.
   - Kalau batasnya dibiarkan 120 m (bawaan), drone tertahan di 120 m sementara tanah terus naik, dan **bisa menabrak lereng**.
   - Cek juga zona GEO DJI di area Baseh.
3. **Signal Lost = Continue.** Kalau sinyal RC putus (terhalang bukit), drone tetap menyelesaikan jalur lalu RTH. Pastikan baterai cukup untuk satu misi penuh ditambah pulang: misi ±16 menit, batas aman ±18 menit.
4. **Data kontur SRTM (±30 m) tidak mencatat pohon, gedung, dan kabel listrik.** Jarak 90 m di atas tanah cukup untuk pohon durian (≤30 m), tapi tetap jaga drone dalam jarak pandang (VLOS) dan pantau di layar RC 2.
5. Setelah uji terbang dan DSM dari WebODM tersedia, misi bisa dibuat ulang memakai **Custom DEM (GeoTIFF)** di AerialNav supaya kontur yang dipakai lebih akurat.

## Belum diverifikasi

- Apakah DJI Fly di RC 2 menerima misi dengan **305 waypoint** (jumlah ini ditandai merah oleh AerialNav). Kalau ditolak, blok dibagi dua (`rencana_blok.py --luas-blok 9`) atau dibuat ulang.
- Blok ini disusun dari **batas desa, bukan lokasi kebun yang ditandai mitra**. Sesuaikan setelah mitra menandai kebun.
- Belum diuji terbang.
