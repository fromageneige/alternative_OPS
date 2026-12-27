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
.venv\Scripts\python.exe run.py --sim %*
if errorlevel 1 pause
