@echo off
title JARVIS OMEGA v2 - Paper Trading
echo ========================================
echo    JARVIS OMEGA v2 - Starting...
echo ========================================
echo.

cd /d E:\jarvis-omega-v2

echo [1/3] Starting Paper Trading Engine...
start "JARVIS Paper Engine" python main_new.py --mode paper

echo [2/3] Waiting for engine to initialize...
timeout /t 5 /nobreak > nul

echo [3/3] Starting Dashboard...
start "JARVIS Dashboard" python launcher.pyw

echo.
echo ========================================
echo    JARVIS is running!
echo    Paper trading active
echo    Dashboard opening...
echo ========================================
pause
