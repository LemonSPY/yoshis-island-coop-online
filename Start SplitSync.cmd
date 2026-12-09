@echo off
setlocal
set "SIDEKICK_LAUNCHER=%~dp0sidekick\source\main.py"
set "SIDEKICK_GUI=0"
if /I "%~1"=="--gui" set "SIDEKICK_GUI=1"
set "SIDEKICK_ENV=%~dp0.sidekick-env\windows"
set "SIDEKICK_VENV=%SIDEKICK_ENV%\Scripts\python.exe"

if not exist "%SIDEKICK_LAUNCHER%" (
    echo SplitSync's launcher files are missing. Keep this start file in the repository folder.
    pause
    exit /b 1
)

python -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>nul
if not errorlevel 1 (
    set "SIDEKICK_PY=python"
    goto ready
)

py -3 -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>nul
if not errorlevel 1 (
    set "SIDEKICK_PY=py -3"
    goto ready
)

set "SIDEKICK_PY313=%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
if exist "%SIDEKICK_PY313%" goto installed
where winget.exe >nul 2>nul
if errorlevel 1 goto no_winget
echo Python is missing. SplitSync will install Python 3.13 for your Windows account using WinGet.
winget install --id Python.Python.3.13 --exact --source winget --scope user
if errorlevel 1 goto failed
if exist "%SIDEKICK_PY313%" goto installed
echo Python was installed. Close this window and reopen Start SplitSync to refresh PATH.
pause
exit /b 0

:installed
set SIDEKICK_PY="%SIDEKICK_PY313%"
goto ready

:no_winget
echo WinGet is unavailable. Install Python 3.10 or later from https://www.python.org/downloads/ and reopen SplitSync.
pause
exit /b 1

:ready
if "%SIDEKICK_GUI%"=="0" goto launch
%SIDEKICK_PY% -c "import PySide6.QtWidgets" >nul 2>nul
if not errorlevel 1 goto launch
if not exist "%SIDEKICK_VENV%" (
    echo Creating SplitSync's private Python environment...
    %SIDEKICK_PY% -m venv "%SIDEKICK_ENV%"
    if errorlevel 1 goto failed
)
"%SIDEKICK_VENV%" -c "import PySide6.QtWidgets" >nul 2>nul
if errorlevel 1 (
    echo Downloading the GUI dependencies from PyPI...
    "%SIDEKICK_VENV%" -m pip install -r "%~dp0sidekick\requirements-gui.txt"
    if errorlevel 1 goto failed
)
set SIDEKICK_PY="%SIDEKICK_VENV%"

:launch
%SIDEKICK_PY% "%SIDEKICK_LAUNCHER%" %*
goto finished

:failed
echo SplitSync setup could not finish. See the error above and run this file again.
pause
exit /b 1

:finished
set "SIDEKICK_EXIT=%ERRORLEVEL%"
if not "%SIDEKICK_EXIT%"=="0" pause
exit /b %SIDEKICK_EXIT%
