@echo off
rem OTA long-tail audio resource-consumption family (op119 SE lane playback).
rem Usage:
rem   run_family.cmd build     build 3 muted test candidates + 1 normal candidate
rem   run_family.cmd contract  re-derive op119 contract + support delta
rem   run_family.cmd verify    run the muted source/stop/override checks
rem   run_family.cmd           contract + verify
rem Existing candidates are never overwritten; use build_candidate.py
rem --candidate-dir <new path> for a fresh run.
setlocal
set "H=E:\ZCode Workspace\Galgame\子代理工作区\ISSUE-20261011-02\dispatch-20261101-node6-ota-extended-audio"
set "PY=E:\Tools\Python\python.exe"
if "%~1"=="build" goto build
if "%~1"=="contract" goto contract
if "%~1"=="verify" goto verify
goto default

:build
for %%C in (op119_14_1b op119_42_3 op119_51_1) do (
  "%PY%" -X utf8 -B "%H%\build_candidate.py" --case %%C --mute --test --timeout 20
  if errorlevel 1 exit /b 1
)
"%PY%" -X utf8 -B "%H%\build_candidate.py" --case op119_14_1b --build-only
if errorlevel 1 exit /b 1
exit /b 0

:contract
"%PY%" -X utf8 -B "%H%\inspect_audio_contract.py"
exit /b %errorlevel%

:verify
"%PY%" -X utf8 -B "%H%\verify_audio_families.py" --timeout 20
exit /b %errorlevel%

:default
call :contract
if errorlevel 1 exit /b 1
call :verify
exit /b %errorlevel%
