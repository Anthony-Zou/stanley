@echo off
rem Double-click to start Stanley on Windows. The first time, it installs everything first.
setlocal
cd /d "%~dp0"
if not exist ".installed" (
  powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0install.ps1"
  if errorlevel 1 (
    echo.
    echo Setup did not finish. Fix the message above and double-click Stanley again.
    pause
    exit /b 1
  )
)
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0up.ps1"
if errorlevel 1 pause
