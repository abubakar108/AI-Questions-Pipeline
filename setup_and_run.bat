@echo off
REM BilNow AI reach test - one-time setup, weekly schedule, and a first run now.
setlocal
cd /d "%~dp0"

call :findpy
if not defined PY (
  echo [0/3] Python is not installed. Downloading the official installer from python.org...
  powershell -NoProfile -ExecutionPolicy Bypass -Command "[Net.ServicePointManager]::SecurityProtocol='Tls12'; Invoke-WebRequest -UseBasicParsing 'https://www.python.org/ftp/python/3.12.10/python-3.12.10-amd64.exe' -OutFile (Join-Path $env:TEMP 'python-installer.exe')"
  if not exist "%TEMP%\python-installer.exe" goto :nopython
  echo       Installing Python for your user only - this takes 1-2 minutes, no window will appear...
  start "" /wait "%TEMP%\python-installer.exe" /quiet InstallAllUsers=0 PrependPath=1 Include_launcher=0 Include_test=0 "TargetDir=%LOCALAPPDATA%\Programs\Python\Python312"
  del "%TEMP%\python-installer.exe" >nul 2>nul
  call :findpy
  if not defined PY goto :nopython
)
echo Using Python: %PY%

echo [1/3] Installing the browser automation and Excel libraries...
%PY% -m pip install --upgrade playwright openpyxl
if errorlevel 1 goto :fail
%PY% -m playwright install chromium
if errorlevel 1 goto :fail

echo [2/3] Scheduling the test for Mondays at 6:50 PM.
echo       If the PC is off then, it runs as soon as the PC is next on.
set "RUNBAT=%~dp0run_test.bat"
set "RUNDIR=%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -Command "$a = New-ScheduledTaskAction -Execute $env:RUNBAT -WorkingDirectory $env:RUNDIR; $t = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday -At '6:50PM'; $s = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 3); Register-ScheduledTask -TaskName 'BilNow AI Reach Test' -Action $a -Trigger $t -Settings $s -Force | Out-Null"
if errorlevel 1 (
  echo PowerShell scheduling failed; using the basic Windows scheduler instead.
  echo A missed Monday will NOT catch up - double-click run_test.bat on those days.
  schtasks /Create /F /TN "BilNow AI Reach Test" /SC WEEKLY /D MON /ST 18:50 /TR "\"%RUNBAT%\""
)

echo [3/3] Running the test now.
call "%~dp0run_test.bat"
exit /b 0

:findpy
REM Real Python only - the Microsoft Store shortcut "python" fails --version.
set "PY="
if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" set "PY="%LOCALAPPDATA%\Programs\Python\Python312\python.exe"" && goto :eof
for /d %%D in ("%LOCALAPPDATA%\Programs\Python\Python3*") do if exist "%%D\python.exe" set "PY="%%D\python.exe""
if defined PY goto :eof
py -3 --version >nul 2>nul && set "PY=py -3" && goto :eof
python --version >nul 2>nul && set "PY=python" && goto :eof
goto :eof

:nopython
echo.
echo Python could not be installed automatically (your PC may block installs).
echo   1. A python.org page will open. Click "Download Python 3" and run it.
echo   2. On the first screen TICK "Add python.exe to PATH", then "Install Now".
echo   3. Double-click setup_and_run.bat again.
echo If installs are blocked on your laptop, ask IT (itsupport@bilnow.com) to install Python 3.12.
start "" https://www.python.org/downloads/windows/
pause
exit /b 1

:fail
echo Setup failed. Check your internet connection and run this file again.
pause
exit /b 1
