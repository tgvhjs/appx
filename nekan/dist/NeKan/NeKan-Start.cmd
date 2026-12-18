@echo off
rem NeKan launcher - double-click this file to start NeKan.
if not exist "%~dp0NeKan.ps1" (
  echo NeKan.ps1 was not found next to this file.
  echo Extract the whole zip file first, then run NeKan-Start.cmd from that folder.
  pause
  exit /b 1
)
start "NeKan" powershell.exe -NoProfile -STA -ExecutionPolicy Bypass -File "%~dp0NeKan.ps1" %*
