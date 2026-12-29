@echo off
setlocal
powershell.exe -NoProfile -File "%~dp0install.ps1" -Update
set "result=%errorlevel%"
pause
exit /b %result%
