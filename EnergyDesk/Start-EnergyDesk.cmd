@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe goto installfirst
.venv\Scripts\python.exe setup_app.py
if errorlevel 1 goto failure
start http://127.0.0.1:8765
echo EnergyDesk is running at http://127.0.0.1:8765
echo Keep this window open. Press Ctrl+C here to stop the application.
.venv\Scripts\python.exe server.py
if errorlevel 1 goto failure
exit /b 0
:installfirst
echo Run Install-EnergyDesk.cmd first, then open this file again.
pause
exit /b 1
:failure
echo Check the error above. If port 8765 is already in use, use the running app or close its old server window.
pause
exit /b 1
