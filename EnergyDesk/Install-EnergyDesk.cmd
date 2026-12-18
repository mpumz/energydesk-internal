@echo off
cd /d "%~dp0"
py -3 -m venv .venv
if errorlevel 1 goto failure
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto failure
.venv\Scripts\python.exe setup_app.py
if errorlevel 1 goto failure
echo.
echo Installation complete. Open LOCAL_LOGIN.txt for your login details.
echo Double-click Start-EnergyDesk.cmd to run the application.
pause
exit /b 0
:failure
echo Installation failed. Check the error above. Python 3.13 or newer is required.
pause
exit /b 1
