@echo off
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0ui.ps1" -Mode baseline
if errorlevel 1 pause
