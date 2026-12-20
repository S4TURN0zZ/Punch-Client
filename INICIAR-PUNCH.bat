@echo off
setlocal
cd /d "%~dp0"
if exist "dist\Punch Client.exe" (
 start "" "dist\Punch Client.exe"
 exit /b 0
)
if exist "Punch Client.exe" (
 start "" "Punch Client.exe"
 exit /b 0
)
set "VENV=%LOCALAPPDATA%\PunchClient\runtime-python"
if not exist "%VENV%\Scripts\pythonw.exe" (
 py -3.12 -m venv "%VENV%"
 if errorlevel 1 goto fail
)
"%VENV%\Scripts\python.exe" -c "import minecraft_launcher_lib,requests,PIL" >nul 2>nul
if errorlevel 1 (
 "%VENV%\Scripts\python.exe" -m pip install --disable-pip-version-check -r requirements.txt
 if errorlevel 1 goto fail
)
start "" "%VENV%\Scripts\pythonw.exe" main.py
exit /b 0
:fail
echo No se pudo iniciar Punch Client. Comprueba Python 3.12 y tu conexion.
pause
exit /b 1
