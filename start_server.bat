@echo off
title MT5 Manager Server
cd /d %~dp0
echo Avvio MT5 Manager Server su http://localhost:8000 ...
.venv\Scripts\python.exe -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
pause
