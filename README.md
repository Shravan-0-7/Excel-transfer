# DataForge — Excel to Database

## Requirements
- Windows 10/11
- Python 3.10 or newer
- MySQL Community Server running locally
- MySQL user with permission to create a database and tables

## Setup
1. Extract this folder.
2. Install MySQL Community Server. Make sure its service is running.
3. Open this folder and copy `.env.example` to a new file named `.env`.
4. Edit `.env` and set `DB_PASSWORD` to your MySQL password. If your MySQL root account has no password, leave it blank.
5. Double-click `run.bat`. It creates a virtual environment, installs dependencies, creates the `dataforge_db` database and starts Flask.
6. Open http://127.0.0.1:5000 in your browser.

You can also run manually in PowerShell:
```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
# Edit .env before starting
python app.py
```

## How it works
- Paste tab-separated cells copied from Excel.
- The first row becomes column names.
- DataForge adds a `Record_ID` primary key automatically.
- The application infers basic MySQL types (BIGINT, DECIMAL, BOOLEAN, TEXT).
- My Tables lets you view, export, and delete tables.
- Import History lists create, export, re-import, and delete actions.
- Re-import expects an `.xlsx` file exported by DataForge, with the original `Record_ID` column and unchanged column names/order. It updates matching existing rows; it does not add or delete rows.

## Important
- Table and column names must start with a letter and contain only letters, numbers, and underscores.
- `Record_ID` is reserved by the application.
- Do not expose the Flask development server to the public internet.
- This is a college-project starter. For production use, add authentication, CSRF protection, stronger permissions, migrations, and a production WSGI server.
