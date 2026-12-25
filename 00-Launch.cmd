@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" goto install
if not exist "xlsx.full.min.js" goto install
if not exist "jszip.min.js" goto install
if not exist "echarts.min.js" goto install
if not exist ".venv\workbench-ready" goto install
goto launch
:install
call "%~dp0\01-Install.cmd" --auto
if errorlevel 1 goto fail
 echo ready>".venv\workbench-ready"
:launch
call "%~dp0\03-Start.cmd"
exit /b
:fail
echo Setup failed. Install Python 3.11 or 3.12 and Chrome, check network, then retry.
pause
exit /b 1
