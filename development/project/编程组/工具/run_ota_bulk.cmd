@echo off
rem OTA full-source bulk export + one meaningful verification.
rem Usage:
rem   run_bulk.cmd                 -> run bulk-20261031-01 (fresh run only)
rem   run_bulk.cmd bulk-YYYYMMDD-NN
rem   run_bulk.cmd --support-only bulk-20261031-01
rem Existing run ids are never overwritten by the pipeline.
setlocal
set "H=E:\ZCode Workspace\Galgame\子代理工作区\ISSUE-20261011-02\dispatch-20261031-node6-ota-bulk"
set "PY=E:\Tools\Python\python.exe"
if "%~1"=="--support-only" goto support
if "%~1"=="" (set "RUN=bulk-20261031-01") else (set "RUN=%~1")

"%PY%" -X utf8 -B "%H%\ota_bulk_pipeline.py" --run-id "%RUN%"
if errorlevel 1 exit /b %errorlevel%
"%PY%" -X utf8 -B "%H%\verify_ota_bulk.py" --run-id "%RUN%" --timeout 45
exit /b %errorlevel%

:support
if "%~2"=="" (echo [run_bulk] support-only needs a run id & exit /b 2)
"%PY%" -X utf8 -B "%H%\ota_bulk_pipeline.py" --run-id "%~2" --support-only
exit /b %errorlevel%
