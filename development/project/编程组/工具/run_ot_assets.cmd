@echo off
setlocal EnableExtensions
rem Prepare the explicit OT demand asset selection, then run the one meaningful
rem self-check.  Existing prepared outputs are reused; nothing is overwritten.

set "PY=E:\Tools\Python\python.exe"
if not exist "%PY%" set "PY=python"
set "H=%~dp0"

echo [1/2] prepare selected assets
"%PY%" -B -X utf8 "%H%prepare_ot_assets.py"
if errorlevel 1 (
  echo PREPARE_FAILED
  exit /b 1
)

echo [2/2] verify resolver and private engine load
"%PY%" -B -X utf8 "%H%verify_ot_asset_resolver.py"
if errorlevel 1 (
  echo VERIFY_FAILED
  exit /b 1
)

echo ASSET_OK
exit /b 0
