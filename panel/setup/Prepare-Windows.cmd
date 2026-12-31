@echo off
setlocal
"%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe" -NoLogo -NoProfile -File "%~dp0Prepare.ps1"
set "rc=%ERRORLEVEL%"
if not "%rc%"=="0" echo No READY message? See START-HERE.txt and keep the original EFI.
pause
exit /b %rc%
