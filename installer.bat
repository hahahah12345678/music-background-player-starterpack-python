@echo off
echo Installing required packages...
pip install -r requirements.txt
echo.
echo Starting Background Music Player...
python main.py
pause
