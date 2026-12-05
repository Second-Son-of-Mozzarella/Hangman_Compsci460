@echo off
setlocal
cd /d "%~dp0.."

if /I "%~1"=="nogui" (
    python -m Server.Main.Server
) else (
    start "" pythonw "%~dp0GUI\run_all.pyw"
)

exit /b %errorlevel%
