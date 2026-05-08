@echo off
echo Starting IoT Energy Monitoring System...
cd /d "%~dp0"
pip install -r requirements.txt
start "" "chrome.exe" "http://localhost:5000"
python app.py
