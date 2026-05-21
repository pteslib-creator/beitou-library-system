@echo off
setlocal
cd /d "%~dp0"
python bin\update_github.py
pause
