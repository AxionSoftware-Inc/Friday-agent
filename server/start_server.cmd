@echo off
setlocal

rem Friday server launcher for Windows logon/startup.
set "AGENT_ROOT=F:\Agent app"
set "SERVER_ROOT=%AGENT_ROOT%\server"
set "PYTHON_EXE=C:\Python315\python.exe"

cd /d "%SERVER_ROOT%"

rem Do not start a second copy if the LAN server is already listening.
netstat -ano | findstr ":8080" | findstr "LISTENING" >nul
if not errorlevel 1 exit /b 0

set "PYTHONUNBUFFERED=1"
"%PYTHON_EXE%" "%SERVER_ROOT%\app.py" >> "%SERVER_ROOT%\server.log" 2>&1
