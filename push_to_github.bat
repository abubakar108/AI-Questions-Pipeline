@echo off
REM Pushes the pipeline CODE to GitHub (browser profiles and results are excluded by .gitignore).
REM First time: create an EMPTY PRIVATE repo on github.com, then paste its URL when asked.
setlocal
cd /d "%~dp0"
where git >nul 2>nul
if errorlevel 1 (
  echo Git was not found. Install it from git-scm.com, then reopen this file.
  pause
  exit /b 1
)
if not exist ".git" git init
git branch -M main

git config user.name >nul 2>nul
if errorlevel 1 call :askname
git config user.email >nul 2>nul
if errorlevel 1 call :askemail
git remote get-url origin >nul 2>nul
if errorlevel 1 call :askremote

git add -A
git status --short
git commit -m "AI reach test pipeline update %date%"
git push -u origin main
echo.
echo Done. If a GitHub sign-in window opened, sign in there with your own account.
pause
exit /b 0

:askname
set /p GN=Your name for commits: 
git config user.name "%GN%"
exit /b 0
:askemail
set /p GE=Your email for commits: 
git config user.email "%GE%"
exit /b 0
:askremote
set /p RURL=Paste the GitHub repo URL (e.g. https://github.com/you/bilnow-ai-reach-test.git): 
git remote add origin "%RURL%"
exit /b 0
