@echo off
cd /d "%~dp0"
set PY=.venv\Scripts\python.exe
if not exist "%PY%" set PY=python
"%PY%" tools\build_package.py
if errorlevel 1 (
    pause
    exit /b 1
)
explorer "%~dp0dist"
pause
