@echo off
REM Daily loop: research (if stale) + produce one video + learning update.
REM Schedule with Windows Task Scheduler. Approvals stay manual: python run.py approve
cd /d "%~dp0"
call .venv\Scripts\activate.bat
python run.py loop >> logs_daily.txt 2>&1
python run.py learn >> logs_daily.txt 2>&1
