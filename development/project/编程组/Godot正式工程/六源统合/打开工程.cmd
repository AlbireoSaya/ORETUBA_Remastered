@echo off
setlocal
set "WINGLESS_EDITOR_HOME=%~dp0.editor-profile"
set "APPDATA=%WINGLESS_EDITOR_HOME%\Roaming"
set "LOCALAPPDATA=%WINGLESS_EDITOR_HOME%\Local"
set "TEMP=%WINGLESS_EDITOR_HOME%\Temp"
set "TMP=%TEMP%"
for %%D in ("%APPDATA%" "%LOCALAPPDATA%" "%TEMP%") do if not exist "%%~D" mkdir "%%~D"
start "" /D "%~dp0project" "%~dp0Godot\Godot_v4.7.2-stable_win64.exe" --editor --path "%~dp0project"
endlocal
