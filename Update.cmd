@echo off
setlocal
powershell.exe -NoProfile -File "%~dp0install.ps1" -Action update %*
set "result=%errorlevel%"
pause
exit /b %result%
