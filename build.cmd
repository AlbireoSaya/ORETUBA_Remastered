@echo off
setlocal
python -B -X utf8 "%~dp0tools\build.py" %*
exit /b %errorlevel%
