# Project: Smart Health Data Mapping (START Hack 2026 / epaCC)

## Tech Stack
- **Frontend:** React + Vite (JavaScript/JSX), in `frontend/`
- **Backend:** Django REST Framework, in `backend/`
- **Database:** SQLite3 (default Django db.sqlite3)
- **Python env:** `backend/.venv` — always use `backend/.venv/bin/python`, never activate

## Source Data
- All challenge data lives in `source/` — treat as read-only reference
- See `source/Challenge.md` and `source/Hack2026_README.md` for challenge specs

## Development Rules
- After writing or editing any code file, immediately check it for syntax errors
- If a bug or error is found, fix it before moving on — do not leave broken code
- Write clean, minimal code — no over-engineering, no unnecessary abstractions
- Keep functions small and focused
- Test as you go — after implementing a feature, verify it works

## Commands
- Frontend dev: `cd frontend && npm run dev`
- Backend dev: `cd backend && .venv/bin/python manage.py runserver`
- Django migrations: `cd backend && .venv/bin/python manage.py makemigrations && .venv/bin/python manage.py migrate`
- Install Python deps: `cd backend && .venv/bin/pip install <package>`
- Install JS deps: `cd frontend && npm install <package>`

## Code Quality
- Python: use ruff for linting/formatting (`backend/.venv/bin/ruff check --fix` and `backend/.venv/bin/ruff format`)
- JS/JSX: use prettier for formatting
- Fix all errors and warnings before considering a task complete
- No unused imports, no dead code

## Git
- No Co-Authored-By lines in commits
- Write concise commit messages focused on the "why"
- Don't commit secrets, .env files, db.sqlite3, or large data files
