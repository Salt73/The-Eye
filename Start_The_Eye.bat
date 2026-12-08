@echo off
setlocal
title THE EYE - One-Click Setup & Launch
cd /d "%~dp0"

echo ==================================================
echo   THE EYE - All-Seeing OCR ^& Vision Analyzer
echo   One-Click Setup ^& Launcher (Online + Offline)
echo ==================================================
echo.

:: Locate Python 3.10+
where py >nul 2>nul
if %errorlevel%==0 (
    set "PY_CMD=py -3"
) else (
    where python >nul 2>nul
    if %errorlevel%==0 (
        set "PY_CMD=python"
    ) else (
        echo [!] Python 3.10+ was not found on this computer.
        echo.
        echo Please download Python from: https://www.python.org/downloads/
        echo Make sure to tick "Add python.exe to PATH" during installation,
        echo then double-click Start_The_Eye.bat again!
        echo.
        pause
        exit /b 1
    )
)

:: Create isolated virtual environment on first run
if not exist "venv\Scripts\python.exe" (
    echo [1/2] Creating THE EYE's isolated Python environment ^(first time only^)...
    %PY_CMD% -m venv venv
    if errorlevel 1 (
        echo [!] Failed to create virtual environment.
        pause
        exit /b 1
    )
)

:: Install dependencies on first run
echo [2/2] Checking required packages ^(requirements.txt^)...
"venv\Scripts\python.exe" -c "import PIL, dotenv, google.genai" >nul 2>nul
if errorlevel 1 (
    echo Installing Online ^& Offline Vision dependencies ^(this may take a few minutes the first time^)...
    "venv\Scripts\python.exe" -m pip install --quiet --upgrade pip
    "venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 (
        echo [!] Dependency installation failed. Check your internet connection and try again.
        pause
        exit /b 1
    )
)

echo.
echo Awakening THE EYE...
start "" "venv\Scripts\pythonw.exe" "the_eye.pyw"
exit /b 0
