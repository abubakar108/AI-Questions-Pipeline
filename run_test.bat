@echo off
REM Runs the BilNow AI reach test. Double-click it any time, or Windows starts it
REM on Mondays at 6:50 PM (or as soon as the PC is next on, if it was off).
setlocal
cd /d "%~dp0"
title BilNow AI reach test - do not close this window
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

echo Running the AI reach test. Browser windows open and work by themselves.
echo If you hear a BEEP: look at the window that came to the front and solve the
echo CAPTCHA (Google) or sign in (Copilot/Perplexity). It waits 3 minutes for you.
echo Otherwise do not click in the windows. All platforms run at the same time; about 30-45 minutes.
echo.
%PY% ai_reach_test.py --set core --parallel %*
echo.
echo Finished. Opening the results folder.
start "" "%~dp0results"
timeout /t 60
