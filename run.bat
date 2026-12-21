@echo off
cd /d "%~dp0"
start "" http://localhost:8000
python -m uvicorn server:app --port 8000
