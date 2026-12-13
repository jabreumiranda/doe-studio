@echo off
rem Fallback opener (also used from the command line).
setlocal
cd /d "%~dp0"
if "%~1"=="" (
    echo Uso: Abrir_Doestudio.bat caminho\arquivo.doestudio
    echo Se o duplo clique nao funcionar, execute Associar_Extensao_Doestudio.bat
    pause
    exit /b 1
)
if not exist "%~1" (
    echo Arquivo nao encontrado: %~1
    pause
    exit /b 1
)
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0Abrir_Doestudio.ps1" "%~f1"
exit /b %ERRORLEVEL%
