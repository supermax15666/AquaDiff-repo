@echo off
cd /d "%~dp0\.."
echo Starting AquaDiff-Bench v1.1 Web Workbench...
python -m aquadiff.cli web
pause
