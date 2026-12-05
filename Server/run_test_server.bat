@echo off
setlocal
cd /d "%~dp0.."
python -m Server.Test.run_server_scenarios
exit /b %errorlevel%
