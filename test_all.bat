@echo off
cd /d "%~dp0"
python -m unittest -v test_analytics.py
python -m unittest -v test_business_logic.py
python test_io.py
pause
