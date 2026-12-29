@echo off
setlocal
call "%~dp0local-env.cmd" || exit /b 1
".venv\Scripts\python.exe" -u %*
