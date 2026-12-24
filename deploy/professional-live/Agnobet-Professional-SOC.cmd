@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0"
"%~dp0app\python\python.exe" -B "%~dp0app\launch.py" %*
if errorlevel 1 (
  rem Opened by double click: keep the window so that the reason above can be read.
  if "%~1"=="" pause
  if "%~1"=="--desktop" pause
  exit /b 1
)
