# Naskah video 60 detik: tebak jumlah pohon durian Baseh

Status: disetujui 27 Desember 2026 dan videonya sudah dibuat (`outputs/video/baseh_60detik.mp4`, tidak ikut ke GitHub). Suara: Ardi (edge-tts, id-ID-ArdiNeural).
Format: potret 9:16, 1080 x 1920, 59,7 detik, di bawah 30 MB.

Teks layar akhir lebih pendek daripada tabel di bawah, dan waktunya mengikuti `video/baseh_3d/suara60.py`.

## Naskah per adegan

| Detik | Suara | Teks layar | Gambar (animasi baru) | Sumber di layar |
|---|---|---|---|---|
| 0-6 | Coba tebak, ada berapa pohon durian di desa ini? Tenang, kami juga belum tahu. | ADA BERAPA POHON DURIAN DI SINI? lalu "? pohon" | Kamera menukik ke lereng 3D penuh pohon, penghitung berputar lalu berhenti di tanda tanya | Desa Baseh, ilustrasi 3D |
| 6-16 | Tahun dua ribu dua puluh lima, kecamatannya panen durian hampir delapan ratus delapan puluh ton. Tapi angka itu nggak bilang pohonnya ada berapa. | 878,9 TON (2025), lalu "Pohonnya? Belum tercatat di angka ini" | Durian berjatuhan memenuhi timbangan, lalu pohonnya memudar menjadi tanda tanya | BPS Kab. Banyumas, tabel produksi 2025: Kedungbanteng 8.789 kuintal |
| 16-22 | Mau dihitung jalan kaki? Desanya memanjang dua belas kilometer di lereng Gunung Slamet. | ±12 KM | Orang kecil berjalan, kamera mundur sampai seluruh lereng terlihat | CD-1, data elevasi SRTM |
| 22-34 | Jadi kami pakai drone. Kami setel seratus meter, terbangnya datar. Nah, jaraknya ke tanah ikut seratus meter nggak? | TEBAK: tetap 100 m? A. Ya / B. Berubah, lalu hitung mundur 3-2-1 | Potongan lereng dari samping, drone melaju lurus, garis ukur ke tanah masih ditutup | Uji terbang Blok 5, 29 Nov 2026 (CD-3) |
| 34-41 | Ternyata berubah terus! Dari tujuh puluh delapan sampai seratus tujuh belas meter, soalnya tanahnya miring. | B! 78 m sampai 117 m | Garis ukur terbuka dan memanjang-memendek mengikuti tanah | CD-3, dihitung dari data elevasi SRTM |
| 41-49 | Di blok yang lebih curam, simulasinya tembus seratus sembilan puluh empat. Padahal batasnya seratus dua puluh. | SIMULASI 194 m, BATAS 120 m | Lereng menajam, garis ukur melewati garis batas dan berubah merah | CD-3 Tabel 5 (simulasi); PM 63/2021 butir 107.51 huruf b |
| 49-57 | Makanya, rencana berikutnya, drone ikut naik turun bareng tanah. Fotonya lalu dibaca AI yang mencari tajuk durian. | RENCANA: ±90 m dari tanah, lalu "ILUSTRASI, belum hasil deteksi" | Jalur drone melengkung mengikuti lereng, lalu kotak penanda muncul di tajuk | CD-3; Ultralytics YOLO11 |
| 57-61 | Jadi, pohonnya ada berapa? Tulis tebakanmu, nanti kita cocokkan. | TULIS TEBAKANMU | Penghitung kembali ke tanda tanya, komposisi sama dengan detik 0 supaya menyambung saat diputar ulang | Suara: AI |

## Teks untuk ElevenLabs

```text
Coba tebak, ada berapa pohon durian di desa ini? [playful] Tenang, kami juga belum tahu.
Tahun dua ribu dua puluh lima, kecamatannya panen durian hampir delapan ratus delapan puluh ton. Tapi angka itu nggak bilang pohonnya ada berapa.
Mau dihitung jalan kaki? Desanya memanjang dua belas kilometer di lereng Gunung Slamet.
Jadi kami pakai drone. Kami setel seratus meter, terbangnya datar. Nah, jaraknya ke tanah ikut seratus meter nggak?
Ternyata berubah terus! Dari tujuh puluh delapan sampai seratus tujuh belas meter, soalnya tanahnya miring.
Di blok yang lebih curam, simulasinya tembus seratus sembilan puluh empat. Padahal batasnya seratus dua puluh.
Makanya, rencana berikutnya, drone ikut naik turun bareng tanah. Fotonya lalu dibaca AI yang mencari tajuk durian.
Jadi, pohonnya ada berapa? Tulis tebakanmu, nanti kita cocokkan.
```

Jumlah karakter: 837 termasuk tag [playful] dan baris baru (827 tanpa tag). Jumlah kata: 125.

## Hook cadangan

1. Coba tebak, ada berapa pohon durian di desa ini? (dipakai)
2. Panennya ratusan ton, tapi pohonnya ada berapa?
3. Drone disetel seratus meter. Kok jaraknya ke tanah berubah?
4. Gimana caranya menghitung pohon di lereng sepanjang dua belas kilometer?
5. Drone ini terbang lurus, tapi jaraknya ke tanah selisih tiga puluh sembilan meter.

## Daftar sumber

1. BPS Kabupaten Banyumas, tabel produksi buah tahunan menurut kecamatan, 2025, diperbarui 25 Mei 2026: https://banyumaskab.bps.go.id/id/statistics-table/3/U0dKc1owczVSalJ5VFdOMWVETnlVRVJ6YlRJMFp6MDkjMyMzMzAy/produksi-tanaman-buah-buahan-dan-sayuran-tahunan-menurut-kecamatan-dan-jenis-tanaman-di-kabupaten-banyumas.html?year=2025 (Kedungbanteng 8.789 kuintal = 878,9 ton)
2. CD-1: desa memanjang sekitar 12 km di lereng selatan Gunung Slamet; ketinggian dari SRTM 30 m, https://www.opentopodata.org/
3. CD-3, Subbab 1.2.2 dan Tabel 2: uji terbang Blok 5 pada 29 November 2026, 78-117 m di atas tanah
4. CD-3, Tabel 5: simulasi satu ketinggian, Blok 8 mencapai 194 m; terrain following ±90 m (belum diterbangkan)
5. PM 63 Tahun 2021 (PKPS Bagian 107), butir 107.51 huruf b: batas 400 kaki (120 meter) di atas tanah, https://peraturan.go.id/files/bn820-2021.pdf
6. Ultralytics YOLO11: https://docs.ultralytics.com/models/yolo11/

## Sampel yang diperiksa

Dilihat 27 Desember 2026 lewat 12-18 cuplikan per video dalam keadaan bisu. Isi ucapan dan suaranya tidak dinilai.

| Video | Durasi | Pembuka | Gaya | Pola yang ditiru |
|---|---|---|---|---|
| Kok Bisa, tes geografi: https://www.tiktok.com/@kokbisachannel/video/7280863970368572677 | 60 dtk | Wajah dan tokoh kartun langsung di detik 0 | Orang bicara, lalu kartu jawaban | Tebakan dulu, jawaban menyusul |
| Kok Bisa, merpati pos: https://www.tiktok.com/@kokbisachannel/video/7532445124907896069 | 66 dtk | Wajah sangat dekat | Orang bicara diselingi animasi datar | Judul berupa satu pertanyaan |
| Iskandar Geo, jarak daratan: https://www.tiktok.com/@mhsgeo/video/7441024654854114615 | 84 dtk | Peta satelit, sudah mendekat di detik 1,4 | Garis putus-putus, label jarak, teks per kata | Satu garis ukur yang konsisten |
| Tahu Sedikit: https://www.tiktok.com/@tahusedikit/video/7685656885948665108 | 16 dtk | Judul tetap di atas sejak detik 0 | Kartun garis, teks per frasa | Gambar sering berganti, teks pendek |
| zaldintech, Jakarta: https://www.instagram.com/share/EK7Gz8eGu | 62 dtk | Kabut, lalu kota 3D | Dunia 3D dengan HUD | Kamera menerus di dunia 3D |
