@echo off
setlocal
cd /d "%~dp0"
set "runtime=.venv\Scripts\python.exe"
if not exist "%runtime%" (
  py -3.12 -m venv .venv
  if errorlevel 1 goto :setup
)
fc /b requirements.txt .venv\presentation-deps.txt >nul 2>&1
if errorlevel 1 (
  echo Installing Presenza on this computer. This first setup needs Internet.
  "%runtime%" -m pip install --disable-pip-version-check -r requirements.txt
  if errorlevel 1 goto :setup
  copy /Y requirements.txt .venv\presentation-deps.txt >nul
)
echo Starting the private demonstration at http://127.0.0.1:8000
echo Leave this window open. Press Ctrl+C to stop the demo.
"%runtime%" -m scripts.present
if errorlevel 1 goto :fail
exit /b 0
:setup
echo Check that 64-bit Python 3.12 with the py launcher is installed and you are online.
:fail
echo Check the error above and make sure port 8000 is free.
pause
exit /b 1
