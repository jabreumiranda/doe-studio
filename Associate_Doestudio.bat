@echo off
rem Associate .doestudio with this DoE Studio (current user, no administrator).
setlocal
cd /d "%~dp0"

set "PY="
if exist "%~dp0.venv\Scripts\python.exe" set "PY=%~dp0.venv\Scripts\python.exe"
if not defined PY (
    py -3 -c "import sys" >nul 2>&1 && set "PY=py -3"
)
if not defined PY (
    python -c "import sys" >nul 2>&1 && set "PY=python"
)
if not defined PY (
    echo Python not found. Start DoE Studio once with Start_DoE.bat, then retry.
    pause
    exit /b 1
)

echo Registering the .doestudio association...
%PY% "%~dp0tools\associate_doestudio.py" register
set "RC=%ERRORLEVEL%"
echo.
if not "%RC%"=="0" (
    echo Registration failed.
    pause
    exit /b %RC%
)
echo.
echo If Windows still opens the file in Chrome, do this once:
echo   right-click the .doestudio file - Open with - Choose another app
echo   - tick Always - Browse... - select Open_Doestudio.bat
echo.
pause
exit /b 0
