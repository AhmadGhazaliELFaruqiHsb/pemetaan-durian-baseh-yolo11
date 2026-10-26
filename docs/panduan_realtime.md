# Panduan Mode Real-Time: DJI Mini 4 Pro + DJI RC 2 → Laptop (YOLO11)

DJI Mini 4 Pro tidak bisa menjalankan YOLO sendiri. Videonya dikirim dari remote **DJI RC 2** ke laptop lewat **live streaming RTMP**, lalu YOLO11 menghitung pohon di laptop.

```
Drone ──► DJI RC 2 (DJI Fly: Live Streaming RTMP 720p) ──Wi-Fi──► Laptop: MediaMTX ──► realtime_hitung.py
```

> **Dua mode, dua tujuan.** Mode **real-time** dipakai untuk pemantauan dan perkiraan cepat di lapangan. Pohon yang terlihat lagi di jalur terbang berikutnya bisa terhitung ulang, dan tidak ada koordinat. Mode **pemetaan** (`proses_blok.py`: orthomosaic + fusi CHM) menghasilkan hitungan akurat dan peta berkoordinat. Laporkan keduanya, lalu bandingkan.

## 1. Persiapan laptop (sekali saja)

1. **Unduh MediaMTX**, server RTMP gratis berupa satu file: https://github.com/bluenviron/mediamtx/releases. Pilih `mediamtx_vX.Y.Z_windows_amd64.zip`, lalu ekstrak misalnya ke `D:\TA 2026_2027\mediamtx\`.
2. Jalankan `mediamtx.exe`. Kalau muncul jendela Windows Firewall, izinkan untuk **Private network**. Biarkan jendelanya terbuka selama streaming.
3. **Mode performa laptop.** Ini penting: dalam mode hemat daya, GPU hanya memakai sekitar 9 W dari 35 W, sehingga YOLO11n cuma sekitar 15 FPS.
   - Colokkan charger.
   - Windows: *Settings → System → Power & battery → Power mode → **Best performance***.
   - Aplikasi bawaan laptop (misalnya ASUS Armoury Crate / MyASUS): pilih mode **Performance/Turbo**, bukan Silent/Eco.
   - Cek dengan `nvidia-smi`: saat YOLO berjalan, `P0`/`P2` dan daya di atas 20 W berarti sudah benar.
4. (Opsional, paling cepat) **Ekspor model ke TensorRT** setelah model durian jadi:
   ```
   yolo export model=runs/train/durian/weights/best.pt format=engine half=True imgsz=640
   ```
   Lalu pakai `best.engine` sebagai `--model`.

## 2. Hubungkan RC 2 ke laptop

1. Laptop menyalakan **Mobile hotspot** (*Settings → Network & internet → Mobile hotspot*). Atau sambungkan RC 2 dan laptop ke hotspot HP yang sama.
2. Di RC 2, sambungkan Wi-Fi ke hotspot tersebut.
3. Cari **IP laptop** di jaringan itu: buka `cmd`, ketik `ipconfig`, lalu lihat IPv4 adapter hotspot (biasanya `192.168.137.1` untuk Mobile hotspot Windows).
4. Di **DJI Fly (RC 2)**: *Settings → Transmission → Live Streaming Platforms → RTMP*. Isi alamat:
   ```
   rtmp://192.168.137.1:1935/drone
   ```
   RC 2 hanya mendukung **720p**, dengan bitrate 3 atau 5 Mbps. Pilih **5 Mbps**.

## 3. Jalankan penghitung

```
.venv\Scripts\activate
python scripts/realtime_hitung.py --source rtmp://127.0.0.1:1935/drone --model runs/train/durian/weights/best.pt --simpan
```
- Jendela menampilkan kotak pohon, garis hitung kuning, **jumlah pohon**, dan **FPS**.
- Tombol `q` untuk keluar, `r` untuk reset hitungan.
- Hasil tersimpan di `outputs/realtime/`: `hitung_<waktu>.csv` (jumlah per detik) dan `.mp4` (kalau memakai `--simpan`).
- Kalau stream putus sesaat, skrip mencoba menyambung ulang sampai 30 kali.

**Uji tanpa drone**, untuk menyimulasikan RC 2 dengan file video (ffmpeg sudah ada di `.venv`):
```
python -c "import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())"
<path-ffmpeg-di-atas> -re -stream_loop -1 -i video_uji.mp4 -c:v libx264 -f flv rtmp://127.0.0.1:1935/drone
```
Lalu jalankan `realtime_hitung.py` seperti di atas di terminal lain.

## 4. Tips terbang untuk mode real-time

| Hal | Saran | Alasan |
|---|---|---|
| Tinggi | **40–50 m** (bukan 90 m) | Stream hanya 720p. Di 90 m, 1 piksel ≈ 10 cm dan tajuk terlalu kecil. Di 40–50 m ≈ 5 cm. |
| Gimbal | −90° | Sama dengan data latih |
| Kecepatan | 3–5 m/s | Tracking tidak kehilangan pohon |
| Jalur | Jarak antarjalur ≥ lebar cakupan layar | Mencegah pohon terhitung ulang di jalur sebelah |
| Arah | Maju lurus, kepala drone searah jalur | Garis hitung horizontal (`--garis horizontal`) |

## 5. Agar model cocok untuk stream

- Rekam video uji di tinggi 40–50 m. Ambil frame-nya:
  ```
  python scripts/extract_frames.py video.mp4 --every 1
  ```
  Perkecil frame ke 1280×720 (resolusi stream), anotasi, lalu masukkan ke dataset. Dengan begitu model terbiasa dengan kualitas stream yang terkompresi.
- Pakai **YOLO11n atau YOLO11s** dengan `imgsz 640` untuk real-time. Model `m` ke atas terlalu berat.

## 6. Yang dilaporkan (spesifikasi CD-2)

- **FPS rata-rata dan jeda** (kolom `fps` di CSV). Contoh target: ≥ 15 FPS, jeda < 3 detik.
- **Jumlah pohon mode real-time vs cacah lapangan vs mode pemetaan** pada kebun sampel yang sama.
- **Keterbatasan:** hitung ulang antarjalur, resolusi 720p, dan ketergantungan pada sinyal Wi-Fi/RC.

> **Belum diuji:** koneksi RTMP dari DJI RC 2 yang sebenarnya. Sebagian pengguna melaporkan stream RTMP DJI Fly sering macet, jadi **uji dulu di kampus sebelum demo ke dosen**. Rencana cadangan: olah video dari kartu SD tepat setelah mendarat (`realtime_hitung.py --source DJI_xxxx.MP4`).
