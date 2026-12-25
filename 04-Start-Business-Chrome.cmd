@echo off
setlocal
set "CHROME=%ProgramFiles%\Google\Chrome\Application\chrome.exe"
if not exist "%CHROME%" set "CHROME=%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"
if not exist "%CHROME%" set "CHROME=%LOCALAPPDATA%\Google\Chrome\Application\chrome.exe"
if not exist "%CHROME%" (echo Chrome not found. & pause & exit /b 1)
set "PORT=9222"
set /p "PORT=CDP port [9222]: "
set "PROFILE=%LOCALAPPDATA%\ActivityWorkbench\Chrome"
set /p "PROFILE=Dedicated profile directory [%PROFILE%]: "
powershell -NoProfile -Command "$p=0; if(-not [int]::TryParse($env:PORT,[ref]$p) -or $p -lt 1024 -or $p -gt 65535){exit 2}; if(-not [IO.Path]::IsPathRooted($env:PROFILE)){exit 2}; $d=[IO.Path]::GetFullPath($env:PROFILE).TrimEnd('\'); $normal=Join-Path $env:LOCALAPPDATA 'Google\Chrome\User Data'; if($d -eq $normal -or $d.StartsWith($normal+'\',[StringComparison]::OrdinalIgnoreCase)){exit 2}; if(Get-NetTCPConnection -LocalPort $p -State Listen -ErrorAction SilentlyContinue){exit 3}"
if errorlevel 1 (echo Invalid profile or port already in use. Check existing Chrome; do not start a duplicate. & pause & exit /b 1)
start "" "%CHROME%" --remote-debugging-address=127.0.0.1 --remote-debugging-port=%PORT% --user-data-dir="%PROFILE%" about:blank
echo Complete official login manually, then connect Workbench to the same port.
pause
