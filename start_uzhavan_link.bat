@echo off
echo Starting Uzhavan Link AgriOS Server at http://127.0.0.1:8000 ...
cd /d "%~dp0backend"
start "" http://127.0.0.1:8000
python -m uvicorn main:app --host 127.0.0.1 --port 8000
