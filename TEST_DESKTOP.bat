@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
 echo Run START_NEUROEASE.bat first.
 pause
 exit /b 1
)
".venv\Scripts\python.exe" scripts\desktop_test.py
