@echo off
setlocal
cd /d "%~dp0.."
python -m Server.Main.Server
@REM  if /I "%~1"=="nogui" (
@REM      python -m Server.Main.Server
@REM  ) else (
@REM      start "" pythonw "%~dp0GUI\run_all.pyw"
@REM  )
pause
exit /b %errorlevel%


