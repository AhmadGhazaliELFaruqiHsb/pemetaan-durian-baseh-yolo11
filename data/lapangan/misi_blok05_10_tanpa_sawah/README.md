# Misi Baseh Blok 05–10 (tanpa sawah barat, lepas landas dari jalan raya)

Revisi ini mengikuti saran mitra:

- Sisi kiri (barat) blok hanya dipetakan sampai batas hutan. Sawah dekat sungai tidak ikut dipetakan.
- Titik lepas landas ada di jalan raya.

Batas sawah–hutan ditarik dari citra satelit (garis merah di `peta_misi_blok05_10.jpg`).

## Proses pembuatan

1. Misi dibuat ulang di AerialNav sebagai **"Baseh Blok 05 Hutan – Pemetaan 90 m"** sampai **"Blok 10 Hutan"**.
   - Poligon: `data/lapangan/blok/blok_XX_hutan.kml`.
   - Pengaturan: tinggi 90 m, Terrain Following dengan DEM kustom `dem_srtm_baseh.tif`, kecepatan 7 m/s, overlap 80/70, sudut 0°, Signal Lost = Continue, selesai = RTH.
   - Misi lama Blok 5–10 sudah dihapus dari AerialNav.
2. Hasil ekspor AerialNav disimpan di `asli_AerialNav/`.
3. File KMZ di folder ini sudah disesuaikan supaya lepas landas dari titik jalan raya pada tabel. Ketinggian waypoint juga sudah dikoreksi.

**Pakai file `Baseh_Blok_XX.kmz` di folder ini, bukan `asli_AerialNav/`.** Hapus misi Blok 05–10 versi lama di RC 2.

| Blok | Lepas landas di jalan raya (klik = Google Maps) | Tanah | Ke titik awal | Foto | Waktu (AerialNav) | **Max Altitude DJI Fly** |
|---|---|---|---|---|---|---|
| 05 | [−7.363653, 109.182286](https://www.google.com/maps?q=-7.363653,109.182286) | 307 mdpl | 36 m | 194 | 10 mnt 16 dtk | **140 m** |
| 06 | [−7.362782, 109.187769](https://www.google.com/maps?q=-7.362782,109.187769) | 333 mdpl | 72 m | 218 | 11 mnt 23 dtk | **150 m** |
| 07 | [−7.359513, 109.183788](https://www.google.com/maps?q=-7.359513,109.183788) | 385 mdpl | 317 m | 223 | 11 mnt 37 dtk | **120 m** |
| 08 | [−7.359341, 109.183717](https://www.google.com/maps?q=-7.359341,109.183717) | 386 mdpl | 344 m | 240 | 12 mnt 26 dtk | **150 m** |
| 09 | [−7.358111, 109.183187](https://www.google.com/maps?q=-7.358111,109.183187) | 404 mdpl | 320 m | 255 | 13 mnt 8 dtk | **140 m** |
| 10 | [−7.355192, 109.182121](https://www.google.com/maps?q=-7.355192,109.182121) | 431 mdpl | 187 m | 271 | 13 mnt 53 dtk | **130 m** |

## Catatan

- Titik 07 dan 08 hanya berjarak ±25 m, jadi bisa dari tempat yang sama.
- Lepas landas tepat di titik itu, atau dari tempat yang tingginya sama sampai sedikit lebih tinggi. **Jangan dari tempat yang lebih rendah.**
- Atur Max Altitude di DJI Fly sesuai tabel sebelum setiap misi.
- Sinyal hilang = Continue. Selesai = RTH.
- Waypoint terjauh berjarak 410–790 m. Tempatkan seorang pengamat kalau drone sulit terlihat.
- Belum diuji terbang, dan belum diuji impor ke RC 2.
