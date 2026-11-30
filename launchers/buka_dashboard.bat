@echo off
title Dashboard Sebaran Durian Desa Baseh
cd /d "%~dp0.."
echo ==========================================================
echo   DASHBOARD SEBARAN DURIAN DESA BASEH
echo ==========================================================
echo Membangun dan membuka dashboard di browser default...
".venv\Scripts\python.exe" dashboard\jalankan_dashboard.py
if errorlevel 1 pause
