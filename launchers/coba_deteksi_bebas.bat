@echo off
title Coba Deteksi YOLO
cd /d "%~dp0.."
:menu
cls
echo ==========================================================
echo   COBA DETEKSI YOLO
echo ==========================================================
echo   1. Webcam laptop  - 80 benda umum (orang, HP, botol, kursi...)
echo   2. Webcam laptop  - benda pilihan sendiri (YOLOE)
echo   3. Video Avata    - 80 benda umum
echo   4. Video Avata    - benda pilihan sendiri (YOLOE)
echo   5. Keluar
echo ==========================================================
choice /c 12345 /n /m "Pilih nomor (1-5): "
if errorlevel 5 goto :eof
if errorlevel 4 goto video_teks
if errorlevel 3 goto video_coco
if errorlevel 2 goto webcam_teks
goto webcam_coco

:tanya_kelas
echo.
echo Tulis nama benda dalam bahasa Inggris, pisahkan dengan koma.
echo Contoh: tree, palm tree, banana plant, person, house
set "KELAS="
set /p KELAS="Benda yang dicari: "
if "%KELAS%"=="" set "KELAS=tree, palm tree, banana plant, person, house"
goto :eof

:webcam_coco
echo Memuat model, tunggu sebentar... (q = keluar di jendela video)
".venv\Scripts\python.exe" scripts\realtime\coba_deteksi_bebas.py --mode coco --source 0
goto selesai

:webcam_teks
call :tanya_kelas
echo Memuat YOLOE, tunggu 30-60 detik... (q = keluar di jendela video)
".venv\Scripts\python.exe" scripts\realtime\coba_deteksi_bebas.py --mode teks --kelas "%KELAS%" --source 0
goto selesai

:video_coco
echo Memuat model, tunggu sebentar... (q = keluar di jendela video)
".venv\Scripts\python.exe" scripts\realtime\coba_deteksi_bebas.py --mode coco --source data\raw\20261107\rekaman_avata_crop.mp4
goto selesai

:video_teks
call :tanya_kelas
echo Memuat YOLOE, tunggu 30-60 detik... (q = keluar di jendela video)
".venv\Scripts\python.exe" scripts\realtime\coba_deteksi_bebas.py --mode teks --kelas "%KELAS%" --source data\raw\20261107\rekaman_avata_crop.mp4
goto selesai

:selesai
echo.
echo Tekan sembarang tombol untuk kembali ke menu.
pause >nul
goto menu
