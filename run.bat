@echo off
cd /d "%~dp0"
if not exist .venv py -3.10 -m venv .venv
call .venv\Scripts\activate.bat
pip install -r requirements.txt || exit /b 1
if not defined RCM_ADMIN_PASSWORD set /p RCM_ADMIN_PASSWORD=Set local admin password: 
if not defined RCM_ADMIN_PASSWORD exit /b 1
python seed.py || exit /b 1
python -m uvicorn enterprise:app --host 127.0.0.1 --port 8000
