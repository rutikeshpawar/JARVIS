@echo off
title JARVIS OMEGA v2.0 — System Console
color 0A
cd /d "%~dp0"
echo.
echo  ==========================================
echo   JARVIS OMEGA v2.0 — AI Options Terminal
echo   JAI SHREE RAM
echo  ==========================================
echo.
pip install colorama -q
python main.py
if errorlevel 1 (
    echo.
    echo  ERROR: Check logs folder.
    pause
)
