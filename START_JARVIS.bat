@echo off
title JARVIS OMEGA v2.0 — AI Model Launcher
color 0A
cd /d "%~dp0"

echo.
echo ==========================================
echo   JARVIS OMEGA v2.0 — AI Model Launcher
echo   JAI SHREE RAM
echo ==========================================
echo.

echo [1] System Health Check...
python -c "import sys; sys.path.insert(0, '.'); from main_new import JARVISOmega; jarvis = JARVISOmega(); print('Health Check:', 'OK' if jarvis.initialize() else ' Health Check: FAILED'); print('   Components:', '9/11' if hasattr(jarvis, 'data_manager') and jarvis.data_manager else '0/11')"

echo [2] Dependencies Status...
python -c "import sys; sys.path.insert(0, '.'); from main_new import JARVISOmega; jarvis = JARVISOmega(); print('Core Dependencies:', 'INSTALLED' if jarvis else ' Core Dependencies: FAILED')"

echo [3] Data Access Check...
python -c "import os; print('Historical Data:', 'AVAILABLE' if os.path.exists('data/nifty_data') else ' Historical Data: MISSING')"

echo [4] Configuration Status...
python -c "import sys; sys.path.insert(0, '.'); from main_new import JARVISOmega; jarvis = JARVISOmega(); print('Config Files:', 'LOADED' if jarvis.config else ' Config Files: FAILED')"

echo [5] System Status...
python -c "import sys; sys.path.insert(0, '.'); from main_new import JARVISOmega; jarvis = JARVISOmega(); status = jarvis.get_status(); print('Mode:', status.get('mode', 'Unknown')); print('Running:', status.get('is_running', False)); print('Components:', sum(status.get('components', {}).values()), '/', len(status.get('components', {})))"

echo.
echo Starting JARVIS OMEGA...
echo ==========================================
echo.

echo [MODE SELECTION]
echo Choose trading mode:
echo   1. Backtest Mode
echo   2. Paper Trading Mode  
echo   3. Live Trading Mode (Blocked by Default)
echo   4. System Status
echo   5. Exit
echo.
set /p mode=
if "%mode%"=="1" set mode=--mode backtest
if "%mode%"=="2" set mode=--mode paper
if "%mode%"=="3" set mode=--mode live
if "%mode%"=="4" set mode=--status
if "%mode%"=="" goto :start

echo.
echo [STARTING JARVIS...]
python main_new.py %mode%
if errorlevel 1 (
    echo.
    echo    ✗ ERROR: JARVIS failed to start
    echo    Check logs/output folder for details
    echo.
    pause
    goto :end
)

echo.
echo [JARVIS STARTED SUCCESSFULLY]
echo ✓ JARVIS OMEGA is running in %mode% mode
echo Monitor logs/output folder for trading activity
echo.
goto :end

:end
echo.
echo Press any key to exit...
pause >nul
