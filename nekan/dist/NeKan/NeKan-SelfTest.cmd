@echo off
rem NeKan self test - checks that NeKan can run on this PC. Settings are not changed.
if not exist "%~dp0NeKan.ps1" (
  echo NeKan.ps1 was not found next to this file.
  pause
  exit /b 1
)
powershell.exe -NoProfile -STA -ExecutionPolicy Bypass -File "%~dp0NeKan.ps1" -SelfTest
echo.
pause
