# Panduan Coba Deteksi YOLO (Ketik Manual)

Panduan ini untuk mencoba YOLO mendeteksi benda apa saja dari webcam laptop atau file video, dengan mengetik perintah sendiri di PowerShell.

| Mode | Model | Bisa mendeteksi |
|---|---|---|
| `coco` | YOLO11 bawaan (`models/yolo11n.pt`) | 80 benda umum: orang, HP, botol, kursi, mobil, motor, dan lain-lain |
| `teks` | YOLOE (`models/yoloe-11s-seg.pt`) | Benda apa saja yang namanya ditulis dalam bahasa Inggris |

## Langkah 1. Buka PowerShell di folder proyek

1. Buka File Explorer, lalu masuk ke `D:\TA 2026_2027\YOLO 11`.
2. Klik address bar, ketik `powershell`, lalu tekan Enter.

## Langkah 2. Aktifkan environment

```
.\.venv\Scripts\Activate.ps1
```

Kalau berhasil, muncul `(.venv)` di depan baris terminal.

Kalau muncul error *running scripts is disabled*, jalankan perintah berikut sekali saja, tekan `Y`, lalu ulangi perintah aktivasi:

```
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
```

## Langkah 3. Jalankan salah satu percobaan

### A. Webcam, 80 benda umum

```
python scripts/coba_deteksi_bebas.py --mode coco --source 0
```

Arahkan webcam ke dirimu, HP, botol, atau gelas.

### B. Webcam, benda pilihan sendiri

```
python scripts/coba_deteksi_bebas.py --mode teks --kelas "person, cell phone, bottle, cup" --source 0
```

### C. Video Avata, 80 benda umum

```
python scripts/coba_deteksi_bebas.py --mode coco --source data/raw/20261107/rekaman_avata_crop.mp4
```

### D. Video Avata, cari tanaman

```
python scripts/coba_deteksi_bebas.py --mode teks --kelas "tree, palm tree, banana plant, house, person" --source data/raw/20261107/rekaman_avata_crop.mp4
```

Waktu pertama kali mode `teks` dijalankan, YOLOE butuh sekitar 30–60 detik untuk memuat model teks.

## Langkah 4. Pakai jendela video

| Tombol | Fungsi |
|---|---|
| `q` | Keluar (pakai ini, jangan tombol X jendela) |
| `p` | Jeda / lanjut |
| `s` | Simpan gambar layar ke `outputs\coba\` |

Di pojok kiri atas tertulis jumlah setiap benda yang terdeteksi dan kecepatan (FPS).

## Pengaturan yang bisa diubah

| Tambahkan | Fungsi | Contoh |
|---|---|---|
| `--kelas "..."` | Daftar benda yang dicari (mode `teks`) | `--kelas "coconut tree, durian tree"` |
| `--conf 0.15` | Lebih peka, lebih banyak kotak (bisa lebih banyak yang salah) | |
| `--conf 0.5` | Hanya kotak yang paling yakin | |
| `--simpan` | Simpan video hasil ke `outputs\coba\` | |
| `--source 1` | Pakai capture card (dari DJI RC 2) | |
| `--imgsz 1024` | Lebih teliti untuk benda kecil, tapi lebih lambat | |

Tekan **panah atas** di PowerShell untuk memanggil perintah sebelumnya, lalu ubah sedikit tanpa mengetik ulang.

## Kalau ada masalah

| Gejala | Solusi |
|---|---|
| `Tidak bisa membuka sumber: 0` | Webcam sedang dipakai aplikasi lain (Zoom, Meet, Camera). Tutup aplikasinya |
| `device cpu` di baris pertama, FPS rendah | Environment belum aktif. Ulangi Langkah 2 sampai muncul `(.venv)` |
| `Invalid CUDA 'device=0'` | Sama seperti di atas: perintah berjalan di Python bawaan Windows, bukan `.venv` |
| Lama diam tanpa tulisan | Sedang memuat PyTorch/YOLOE. Tunggu sampai 2 menit |
| Video hasil tidak bisa dibuka | Jendela ditutup dengan X. Hentikan dengan `q` |

## Catatan untuk TA

Model bawaan dan YOLOE hanya untuk mencoba. Untuk menghitung durian, pakai model yang dilatih sendiri (`runs/train/<nama>/weights/best.pt`) dengan `scripts/realtime_hitung.py` (lihat [panduan_realtime.md](panduan_realtime.md)).
