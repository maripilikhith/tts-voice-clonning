@echo off
cd /d "%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\launch_background_setup.ps1" -Task telugu
if errorlevel 1 pause
