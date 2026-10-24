# Panduan Mencoba YOLO11: Dataset InterDuPa-UAV (Vietnam)

Latihan alur lengkap YOLO11 **sebelum data Baseh ada**, memakai dataset terbuka **InterDuPa-UAV** (Luu dkk., Zenodo, DOI 10.5281/zenodo.15234669, lisensi **CC BY 4.0**; wajib dicantumkan sumbernya kalau dipakai di laporan). Isinya foto drone DJI Phantom 4 Pro, tegak lurus, tinggi 25/30 m, di kebun durian yang ditanam berselang dengan pepaya.

> Dataset ini untuk **latihan dan pelatihan awal**, bukan pengganti data Baseh. Kebunnya datar dan rapi, berbeda dengan kebun campuran di lereng Baseh. Evaluasi utama TA tetap memakai data Baseh.

Semua perintah dijalankan dari folder `D:\TA 2026_2027\YOLO 11` setelah mengaktifkan environment:
```
.venv\Scripts\activate
```

## 1. Data (sudah dikerjakan)

```
data/raw/interdupa_uav/arsip/30 meter.rar   ← unduhan Zenodo (MD5 cocok)
data/raw/interdupa_uav/30 meter/4 year/     ← 51 foto
data/raw/interdupa_uav/30 meter/5 year/     ← 29 foto (+ file sampah macOS "._*", otomatis dilewati)
```

## 2. Siapkan foto ke GSD Baseh (sudah dikerjakan)

Foto asli GSD 0,9 cm diperkecil ke **3,2 cm** (rencana Baseh), supaya ukuran tajuk dalam piksel sama dengan data Baseh nanti:
```
python scripts/siapkan_foto_dataset.py "data/raw/interdupa_uav/30 meter/4 year" --nama idp_30m_4th
python scripts/siapkan_foto_dataset.py "data/raw/interdupa_uav/30 meter/5 year" --nama idp_30m_5th
```
Hasilnya ada di `data/tiles/idp_30m_4th/` dan `idp_30m_5th/`, ukuran sekitar 1366×1024 piksel per foto.

## 3. Label awal otomatis (sudah dikerjakan)

Contoh 10 durian dan 8 pepaya ditandai di satu foto (`data/lapangan/contoh_label/idp_30m_4th_DJI_0290.txt`). YOLOE lalu mencari yang mirip di semua foto:
```
python scripts/prelabel.py data/tiles/idp_30m_4th --contoh data/lapangan/contoh_label/idp_30m_4th_DJI_0290.txt --contoh-gambar data/tiles/idp_30m_4th/idp_30m_4th_DJI_0290.jpg --conf 0.2 --min-px 40 --max-px 300
```
(ulangi untuk `idp_30m_5th`).

**Kualitasnya:** cukup rapi, tapi **banyak durian yang terlewat**. Label ini **wajib dikoreksi** sebelum dipakai serius (langkah 6).

## 4. Bagi data per area (sudah dikerjakan)

```
python scripts/split_by_area.py --labels data/labels_awal --group grid --cell 30 --test-areas idp_30m_5th
```
- Kebun umur 5 tahun = **test**, area yang tidak pernah dilihat model.
- Kebun umur 4 tahun dibagi train/val per sel 30 m.

## 5. Latih dan uji YOLO11

```
python scripts/train.py --model yolo11s.pt --epochs 60 --imgsz 1024 --name coba_interdupa
```
- Lama training sekitar 10–20 menit di RTX 4050. Selama training, laptop akan terasa berat; sebaiknya jalankan saat laptop tidak dipakai untuk hal lain.
- Kalau terlalu berat, tambahkan `--workers 0` (pembacaan data lebih lambat, tapi beban CPU lebih ringan) atau `--imgsz 640`.
- Training bisa dihentikan kapan saja dengan **Ctrl+C**.
- Hasil training ada di `runs/train/coba_interdupa/`: grafik `results.png`, `confusion_matrix.png`, contoh prediksi `val_batch*_pred.jpg`, dan bobot `weights/best.pt`.
- Di akhir training, skrip otomatis menguji pada split test.

Coba deteksi pada foto mana pun:
```
yolo predict model=runs/train/coba_interdupa/weights/best.pt source=data/tiles/idp_30m_5th imgsz=1024 conf=0.3
```
Hasil gambar dengan kotak tersimpan di `runs/detect/predict*/`.

## 6. Agar modelnya benar-benar bagus: koreksi label

1. Buat akun gratis di https://app.cvat.ai. Buat project dengan label `durian` dan `pohon_lain`, lalu buat task dan unggah gambar dari `data/tiles/idp_30m_4th/`.
2. *Actions → Upload annotations → YOLO 1.1*, lalu pilih `data/labels_awal/idp_30m_4th_cvat_yolo1.1.zip`.
3. Koreksi sesuai [pedoman anotasi](pedoman_anotasi.md): tambah durian yang terlewat, hapus kotak yang salah, rapikan batas kotak.
4. *Export → YOLO 1.1*, lalu salin file `.txt`-nya ke `data/labels/idp_30m_4th/`. Lakukan hal yang sama untuk `idp_30m_5th`.
5. Bagi ulang data dan latih ulang, kali ini dengan label hasil koreksi:
   ```
   python scripts/split_by_area.py --group grid --cell 30 --test-areas idp_30m_5th
   python scripts/train.py --model yolo11s.pt --epochs 100 --imgsz 1024 --name interdupa_v1
   ```
6. Model `interdupa_v1/weights/best.pt` bisa dipakai untuk label awal data Baseh (`prelabel.py --model ...`), sehingga anotasi Baseh jauh lebih cepat.

Kalau ingin data lebih banyak, unduh juga `25 meter.rar` (1,8 GB) dari halaman Zenodo yang sama, lalu ulangi langkah 2–5.
