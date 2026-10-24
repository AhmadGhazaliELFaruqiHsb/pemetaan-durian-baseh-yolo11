# Pemetaan Pohon Durian Desa Baseh: Drone + YOLO11

Pipeline capstone *Rancang Bangun Sistem Pemetaan Sebaran Pohon Durian Berbasis Drone Survey dan Computer Vision* (S1 Teknik Komputer, Telkom University). Alurnya mulai dari foto drone sampai peta dan rekap jumlah pohon untuk mitra (Pemdes Baseh dan Kelompok Tani Sri Rahayu).

## Persiapan (sekali saja)

```
python -m venv .venv
.venv\Scripts\activate
pip install torch torchvision --index-url https://download.pytorch.org/whl/cu126
pip install -r requirements.txt
python scripts/check_env.py
```

Sudah diuji di RTX 4050 Laptop (6 GB), PyTorch 2.14 CUDA 12.6, dan Ultralytics 8.4.

## Alur kerja

```
 LAPANGAN                         OLAH DATA                          MODEL                          HASIL
 ────────                         ─────────                          ─────                          ─────
 foto / video drone ─┐
                     ├─► 1 cek_foto_drone ─► 3 orthomosaic ─► 4 tile ─► 5 label awal ─► 6 CVAT ─► 7 split ─► 8 train
 video + SRT ─► 2 video_ke_frame_geotag ┘     (WebODM/ODM)                                                    │
                                                                                                              ▼
 formulir_lapangan.xlsx ───────────────────────────────────► 10 evaluasi ◄──────────────── 9 detect_to_geojson
 (titik acuan, GCP/CP, cacah kebun)                          11 ketelitian                              │
                                                                                                        ▼
                                                                                              12 rekap_peta (peta + Excel + KML)
```

| # | Langkah | Perintah | Keluaran |
|---|---|---|---|
| 0 | Formulir lapangan | `python scripts/buat_formulir.py` | `data/lapangan/formulir_lapangan.xlsx` |
| 1 | Cek foto drone (setiap malam di lapangan) | `python scripts/cek_foto_drone.py data/raw/20261106/blok_A` | ringkasan, KML jejak foto, peta cakupan |
| 2 | Video menjadi frame bergeotag (kalau pakai metode video) | `python scripts/video_ke_frame_geotag.py data/raw/.../DJI_0001.MP4 --every-m 15` | `frames_DJI_0001/*.jpg` |
| 3a | Siapkan GCP untuk WebODM | `python scripts/buat_gcp_list.py data/raw/20261106/blok_A --blok blok_A`, lalu koreksi posisi piksel marka | `data/lapangan/gcp/blok_A_gcp_list_PERKIRAAN.txt` → `gcp_list.txt` |
| 3b | Orthomosaic + DSM + DTM | WebODM (preset di [panduan_webodm.md](docs/panduan_webodm.md): `dsm`, `dtm`, satu blok ≈ 240 foto per proses) | `data/orthomosaic/blok_A.tif`, `blok_A_dsm.tif`, `blok_A_dtm.tif` |
| 4 | Potong menjadi tile | `python scripts/tile_orthomosaic.py data/orthomosaic/blok_A.tif` | `data/tiles/blok_A/` |
| 5 | Label awal otomatis | `python scripts/prelabel.py data/tiles/blok_A --contoh <label 1 tile berisi 5-10 pohon>.txt` | `data/labels_awal/blok_A_cvat_yolo1.1.zip` |
| 6 | Koreksi anotasi di CVAT | sesuai [pedoman anotasi](docs/pedoman_anotasi.md); cek konsistensi dengan `python scripts/compare_annotations.py A B` | `data/labels/blok_A/*.txt` |
| 7 | Bagi train/val/test per area | `python scripts/split_by_area.py --group grid --cell 100 --test-areas <kebun sampel>` | `datasets/durian/` |
| 8 | Latih YOLO11 | `python scripts/train.py --model yolo11s.pt --epochs 100` | `runs/train/durian/weights/best.pt` |
| 9 | Deteksi pada orthomosaic | `python scripts/detect_to_geojson.py data/orthomosaic/blok_A.tif --model runs/train/durian/weights/best.pt --save-boxes` | `outputs/blok_A_pohon.geojson`, `blok_A_tajuk_box.geojson` |
| 9a | Model ketinggian tajuk (CHM) | `python scripts/chm.py data/orthomosaic/blok_A_dsm.tif --dtm data/orthomosaic/blok_A_dtm.tif` (atau `--tanpa-dtm`) | `blok_A_dsm_chm.tif` |
| 9b | Puncak pohon dan batas tajuk | `python scripts/puncak_pohon.py data/orthomosaic/blok_A_dsm_chm.tif` | `blok_A_dsm_chm_puncak.geojson` |
| 9c | **Fusi YOLO11 + CHM** (metode utama) | `python scripts/fusi_yolo_chm.py outputs/blok_A_tajuk_box.geojson data/orthomosaic/blok_A_dsm_chm_puncak.geojson data/orthomosaic/blok_A_dsm_chm.tif` | `outputs/blok_A_pohon_fusi.geojson`, `blok_A_kandidat_terlewat.geojson` |
| 10 | Evaluasi terhadap cacah lapangan dan titik acuan | `python scripts/evaluasi_lapangan.py outputs/blok_A_pohon.geojson` | galat per kebun, MAPE, recall titik acuan |
| 11 | Uji ketelitian posisi (CE90) | `python scripts/uji_ketelitian.py data/lapangan/cp_di_orthomosaic.csv --crs EPSG:32749` | RMSE, CE90, kelas Perka BIG 15/2014 |
| 12 | Peta dan rekap untuk mitra | `python scripts/rekap_peta.py outputs/*_pohon.geojson --batas data/lapangan/batas_desa.kml --wilayah <kebun/dusun>.kml --ortho data/orthomosaic/blok_A.tif` | `outputs/rekap/` peta PNG/PDF, Excel, KML |

Langkah 10–12 dijalankan pada **dua hasil**: `blok_A_pohon.geojson` (YOLO saja, sama dengan cara kelompok capstone sebelumnya) dan `blok_A_pohon_fusi.geojson` (fusi YOLO11 + CHM). Selisih galat keduanya terhadap cacah lapangan adalah bukti bahwa metode fusi lebih presisi.

### Metode fusi YOLO11 + CHM

YOLO11 (2 kelas: `durian`, `pohon_lain`) mengenali **jenis** pohon dari warna dan tekstur. CHM (DSM − DTM) memberi **tinggi** dan **puncak** setiap pohon. Aturan fusi:
- satu puncak di box durian = 1 pohon,
- box berisi beberapa puncak = dipecah,
- dua box berbagi satu puncak = digabung,
- box tanpa puncak dan terlalu pendek = dibuang,
- puncak tanpa box = kandidat yang perlu diperiksa.

Pada uji sintetis (lereng 30%, 16 durian), YOLO saja menghitung 18 pohon, sedangkan fusi menghitung 16. Detailnya: 1 box ganda digabung, 3 pisang dibuang, 2 pasang tajuk menyatu dipecah, dan posisi titik meleset 0,18 m dari pohon asli.

Setelah model pertama jadi, langkah 5 bisa memakai `--model runs/train/durian/weights/best.pt`, sehingga label awal untuk blok berikutnya lebih akurat.

## Struktur folder

```
data/raw/            foto & video mentah per tanggal/blok (jangan diedit)
data/orthomosaic/    GeoTIFF hasil fotogrametri
data/tiles/          tile JPG + tiles_index.json
data/labels/         label hasil koreksi (YOLO .txt) per orthomosaic
data/labels_awal/    label awal otomatis (belum dikoreksi)
data/lapangan/       formulir, batas desa/kebun (KML), CSV titik cek
datasets/durian/     dataset siap latih (diisi split_by_area.py)
docs/                pedoman anotasi, checklist terbang
models/              bobot awal (yolo11n, yoloe-11s-seg)
runs/                hasil training
outputs/             hasil deteksi, evaluasi, rekap, percobaan
scripts/             semua skrip
```

## Catatan penting

- **Pembagian data harus per area**, bukan acak per tile, supaya kinerja tidak terlalu tinggi karena data bocor (CD-1 subbab 1.2). Kebun sampel cacah lapangan wajib masuk `test`.
- **YOLOE hanya untuk label awal dan percobaan.** Model akhir adalah YOLO11 yang dilatih dengan data Baseh.
- **Jumlah pohon = pohon yang tampak dari udara.** Pohon yang tertutup penuh tajuk lain tidak terhitung (batasan CD-1).
- **Data uji sintetis** (`data/orthomosaic/uji_sintetis.tif`, `scripts/make_test_ortho.py`) hanya untuk menguji pipeline. Data ini **jangan dimasukkan** ke dataset.
- Status pengujian: semua skrip sudah diuji dengan data sintetis. **Belum ada yang diuji pada foto, video, atau orthomosaic asli Baseh.**
