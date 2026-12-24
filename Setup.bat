@echo off
setlocal
cd /d "%~dp0"
if exist runtime\python.exe goto portable
echo Setting up the source edition with Python 3.11 x64...
py -3.11 -m venv .venv || goto fail
.venv\Scripts\python.exe -m pip install -r requirements.txt || goto fail
.venv\Scripts\python.exe prepare.py || goto fail
:portable
call Start.bat
exit /b
:fail
echo Setup failed. Check Python 3.11 x64, the Python launcher and your internet connection.
pause
exit /b 1
