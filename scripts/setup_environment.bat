@echo off
setlocal
cd /d "%~dp0.."
if exist ".venv\Scripts\python.exe" goto install
for %%V in (3.11 3.10 3.12) do (
  py -%%V -c "import struct; assert struct.calcsize('P') == 8" >nul 2>nul
  if not errorlevel 1 (
    py -%%V -m venv .venv
    if not errorlevel 1 goto install
  )
)
echo Install 64-bit Python 3.11, or use available Python 3.10/3.12. Python 3.13 is not supported by these pins.
exit /b 1
:install
".venv\Scripts\python.exe" -c "import sys; assert (3,10)<=sys.version_info[:2]<(3,13)" || exit /b 1
".venv\Scripts\python.exe" -m pip install --upgrade pip || exit /b 1
".venv\Scripts\python.exe" -m pip install -r requirements.txt || exit /b 1
".venv\Scripts\python.exe" -m pip check
exit /b %errorlevel%
