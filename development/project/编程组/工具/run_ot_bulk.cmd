@echo off
setlocal EnableExtensions
rem Reproducible OT full-corpus bulk run.
rem Usage: run_bulk.cmd [run-id]
rem The run id is also the D output directory name; an existing non-empty run
rem is never overwritten.  Use a new id (for example ot-bulk-20261101-02) to
rem produce another immutable run.

set "PY=E:\Tools\Python\python.exe"
if not exist "%PY%" set "PY=python"

set "H=%~dp0"
set "RUN=%~1"
if "%RUN%"=="" set "RUN=ot-bulk-20261101-01"

echo [1/2] pipeline %RUN%
"%PY%" -B -X utf8 "%H%ot_bulk_pipeline.py" --run-id "%RUN%"
if errorlevel 1 (
  echo PIPELINE_FAILED %RUN%
  exit /b 1
)

echo [2/2] verify %RUN%
"%PY%" -B -X utf8 "%H%verify_ot_bulk.py" --run-id "%RUN%"
if errorlevel 1 (
  echo VERIFY_FAILED %RUN%
  exit /b 1
)

echo BULK_OK %RUN%
exit /b 0
