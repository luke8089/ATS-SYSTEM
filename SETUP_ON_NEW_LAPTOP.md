# ATS Setup on a New Laptop

This file lists everything required to run this project after transferring it to another laptop.

## 1) What must be installed

- Python 3.10+ (recommended: Python 3.11)
- MySQL Server 8.x (or compatible MySQL/MariaDB server)
- Internet connection on first run (Tailwind CSS is loaded from CDN in templates)

## 2) Copy the project correctly

- Copy the whole `ATS` folder to the new laptop.
- Do **not** copy `.venv` (it is machine-specific and ignored already).
- If you need previously uploaded CV files, copy the `uploads/` folder manually (it is ignored by git).

## 3) Create and activate virtual environment

From the project root:

### Windows PowerShell

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

### macOS/Linux

```bash
python3 -m venv .venv
source .venv/bin/activate
```

## 4) Install Python dependencies

```bash
pip install -r requirements.txt
python -m spacy download en_core_web_sm
```

`en_core_web_sm` is required because `nlp_processor.py` loads it at import time.

## 5) MySQL requirements

Current DB settings in `database.py` are:

- host: `localhost`
- user: `root`
- password: *(empty string)*
- database: `cv_analyzer`

So on the new laptop, either:

1. Configure MySQL root user to match this (no password), **or**
2. Update `DB_CONFIG` in `database.py` to your actual MySQL credentials.

## 6) Database initialization

You have 2 valid options:

- **Automatic (recommended):** run `app.py`; it calls `db.init_db()` and creates DB/tables automatically.
- **Manual:** execute `schema.sql` in MySQL first, then run app.

The app creates/uses these tables:

- `users`
- `candidates`
- `job_descriptions`
- `candidate_scores`

Default login user created by schema/init:

- Email: `admin@ats.com`
- Password: `admin123`

## 7) Start the app

From project root (with virtual environment active):

```bash
python app.py
```

Open:

- `http://127.0.0.1:5000` or `http://localhost:5000`

## 8) Important pre-run code check

Before running, fix this typo in `nlp_processor.py` if still present:

- `elif lower.endswith(".docx"):y`

It must be:

- `elif lower.endswith(".docx"):`

If the typo remains, the app will fail to start with a Python syntax/name error.

## 9) Quick verification checklist

- Virtual env active
- `pip install -r requirements.txt` completed
- `python -m spacy download en_core_web_sm` completed
- MySQL server running
- `database.py` credentials match your MySQL setup
- App starts with `python app.py`
- Login works with `admin@ats.com / admin123`
