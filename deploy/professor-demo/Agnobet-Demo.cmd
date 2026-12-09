@echo off
setlocal
chcp 65001 >nul
title AgNobet - Guvenli yerel demo
if not exist "%~dp0demo\runtime\python.exe" (
  echo AgNobet Demo: Runtime eksik. ZIP dosyasinin tamamini bir klasore cikarin.
  pause
  exit /b 1
)
"%~dp0demo\runtime\python.exe" -B -X utf8 "%~dp0demo\demo_server.py" %*
set "agnobet_code=%errorlevel%"
if not "%agnobet_code%"=="0" pause
exit /b %agnobet_code%
