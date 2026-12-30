@echo off
setlocal
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  py -3.10 -m venv .venv || exit /b 1
)
.venv\Scripts\python.exe -m pip install -r requirements.txt || exit /b 1
.venv\Scripts\python.exe bootstrap.py || exit /b 1
.venv\Scripts\python.exe -m uvicorn rcm_v2:app --host 127.0.0.1 --port 8000
