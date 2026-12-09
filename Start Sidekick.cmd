@echo off
setlocal
set "SIDEKICK_LAUNCHER=%~dp0sidekick\source\main.py"

if not exist "%SIDEKICK_LAUNCHER%" (
    echo Sidekick's launcher files are missing. Keep this start file in the repository folder.
    pause
    exit /b 1
)

python -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>nul
if not errorlevel 1 (
    python "%SIDEKICK_LAUNCHER%" %*
    goto finished
)

py -3 -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>nul
if not errorlevel 1 (
    py -3 "%SIDEKICK_LAUNCHER%" %*
    goto finished
)

echo Python 3.10 or later is required. Install it from python.org, then reopen this file.
pause
exit /b 1

:finished
set "SIDEKICK_EXIT=%ERRORLEVEL%"
if not "%SIDEKICK_EXIT%"=="0" pause
exit /b %SIDEKICK_EXIT%
