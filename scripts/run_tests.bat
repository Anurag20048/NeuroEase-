@echo off
setlocal
cd /d "%~dp0.."
if not exist ".venv\Scripts\python.exe" (
  echo Run scripts\setup_environment.bat first.
  exit /b 1
)
".venv\Scripts\python.exe" -m unittest discover -s tests -v
exit /b %errorlevel%
