@echo off
title RecruitFlow
echo.
echo ============================================
echo   RecruitFlow - HR Recruitment System
echo ============================================
echo.

cd /d "%~dp0"

echo [1/3] Checking Python...
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python not found. Install Python 3.10+
    pause & exit /b 1
)

echo [2/3] Installing dependencies...
python -m pip install -r requirements.txt --quiet --disable-pip-version-check

echo [3/3] Starting RecruitFlow...
echo.
echo  Dashboard : http://localhost:5000
echo.
echo  Accounts:
echo  -----------------------------------------
echo   admin    ^|  Admin@RF2024  ^|  Full access
echo   hr       ^|  HR@RF2024     ^|  HR Manager
echo   manager  ^|  Mgr@RF2024    ^|  View only
echo  -----------------------------------------
echo.
echo  Press Ctrl+C to stop
echo ============================================
echo Starting RecruitFlow Application...
python run.py

pause
