@echo off
title Deteksi Durian - Video Avata
cd /d "%~dp0.."
echo ==========================================================
echo  Deteksi durian pada video rekaman Avata (7 Nov 2026)
echo  Model : runs\train\coba_interdupa\weights\best.pt
echo  Tombol di jendela video:  q = berhenti,  r = reset hitungan
echo ==========================================================
echo Memuat model dan PyTorch, tunggu sekitar 30-60 detik...
echo.
".venv\Scripts\python.exe" scripts\realtime\realtime_hitung.py --source data\raw\20261107\rekaman_avata_crop.mp4 --model runs\train\coba_interdupa\weights\best.pt --imgsz 1024 --conf 0.4 --simpan
echo.
echo Selesai. Video hasil dan log ada di folder outputs\realtime
if exist "outputs\realtime" start "" "outputs\realtime"
pause
