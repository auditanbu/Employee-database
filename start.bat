@echo off
title Employee Database Server
echo =========================================
echo   Employee Database - Starting Server
echo =========================================
echo.

:: Check if Python is installed
python --version >nul 2>&1
if errorlevel 1 (
    echo ERROR: Python not found. Please install Python 3.8+ from https://python.org
    pause
    exit /b
)

:: Install Flask if not present
echo Checking dependencies...
python -m pip install flask --quiet

echo.
echo Server starting on http://0.0.0.0:5000
echo.
echo  Access from THIS computer : http://localhost:5000
echo  Access from LAN computers : http://%COMPUTERNAME%:5000
echo                           or http://YOUR-IP-ADDRESS:5000
echo.
echo  To find your IP address, open Command Prompt and type: ipconfig
echo.
echo  Press Ctrl+C to stop the server.
echo =========================================
echo.

python app.py
pause
