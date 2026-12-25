@echo off
rem Double-click to start CareerAtlas on this computer and open it in the browser.
rem Close this window (or press Ctrl+C) to stop it.
setlocal
title CareerAtlas server - close this window to stop
cd /d "%~dp0backend"
rem localhost, not 127.0.0.1: Google and GitHub sign-in are registered for this address
set "URL=http://localhost:8000"

if not exist ".venv\Scripts\python.exe" (
  echo The Python environment is missing. Open a terminal in the "backend" folder and run once:
  echo.
  echo     py -m venv .venv
  echo     .venv\Scripts\python -m pip install -r requirements.txt
  echo.
  pause
  exit /b 1
)

rem Already running? Then only open the page
curl.exe -s -m 5 "%URL%/api/health" 2>nul | findstr /c:"semanticEngine" >nul
if not errorlevel 1 (
  echo CareerAtlas is already running. Opening %URL%
  start "" "%URL%"
  exit /b 0
)
netstat -ano | findstr /r /c:":8000 .*LISTENING" >nul
if not errorlevel 1 (
  echo Another program is using port 8000. Close it, then start this again.
  pause
  exit /b 1
)

echo.
echo   Starting CareerAtlas... the browser opens when it is ready.
echo   Address:  %URL%
echo   To stop:  close this window
echo.
rem Waits in the background until the server answers (up to 90 seconds), then opens the browser
start "" /b powershell -NoProfile -Command "for($i=0;$i -lt 90;$i++){try{$null=Invoke-WebRequest -UseBasicParsing -TimeoutSec 5 '%URL%/api/health';Start-Process '%URL%';break}catch{Start-Sleep 1}}"
".venv\Scripts\python.exe" -m uvicorn app.main:app --host localhost --port 8000

echo.
echo The server has stopped. If you did not stop it, the reason is shown above.
pause
