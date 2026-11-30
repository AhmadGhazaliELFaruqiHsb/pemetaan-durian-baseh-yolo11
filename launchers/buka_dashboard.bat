@echo off
title Dashboard Monitoring Drone & Deteksi Durian (YOLO11)
cd /d "%~dp0.."
echo ==========================================================
echo   DASHBOARD DETEKSI POHON DURIAN (LIVE DRONE & VIDEO)
echo ==========================================================
echo Menjalankan server di http://127.0.0.1:8080 ...
".venv\Scripts\python.exe" dashboard\jalankan_dashboard.py
pause
