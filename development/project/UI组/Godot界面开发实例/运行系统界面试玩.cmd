@echo off
chcp 65001 >nul
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0标题界面试玩\launch.ps1" -SystemPreview voice %*
set trial_exit=%errorlevel%
if not "%trial_exit%"=="0" pause
exit /b %trial_exit%
