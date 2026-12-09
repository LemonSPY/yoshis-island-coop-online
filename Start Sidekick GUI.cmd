@echo off
call "%~dp0Start Sidekick.cmd" --gui %*
exit /b %ERRORLEVEL%
