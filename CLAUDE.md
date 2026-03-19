# Project: Smart Health Data Mapping (START Hack 2026 / epaCC)

## The Challenge

Build an intelligent application that takes raw healthcare data from multiple heterogeneous sources (CSV, Excel, PDF, free-text) and automatically maps/harmonizes it into the epaCC unified target database schema. The tool must:

1. **Ingest** data from any format (CSV, XLSX, PDF, free-text)
2. **Identify & align** columns/fields to the epaCC target schema automatically
3. **Transform** data into the unified target model (normalize case IDs, handle nulls, type-cast)
4. **Detect** anomalies, quality issues, and mapping errors
5. **Display** an interactive dashboard showing data origin, quality, completeness, alerts
6. **Allow** manual correction of mapping errors via the UI

Must be offline-capable (on-premises deployable). SQLite is fine.

## Target Database Schema (from source/DB/CreateImportTables.sql)

7 target tables that all ingested data must map into:

- **tbCaseData** — Patient/case master data (IDs, demographics, ICD, dates)
- **tbImportAcData** — epaAC care assessments (~188 columns, E0I/E2I item codes for mobility, fall risk, nutrition, pressure ulcers, etc.)
- **tbImportLabsData** — Lab results (15 parameters: sodium, potassium, creatinine, eGFR, glucose, Hb, WBC, platelets, CRP, ALT, AST, bilirubin, albumin, INR, lactate)
- **tbImportIcd10Data** — Diagnosis (ICD-10) and procedure (OPS) codes
- **tbImportDeviceMotionData** — Hourly aggregated motion/fall sensor data
- **tbImportDevice1HzMotionData** — Raw 1Hz accelerometer + pressure mat data
- **tbImportMedicationInpatientData** — Medication orders, changes, administrations
- **tbImportNursingDailyReportsData** — Free-text nursing shift notes

## Data Conventions

- **case_id formats:** CASE-0135, 0135, 135 → all normalize to integer 135
- **Null values:** NULL, Missing, unknow, NaN, N/A, whitespace → treat as NULL
- **Mandatory fields:** case_id and patient_id must exist, else drop the row
- **epaAC item codes:** E0I### = initial/demographic items, E2I### = assessment items
- **Duplicates in epaAC-Data-1:** last occurrence wins

## Source Data (in source/ — read-only)

- `Endtestdaten_ohne_Fehler_*` — Clean test data (ground truth)
- `Endtestdaten_mit_Fehlern_*` — Same data with intentional errors (for validation testing)
- `split_data_pat_case_altered/` — Multi-clinic splits (4 clinics, mixed CSV/XLSX/PDF)
- `DB/` — SQL Server schema + backup
- epaAC files come in 5 variants (different column layouts, some encrypted headers)

## Tech Stack
- **Frontend:** React + Vite (JavaScript/JSX), in `frontend/`
- **Backend:** Django REST Framework, in `backend/`
- **Database:** SQLite3 (default Django db.sqlite3)
- **Python env:** `backend/.venv` — always use `backend/.venv/bin/python`, never activate

## Commands
- Frontend dev: `cd frontend && npm run dev`
- Backend dev: `cd backend && .venv/bin/python manage.py runserver`
- Django migrations: `cd backend && .venv/bin/python manage.py makemigrations && .venv/bin/python manage.py migrate`
- Install Python deps: `cd backend && .venv/bin/pip install <package>`
- Install JS deps: `cd frontend && npm install <package>`

## Development Rules
- After writing or editing any code file, immediately check it for syntax errors
- If a bug or error is found, fix it before moving on — do not leave broken code
- Write clean, minimal code — no over-engineering, no unnecessary abstractions
- Keep functions small and focused
- Test as you go — after implementing a feature, verify it works

## Code Quality
- Python: use ruff for linting/formatting
- JS/JSX: use prettier for formatting
- Fix all errors and warnings before considering a task complete
- No unused imports, no dead code

## Git
- No Co-Authored-By lines in commits
- Write concise commit messages focused on the "why"
- Don't commit secrets, .env files, db.sqlite3, or large data files

## Judging Criteria
- Viability / business applicability — 25%
- Complexity & technical sophistication — 20%
- Feasibility & maturity level — 20%
- Creativity & innovation — 15%
- Design & usability — 10%
- Presentation quality — 10%
