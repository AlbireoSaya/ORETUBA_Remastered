@echo off
rem OTA batch-58 op113 completion: build/contract/verify only.
rem There is deliberately NO run target: no TVP, desktop, window, scene,
rem GUI input or audio device is started by this script.
setlocal
set "PYTHON=E:\Tools\Python\python.exe"
set "HERE=%~dp0"
if "%~1"=="" goto verify
if /I "%~1"=="build" goto build
if /I "%~1"=="contract" goto contract
if /I "%~1"=="verify" goto verify
echo usage: run_ota_audio_completion.cmd [build^|contract^|verify]
exit /b 2

:build
"%PYTHON%" -X utf8 -B "%HERE%build_ota_audio_completion_candidate.py" --build-only
exit /b %errorlevel%

:contract
"%PYTHON%" -X utf8 -B "%HERE%inspect_ota_audio_completion_contract.py"
exit /b %errorlevel%

:verify
"%PYTHON%" -X utf8 -B "%HERE%verify_ota_audio_completion.py"
exit /b %errorlevel%
