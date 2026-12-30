@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  call scripts\setup_environment.bat || goto fail
)
if not exist "%LOCALAPPDATA%\NeuroEase\models\face_landmarker.task" goto models
if not exist "%LOCALAPPDATA%\NeuroEase\models\hand_landmarker.task" goto models
if not exist "%LOCALAPPDATA%\NeuroEase\models\vosk-model-small-en-us-0.15\am\final.mdl" goto models
goto run
:models
".venv\Scripts\python.exe" scripts\download_models.py --speech || goto fail
:run
call scripts\run_dev.bat || goto fail
exit /b 0
:fail
echo NeuroEase could not start. Read the error above or run scripts\diagnose.bat.
pause
exit /b 1
