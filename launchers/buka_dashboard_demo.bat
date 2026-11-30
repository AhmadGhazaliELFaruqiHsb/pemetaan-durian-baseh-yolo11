@echo off
title Dashboard Demo - Sebaran Durian Desa Baseh
cd /d "%~dp0.."
echo ==========================================================
echo   DASHBOARD DEMO (DATA SINTETIS) - DESA BASEH
echo ==========================================================
echo Membangun data contoh dan membuka dashboard di browser default...
".venv\Scripts\python.exe" dashboard\jalankan_dashboard.py --demo
if errorlevel 1 pause
