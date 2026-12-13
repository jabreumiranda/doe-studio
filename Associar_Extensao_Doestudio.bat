@echo off
rem Associa .doestudio a este DoE Studio (usuario atual, sem admin).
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
    echo Python nao encontrado. Abra o DoE Studio uma vez com Iniciar_DoE.bat e tente de novo.
    echo Python not found. Start DoE Studio once with Iniciar_DoE.bat, then retry.
    pause
    exit /b 1
)

echo Registrando associacao .doestudio...
%PY% "%~dp0tools\associate_doestudio.py" register
set "RC=%ERRORLEVEL%"
echo.
if not "%RC%"=="0" (
    echo Falha no registro / registration failed.
    pause
    exit /b %RC%
)
echo.
echo Se o Windows ainda abrir no Chrome, faca UMA vez:
echo   botao direito no .doestudio - Abrir com - Escolher outro aplicativo
echo   - marque Sempre - Procurar... - selecione Abrir_Doestudio.bat
echo.
pause
exit /b 0
