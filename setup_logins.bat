@echo off
REM One-time: opens Copilot (Edge) and Perplexity (Chrome) in the script's own saved
REM windows so YOU can sign in and turn Perplexity memory off. Run again any time.
setlocal
cd /d "%~dp0"
set "PY="
if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" set "PY="%LOCALAPPDATA%\Programs\Python\Python312\python.exe""
if not defined PY py -3 --version >nul 2>nul && set "PY=py -3"
if not defined PY python --version >nul 2>nul && set "PY=python"
if not defined PY (
  echo Python was not found. Double-click setup_and_run.bat first.
  pause
  exit /b 1
)
%PY% ai_reach_test.py --setup
pause
