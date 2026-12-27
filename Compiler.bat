@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist .venv\ok.txt (
  echo Premiere installation, patientez...
  py -3 -m venv .venv || python -m venv .venv
  .venv\Scripts\python.exe -m pip install --upgrade pip
  .venv\Scripts\python.exe -m pip install -r requirements.txt || (rmdir /s /q .venv & echo Echec de l'installation : verifiez Internet. & pause & exit /b 1)
  echo ok> .venv\ok.txt
)
.venv\Scripts\python.exe -m pip install -r requirements-build.txt || (echo Echec. & pause & exit /b 1)
.venv\Scripts\python.exe tools\check_lang.py || (pause & exit /b 1)
.venv\Scripts\python.exe -m PyInstaller alternative_OPS.spec --noconfirm --clean || (echo Echec de la compilation. & pause & exit /b 1)
(
  echo @echo off
  echo cd /d "%%~dp0"
  echo alternative_OPS.exe --sim
) > dist\alternative_OPS\Simulation.bat
copy /y LICENSE dist\alternative_OPS\ >nul
copy /y THIRD_PARTY.md dist\alternative_OPS\ >nul
echo.
echo Termine : le programme est dans dist\alternative_OPS ^(alternative_OPS.exe^).
pause
