@echo off
setlocal
cd /d "%~dp0.."
if not exist "dist\NeuroEase\NeuroEase.exe" (
  echo No PyInstaller build found under dist\NeuroEase.
  exit /b 1
)
where makensis >nul 2>&1
if errorlevel 1 (
  echo Install NSIS and put makensis.exe on PATH.
  exit /b 1
)
if not exist "release" mkdir "release"
makensis "installer\NeuroEase.nsi"
exit /b %errorlevel%
