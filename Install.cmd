@echo off
setlocal
powershell.exe -NoProfile -File "%~dp0install.ps1" -Action install %*
set "result=%errorlevel%"
pause
exit /b %result%
