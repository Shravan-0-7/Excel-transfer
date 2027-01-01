# DataForge — Excel to Database

DataForge is a Flask-based web application that converts Excel-style tabular data into MySQL database tables. It allows users to create, view, export, delete, and re-import database records through a simple web interface.

## Features

- Import tab-separated data copied directly from Excel.
- Automatically detect basic MySQL data types.
- Create MySQL tables with an automatically generated `Record_ID` primary key.
- View and manage database tables.
- Export database tables to Excel (`.xlsx`).
- Re-import previously exported Excel files.
- Maintain an import and activity history.
- Validate table and column names.
- Automated tests using Pytest.
- Code quality checks using Ruff.
- Continuous integration using GitHub Actions.

## Requirements

- Windows 10/11
- Python 3.10 or newer
- MySQL Community Server running locally
- MySQL user with permission to create databases and tables

## Setup

1. Extract this folder.
2. Install MySQL Community Server and ensure its service is running.
3. Copy `.env.example` to a new file named `.env`.
4. Edit `.env` and configure your MySQL credentials.
5. Double-click `run.bat`.
6. Open http://127.0.0.1:5000 in your browser.

### Manual Setup (PowerShell)

```powershell
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
# Edit .env before starting
python app.py
```

## How It Works

1. Copy tabular cells from Excel.
2. Paste the data into DataForge.
3. The first row is interpreted as column names.
4. DataForge detects basic data types and creates a MySQL table.
5. Manage tables through the My Tables section.
6. Export tables to Excel or re-import previously exported files.

## Testing

Run automated tests:

```powershell
python -m pytest -v
```

Run code quality checks:

```powershell
python -m ruff check app.py tests/test_app.py
```

## Project Structure

```text
DataForge/
├── .github/
│   └── workflows/
│       └── python-tests.yml
├── tests/
│   └── test_app.py
├── .env.example
├── .gitignore
├── app.py
├── pyproject.toml
├── requirements.txt
├── README.md
└── run.bat
```

## Important Notes

- Table and column names must start with a letter and contain only letters, numbers, and underscores.
- `Record_ID` is reserved by the application.
- Re-import expects an `.xlsx` file exported by DataForge, with the original `Record_ID` column and unchanged column names/order.
- Re-import updates matching existing rows; it does not add or delete rows.
- Do not expose the Flask development server to the public internet.

## Future Improvements

- User authentication and authorization.
- CSRF protection.
- Database migration support.
- Production-ready WSGI deployment.

## Disclaimer

DataForge is a college-project starter application and is not intended for production deployment without additional security and reliability improvements.
