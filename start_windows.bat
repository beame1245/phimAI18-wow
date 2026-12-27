@echo off
setlocal
cd /d "%~dp0"

echo ==========================================
echo       VIETTOON STUDIO - AI SERIES
echo ==========================================

where python >nul 2>nul
if errorlevel 1 (
  echo Python 3.11+ was not found. Install Python from https://www.python.org/downloads/
  pause
  exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
  echo Creating virtual environment...
  python -m venv .venv
)

call ".venv\Scripts\activate.bat"
echo Installing / checking voice dependencies...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

if not exist "config.json" copy "config.example.json" "config.json" >nul

echo Starting local studio...
start "" http://127.0.0.1:8765
python server.py

pause
