#!/bin/sh
# Aggiorna i dati e apre l'app su http://localhost:8000
cd "$(dirname "$0")"
python3 -m pip install -q -r requirements.txt
python3 pipeline/run.py
echo "Apri http://localhost:8000 nel browser (Ctrl+C per fermare)"
python3 -m http.server 8000 -d docs
