@echo off
chcp 65001 >nul
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0标题界面试玩\launch.ps1" -Dialogue %*
if errorlevel 1 pause
