@echo off
:: Media Organizer — LIVE MODE (files WILL be moved)
setlocal
cd /d "%~dp0.."

echo Media Organizer  [LIVE MODE - files WILL be moved]
echo ===================================================
echo Press Ctrl+C NOW to cancel, or...
pause

where python >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python not found. Install Python 3.10+ and try again.
    pause & exit /b 1
)

set "PYTHONPATH=%CD%\src"
python -m media_organizer %*

echo.
pause
