@echo off
setlocal
cd /d "%~dp0"
python bin\setup_github.py
pause
