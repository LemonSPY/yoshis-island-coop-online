@echo off
call "%~dp0Start SplitSync.cmd" --gui %*
exit /b %ERRORLEVEL%
