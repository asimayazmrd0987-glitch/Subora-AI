@echo off
cd /d "%~dp0"
if exist runtime\pythonw.exe (
 start "" "runtime\pythonw.exe" "start.py"
) else if exist .venv\Scripts\pythonw.exe (
 start "" ".venv\Scripts\pythonw.exe" "start.py"
) else (
 call Setup.bat
)
