@echo off
python "%~dp0desktop.py" install %*
exit /b %errorlevel%
