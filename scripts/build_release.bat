@echo off
setlocal
cd /d "%~dp0.."
if not exist ".venv\Scripts\python.exe" (
  echo Run scripts\setup_environment.bat first.
  exit /b 1
)
set "NE_MODEL_DIR=%LOCALAPPDATA%\NeuroEase\models"
".venv\Scripts\python.exe" -m pip install -r requirements-dev.txt || exit /b 1
".venv\Scripts\python.exe" scripts\download_models.py --speech --destination "%NE_MODEL_DIR%" || exit /b 1
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean installer\NeuroEase.spec || exit /b 1
call installer\build_installer.bat || exit /b 1
".venv\Scripts\python.exe" scripts\archive_release.py
exit /b %errorlevel%
