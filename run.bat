@echo off
cd /d "%~dp0"
if not exist .venv (
    python -m venv .venv
)
call .venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
if not exist .env (
    copy .env.example .env
    echo.
    echo Created .env. Edit it and enter your MySQL password, then run run.bat again.
    pause
    exit /b
)
python app.py
pause
