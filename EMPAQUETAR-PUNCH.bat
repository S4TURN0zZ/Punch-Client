@echo off
setlocal
cd /d "%~dp0"
echo === PUNCH CLIENT v0.1 - compilacion Windows ===
where py >nul 2>nul
if errorlevel 1 (
  echo Instala primero Python 3.12 de https://www.python.org/downloads/
  goto fail
)
py -3.12 -m venv ".build-venv"
if errorlevel 1 goto fail
set "PY=%CD%\.build-venv\Scripts\python.exe"
"%PY%" -m pip install --disable-pip-version-check -r requirements.txt pyinstaller==6.17.0
if errorlevel 1 goto fail
"%PY%" -m unittest discover -p "test*.py"
if errorlevel 1 goto fail
"%PY%" -m PyInstaller --noconfirm --clean --onefile --windowed --noupx --name "Punch Client" --icon aplicacion.ico --add-data "ui;ui" --add-data "content;content" --add-data "bundled;bundled" --add-data "channel.json;." --add-data "PRIVACY.md;." --collect-all minecraft_launcher_lib --collect-all tkinter main.py
if errorlevel 1 goto fail
set "NSIS="
where makensis >nul 2>nul
if not errorlevel 1 set "NSIS=makensis"
if not defined NSIS if exist "%ProgramFiles(x86)%\NSIS\makensis.exe" set "NSIS=%ProgramFiles(x86)%\NSIS\makensis.exe"
if not defined NSIS if exist "%ProgramFiles%\NSIS\makensis.exe" set "NSIS=%ProgramFiles%\NSIS\makensis.exe"
if not defined NSIS (
  echo El EXE portable esta en dist\Punch Client.exe.
  echo Instala NSIS desde https://nsis.sourceforge.io/Download para generar el instalador.
  "%PY%" -c "import hashlib,pathlib; p=pathlib.Path('dist/Punch Client.exe'); (p.parent/'SHA256SUMS.txt').write_text(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.name+'\n')"
  pause
  exit /b 0
)
"%NSIS%" setup.nsi
if errorlevel 1 goto fail
"%PY%" -c "import hashlib,pathlib; d=pathlib.Path('dist'); (d/'SHA256SUMS.txt').write_text(''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.name+'\n' for p in (d/'Punch Client.exe',d/'Punch-Client-Setup.exe')))" 
if errorlevel 1 goto fail
echo.
echo Listo: comparte dist\Punch-Client-Setup.exe con tu amigo.
echo El EXE no requiere Python en la computadora del jugador.
echo Los archivos no estan firmados digitalmente.
pause
exit /b 0
:fail
echo.
echo No se pudo completar la compilacion. Revisa el error anterior.
pause
exit /b 1
