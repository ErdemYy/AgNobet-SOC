@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0"
"%~dp0app\python\python.exe" -B "%~dp0app\launch.py" %*
if errorlevel 1 (
  echo AgNobet Professional SOC acilamadi.
  exit /b 1
)
