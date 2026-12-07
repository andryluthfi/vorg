@echo off
:: Media Organizer — DRY RUN (previews the plan, moves nothing)
setlocal
cd /d "%~dp0.."

where python >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python not found. Install Python 3.10+ and try again.
    pause & exit /b 1
)

python -c "import requests, rich, yaml" >nul 2>&1
if errorlevel 1 (
    echo Installing required packages...
    pip install -r requirements.txt
)

set "PYTHONPATH=%CD%\src"
python -m media_organizer --dry-run %*

echo.
pause
