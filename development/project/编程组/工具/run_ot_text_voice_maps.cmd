@echo off
setlocal
set "PY=E:\Tools\Python\python.exe"
if not exist "%PY%" set "PY=python"
set "T=%~dp0"
set "D59=D:\E盘暂存\codex借用\临时\bulk-source-library-production-20261101-59"

rem Materialize the already frozen 412-map run; this never re-exports source text.
"%PY%" -B -X utf8 "%T%build_ot_text_voice_maps.py" --dest "%D59%\data\ot_maps"
if errorlevel 1 exit /b 1

rem Assemble the explicit-host OT normal candidate.
"%PY%" -B -X utf8 "%T%build_ot_text_voice_maps_candidate.py" --candidate "%D59%\candidate\ot"
if errorlevel 1 exit /b 1

"%PY%" -B -X utf8 "%T%verify_ot_text_voice_maps.py" --map-root "%D59%\data\ot_maps"
exit /b %errorlevel%
