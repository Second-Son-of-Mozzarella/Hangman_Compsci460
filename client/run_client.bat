@echo off
setlocal
cd /d "%~dp0.."
python -m client
exit /b %errorlevel%