@echo off
cd /d "%~dp0"
chcp 65001 >nul
if exist runtime\python.exe (
 runtime\python.exe verify.py %*
) else (
 .venv\Scripts\python.exe verify.py %*
)
pause
