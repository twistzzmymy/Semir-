@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto deps
py -3.11 -m venv .venv
if not errorlevel 1 goto deps
py -3 -m venv .venv
if not errorlevel 1 goto deps
python -m venv .venv
if errorlevel 1 goto fail
:deps
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -X utf8 assets.py
if errorlevel 1 goto fail
".venv\Scripts\python.exe" -X utf8 selftest.py
if errorlevel 1 goto fail
echo Installation complete. Run 02-DingTalk.cmd, then 03-Start.cmd.
if /i not "%~1"=="--auto" pause
exit /b 0
:fail
echo Installation failed. Check Python 3.11 or 3.12, network and the message above.
if /i not "%~1"=="--auto" pause
exit /b 1
