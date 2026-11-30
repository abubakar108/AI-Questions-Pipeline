@echo off
REM Google AI Overviews only - extended 38 questions (Q13-Q50)
REM Re-running it continues: rows already answered today are skipped; blank or not-readable rows are asked again.
setlocal
cd /d "%~dp0.."
title BilNow AI reach test - Google AI Overviews only - extended 38 questions (Q13-Q50)
if not exist results mkdir results
set "PY="
if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" set "PY="%LOCALAPPDATA%\Programs\Python\Python312\python.exe""
if not defined PY py -3 --version >nul 2>nul && set "PY=py -3"
if not defined PY python --version >nul 2>nul && set "PY=python"
if not defined PY for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do if exist "%%D\python.exe" set "PY="%%D\python.exe""
if not defined PY (
  echo Python was not found. Double-click setup_and_run.bat first.
  pause
  exit /b 1
)
echo Google AI Overviews only - extended 38 questions (Q13-Q50)
echo Browser windows open and work by themselves. If you hear a BEEP, look at the window that
echo came to the front (Google CAPTCHA). Never sign in for the test. Close this window to stop.
echo.
%PY% ai_reach_test.py --set extended --platforms "Google AI Overviews"
echo.
echo Finished. Opening the results folder.
start "" "%~dp0..\results"
timeout /t 60
