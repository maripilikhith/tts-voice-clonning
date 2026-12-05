@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" "scripts\setup_volt.py"
if errorlevel 1 (echo Setup did not finish. Run this file again to resume.)
pause
