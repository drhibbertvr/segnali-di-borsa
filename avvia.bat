@echo off
rem Aggiorna i dati e apre l'app su http://localhost:8000
cd /d "%~dp0"
python -m pip install -q -r requirements.txt
python pipeline\run.py
start http://localhost:8000
python -m http.server 8000 -d docs
