# Misi Terbang Pemetaan Desa Baseh (Blok 01–05)

Misi dibuat di AerialNav (akun PRO) dari blok hasil `scripts/rencana_blok.py`, lalu diekspor sebagai KMZ waypoint DJI. Salinan file ada di `Downloads\Misi AerialNav Baseh\` pada laptop Ahmad.

## Pengaturan yang sama untuk semua blok

| Parameter | Nilai |
|---|---|
| Drone | DJI Mini 4 Pro, sensor 12 MP |
| Tinggi | **90 m di atas tanah**, **Terrain Following aktif** |
| Sumber kontur | Blok 01: SRTM Online. Blok 02–05: **DEM kustom** `data/lapangan/blok/dem_srtm_baseh.tif` (SRTM 30 m, karena layanan Open-Elevation membalas HTTP 429) |
| GSD | 3,14 cm/piksel |
| Overlap | depan 80%, samping 70% |
| Jalur | timur–barat (sudut 0°), mode *Full* (foto di setiap waypoint) |
| Kecepatan | 7 m/s |
| Gimbal | −90° |
| Sinyal hilang | **Continue** (melanjutkan misi) |
| Selesai | **RTH** |

## Ringkasan per blok

Hasil pemeriksaan `python scripts/cek_misi_kmz.py data/lapangan/misi/*.kmz` (tabel lengkap di `ringkasan_misi.csv`):

| File | Luas | Foto | Waypoint | Durasi (AerialNav) | Kontur tanah | Tinggi waypoint dari Start | **Max Altitude DJI Fly** | Titik Start (lat, lon) |
|---|---|---|---|---|---|---|---|---|
| `Baseh_Blok_01.kmz` | 19,46 ha | 289 | 305 | 15 mnt 46 dtk | 231–361 m | 90–220 m | **≥ 240 m** | −7.371961, 109.182896 |
| `Baseh_Blok_02.kmz` | 22,33 ha | 361 | 373 | 18 mnt 15 dtk ⚠ | 245–374 m | 88–217 m | **≥ 230 m** | −7.369369, 109.180584 |
| `Baseh_Blok_03.kmz` | 20,32 ha | 330 | 342 | 16 mnt 44 dtk | 246–371 m | 85–210 m | **≥ 220 m** | −7.367561, 109.179909 |
| `Baseh_Blok_04.kmz` | 19,41 ha | 319 | 331 | 16 mnt 20 dtk | 263–359 m | 90–185 m | **≥ 200 m** | −7.365748, 109.180213 |
| `Baseh_Blok_05.kmz` | 20,09 ha | 328 | 340 | 16 mnt 40 dtk | 270–349 m | 84–163 m | **≥ 180 m** | −7.363938, 109.178680 |

⚠ Blok 02 sedikit melebihi batas efektif ±18 menit per baterai. Pakai baterai penuh, pantau sisa baterai, dan jangan lanjut ke blok berikutnya dengan baterai yang sama.

## ⚠ Syarat keselamatan

1. **Lepas landas tepat di titik Start blok tersebut, atau di tempat yang ketinggian tanahnya sama.**
   - Ketinggian waypoint dihitung *relatif terhadap titik lepas landas* (`relativeToStartPoint`).
   - Lepas landas dari tempat yang **lebih rendah** membuat drone terbang lebih dekat ke tanah dan **bisa menabrak lereng atau pohon**.
   - Lepas landas dari tempat yang **lebih tinggi** membuat drone bisa melewati batas 120 m di atas tanah (PM 63/2021).
   - Semua titik Start ada di sisi barat blok, dekat sungai. Cek dulu apakah bisa dijangkau. Kalau tidak, buat ulang misi di AerialNav dengan titik Start dipindah ke tempat lepas landas yang sebenarnya.
2. **Atur Max Altitude di DJI Fly (*Safety → Max Altitude*) sesuai kolom tabel di atas, sebelum setiap misi.**
   - Kalau batasnya lebih rendah daripada waypoint tertinggi, drone tertahan sementara tanah terus naik, dan **bisa menabrak lereng**.
   - Cek juga zona GEO DJI di area Baseh.
3. **Signal Lost = Continue.** Kalau sinyal RC putus (terhalang bukit), drone tetap menyelesaikan jalur lalu RTH. Pastikan baterai cukup untuk satu misi penuh ditambah pulang.
4. **Data kontur SRTM (±30 m) tidak mencatat pohon, gedung, dan kabel listrik.** Jarak 90 m di atas tanah cukup untuk pohon durian (≤30 m), tapi tetap jaga drone dalam jarak pandang (VLOS) dan pantau di layar RC 2.
5. Setelah uji terbang dan DSM dari WebODM tersedia, misi bisa dibuat ulang memakai DSM itu sebagai **Custom DEM** di AerialNav supaya kontur yang dipakai lebih akurat.

## Belum diverifikasi

- Apakah DJI Fly di RC 2 menerima misi dengan **305–373 waypoint** (AerialNav menandai jumlah ini merah). **Uji impor satu misi di RC 2 sebelum hari-H.** Kalau ditolak, blok dibagi dua (`rencana_blok.py --luas-blok 9`) atau dibuat ulang.
- Blok disusun dari **batas desa, bukan lokasi kebun yang ditandai mitra**. Sesuaikan setelah mitra menandai kebun.
- Belum ada misi yang diuji terbang.
- Blok 06–22 belum dibuat misinya.
