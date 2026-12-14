@echo off
rem DoE Studio — Windows launcher.
rem Diagnostics: set DOE_CHECK_ONLY=1 (report the environment only) or DOE_DRY_RUN=1 (prepare
rem the environment without opening the app). DOE_VENV changes the environment folder (default .venv).
setlocal
cd /d "%~dp0"
if not defined DOE_VENV set "DOE_VENV=.venv"
set "VPY=%DOE_VENV%\Scripts\python.exe"
set "RECREATED=0"

call :check
if "%DOE_CHECK_ONLY%"=="1" (
    echo ENV_%STATUS%
    exit /b 0
)
if "%STATUS%"=="OK" goto run
if "%STATUS%"=="INCOMPLETE" goto install

:recreate
if "%RECREATED%"=="1" goto fail
set "RECREATED=1"
call :find_python
if not defined SYSPY goto nopython
echo Setting up the DoE Studio environment, please wait a few minutes...
if exist "%DOE_VENV%" rmdir /s /q "%DOE_VENV%"
%SYSPY% -m venv "%DOE_VENV%"
if errorlevel 1 goto fail

:install
echo Installing dependencies...
"%VPY%" -m pip install --disable-pip-version-check -r requirements.txt -c constraints.txt
call :check
if "%STATUS%"=="OK" goto run
goto recreate

:run
if "%DOE_DRY_RUN%"=="1" (
    echo READY
    exit /b 0
)
rem Args after -- are forwarded to app.py (e.g. a .doestudio path for double-click / CLI open).
"%VPY%" -m streamlit run app.py --browser.gatherUsageStats false -- %*
rem Pause only when launched alone (interactive). Skip when opening a project file.
if "%~1"=="" pause
exit /b 0

:check
set "STATUS=MISSING"
if not exist "%VPY%" exit /b 0
rem Exit codes are compared exactly: a missing DLL gives a negative code that "if errorlevel 1" would miss.
"%VPY%" -c "import sys" >nul 2>&1
if not "%ERRORLEVEL%"=="0" (
    set "STATUS=BROKEN"
    exit /b 0
)
"%VPY%" tools\check_env.py
set "RC=%ERRORLEVEL%"
set "STATUS=BROKEN"
if "%RC%"=="0" set "STATUS=OK"
if "%RC%"=="3" set "STATUS=INCOMPLETE"
exit /b 0

:find_python
set "SYSPY="
for %%V in (3.14 3.13 3.12) do (
    if not defined SYSPY (
        py -%%V -c "import sys" >nul 2>&1 && set "SYSPY=py -%%V"
    )
)
if defined SYSPY exit /b 0
python -c "import sys; sys.exit(0 if sys.version_info >= (3, 12) else 1)" >nul 2>&1 && set "SYSPY=python"
exit /b 0

:nopython
echo Python 3.12 or newer not found.
echo Install from: https://www.python.org/downloads/windows/  (tick "Add python.exe to PATH")
pause
exit /b 1

:fail
echo Could not set up the environment. Check the internet connection and try again; if it persists, delete the
echo %DOE_VENV% folder.
pause
exit /b 1
