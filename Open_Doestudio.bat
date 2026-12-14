@echo off
rem Fallback opener (also used from the command line).
setlocal
cd /d "%~dp0"
if "%~1"=="" (
    echo Usage: Open_Doestudio.bat path\to\file.doestudio
    echo If double-click does not work, run Associate_Doestudio.bat
    pause
    exit /b 1
)
if not exist "%~1" (
    echo File not found: %~1
    pause
    exit /b 1
)
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0Open_Doestudio.ps1" "%~f1"
exit /b %ERRORLEVEL%
