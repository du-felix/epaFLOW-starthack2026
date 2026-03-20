# Technical Architecture — Smart Health Data Mapping (epaCC)

> Developer reference. Covers the data pipeline internals, normalization algorithms, mapping strategy, validation system, and .bak extraction. Not a setup guide — see README for that.

---

## How Data Flows

```text
Upload (CSV / XLSX / PDF)
    │
    ▼
reader.py — parse file into raw DataFrame
    │
    ▼
schema.py — detect target table (fingerprint matching)
    │
    ▼
Column Mapping (4-tier chain, see below)
    │
    ▼
normalizer.py — normalize every cell in every row
    │
    ▼
Flag engine — tag rows with ERROR / WARNING / INFO
    │
    ▼
Session store (in-memory dict keyed by UUID)
    │
    ├── User edits cells / remaps columns → reflag
    │
    └── Export: clean CSV / mapped CSV / SQLite / ZIP
```

The pipeline (`pipeline.py`) does **no database writes** — it returns dicts.
`normalize_service.py` wraps the pipeline with session state for the UI.
`pipeline_db.py` / `clinic_pipeline.py` do the actual DB inserts (bulk, batched).

---

## File Parsing (`reader.py`)

### CSV

- `_sniff_separator()` tries `[',', ';', '\t', '|']` on line 1 and picks whichever yields the highest column count.
- Encoding: UTF-8 with Latin-1 fallback.
- If `has_real_headers()` returns False (e.g., all values are numeric), re-reads with `header=None` and assigns integer column indices.

### XLSX / XLS

- Reads with `openpyxl`.
- If the sheet looks like a single-column dump (CSV text pasted into Excel), `_rebuild_csv_in_excel()` re-joins cell values per row and re-parses.

### PDF

- `pdfplumber` extracts tables page-by-page.
- Fallback: `_parse_pdf_text()` scans raw text for `key: value` and `key = value` patterns to build a synthetic row dict.

---

## Table Detection (`schema.py`)

Each of the 7 target tables has a `fingerprint` — a set of canonical column names (and their known aliases):

```python
'import_labs_data':          {'sodium_mmol_l', 'na', 'crp', 'hb', 'potassium_mmol_l'}
'import_icd10_data':         {'primary_icd10_code', 'icd10_haupt', 'ops_codes'}
'import_device_motion_data': {'movement_index_0_100', 'bed_exit_detected_0_1'}
'import_ac_data':            {'e0i001', 'e2i001', 'e2i002', 'sid', 'sid_value'}
...
```

Detection: count how many file columns match each fingerprint (after alias normalisation). Highest match wins. Fallback: filename substring hints (`_labs`, `_medication`, `_device`, etc.).

---

## Column Mapping — 4-Tier Chain

Executed in order; each tier only handles columns the previous tier left unmapped.

### Tier 1 — Alias lookup (exact, case-insensitive)

`schema.py` maintains `TABLES[table]['aliases']`: a flat dict of 150+ strings → canonical field name.

Examples:

| Source column | Maps to |
| --- | --- |
| `na`, `natrium`, `Na_mmol/l` | `sodium_mmol_l` |
| `aufnahmedatum`, `admission` | `admission_date` |
| `fallnummer`, `case-nr`, `CASE-0135` | `case_id` |
| `hb`, `haemoglobin`, `Hb_g/dl` | `hemoglobin_g_dl` |

Aliases cover German medical terms, common abbreviations, clinic-variant short codes, and ICD-10 / OPS identifiers.

### Tier 2 — LLM semantic match (optional)

Fires only when Ollama is running locally **and** Tier 1 coverage < 50%.

`llm_service.semantic_column_match()` sends a structured prompt to DeepSeek R1 (14B preferred, 7B fallback):

- Input: unmapped source columns, unmapped target fields, table name
- Output: JSON `{source_col: {target: field_name, confidence: 0.0–1.0}}`

Mappings below a configurable confidence threshold are discarded (treated as unmapped). The pipeline is fully functional without Ollama — Tier 1 and Tier 3 handle everything offline.

### Tier 3 — Content inference (`infer_columns()`)

Examines actual cell values in the first N rows:

- Numeric values in `(100, 180)` → likely `sodium_mmol_l`
- Strings matching `HH|LL|H|L|N|A` → likely a flag column
- ISO-format strings → date/datetime field
- Integer-only column matching ID prefix patterns → `case_id` or `patient_id`

Returns fuzzy confidence per column. Assigned even at low confidence so every column has *some* mapping.

### Tier 4 — No-header fallback

If Tier 1-3 still leave > 80% unmapped, re-reads the file with `header=None`. First row becomes data row 0, columns become `[0, 1, 2, ...]`. Tier 3 then runs on positional inference.

---

## Data Normalization (`normalizer.py`)

Applied cell-by-cell during mapping. All functions return `None` on unparseable input — never raise.

### Null normalisation

These string values → `None`:

```text
'', 'nan', 'none', 'null', 'missing', 'unknown', 'unknow',
'n/a', 'na', '-', '--', '?', ' '
```

### case_id / patient_id (`parse_id()`)

Three-phase fallback:

1. **Strict** — strip known prefixes: `CASE-`, `PAT-`, `PID-`, `patientnr`, `enc`, etc. Extract trailing integer.
2. **Fuzzy** — if strict fails, strip all leading non-digit characters, extract first contiguous integer.
3. **Last-resort** — collect all digit characters in the string as a single integer.

Guard: if the result would be `0` but more digits follow a separator, the strict phase rejects it (prevents `CASE-0-068` → 0 instead of 68).

Result is always a Python `int` or `None`.

Examples:

| Input | Output |
| --- | --- |
| `CASE-0135` | 135 |
| `PAT0-068` | 68 |
| `patienrn034` (typo) | 34 |
| `pta-00046` (typo) | 46 |
| `135` | 135 |

### Date normalisation (`normalize_date()`)

Tries 13+ patterns in order (fastest / most common first):

```text
YYYY-MM-DD [HH:MM[:SS]]          ISO
DD.MM.YYYY [HH:MM[:SS]]          European
DD-Mon-YYYY / Mon DD YYYY        Month abbreviations (EN + DE)
YYYY-Mon-DD
YYYYMMDD, DD_MM_YYYY
DD/MM/YYYY, YYYY/MM/DD
```

Month name map covers both German (`jan`→01, `mär`→03, …) and English.
Two-digit years: `YY < 100` → `YY + 2000`.
Output always `YYYY-MM-DD HH:MM:SS`.

### Gender (`normalize_gender()`)

```python
'm', 'male', 'männlich', 'maennlich'  →  'M'
'f', 'female', 'weiblich'              →  'F'
'd', 'diverse', 'divers'               →  'D'
```

### Lab flags (`normalize_flag()`)

Valid set: `{H, L, N, A, ''}`. `HH` → `H`, `LL` → `L`. Anything else → `''`.

### epaAC values (`normalize_ac_value()`)

Takes the **last** underscore-separated segment: `00_04_09` → `9`.
Comma-decimal: `1,5` → `1.5`.
Strips leading zeros: `09` → `9`.

### Special characters (`strip_special()`)

Strips trailing occurrences of: `$ ^ @ # ß % & * ü ö ä`

---

## Row Flagging

Every normalised row gets a `flags` list and an `is_valid` boolean.

| Severity | Colour | Meaning |
| --- | --- | --- |
| ERROR | red | Row dropped from clean export — missing case_id / patient_id, or corrupt ID that couldn't be recovered |
| WARNING | orange | Row usable but suspicious — fuzzy ID match, date that required fallback parsing, out-of-range lab value |
| INFO | blue | Automatic decision logged — LLM-assisted mapping, last-occurrence dedup applied |

Flag subtypes: `missing_key_field`, `corrupt_date`, `corrupt_id`, `fuzzy_match`, `out_of_range`, `format_mismatch`, `kb_conflict`.

After a user edits a cell, `reflag()` re-runs the full flag engine on that table so flags stay accurate.

---

## epaAC Special Handling (5 Variants)

epaAC data arrives in two layouts:

### Wide format (epaAC-Data-2 through 5)

One row per patient assessment. ~235 columns named `E0I###` (demographics) and `E2I###` (assessment items). Standard Tier 1 alias mapping handles this directly.

### Long format (epaAC-Data-1)

One item per row. Columns: `FallID`, `PID`, `SID`, `SID_value` (plus metadata).

Detection: `_is_ac_long_format()` checks whether `sid` and `sid_value` are both present.

Pivot: `_pivot_ac_long_to_wide()` groups rows by `(FallID, PID)` and maps each `SID` integer to its canonical E0I/E2I field name via `get_sid_to_field_map()` (150 entries in `schema.py`).

Example SID mapping:

```text
41  → e0i001   (case identifier)
201 → e2i001   (mobility item)
205 → e2i005   (fall risk)
```

After pivoting, the result is a standard wide-format DataFrame and proceeds through the normal pipeline.

**Duplicate rule for epaAC**: last occurrence wins. If the same `case_id` appears twice, the later row replaces the earlier one. Implemented with `_LAST_OCCURRENCE_WINS` deduplication before DB insert.

---

## Multi-Clinic Harmonization (`clinic_pipeline.py`)

Input: `source/split_data_pat_case_altered/` — files named `clinic_N_type.ext`.

```text
clinic_1_labs.csv
clinic_2_medication.xlsx
clinic_3_device_motion.csv
clinic_4_nursing.pdf
...
```

Steps:

1. Scan directory, parse clinic number and data type from filename.
2. For each file: detect headers → map columns (4-tier) → normalize rows → bulk-insert.
3. Build `CaseClinicMap`: `(case_id, patient_id)` → `clinic_name`. Used for per-clinic analytics.
4. Accumulate `clinic_breakdown` stats (rows clean / corrupted per clinic).

The same 4-tier mapping chain runs independently per file, so a clinic with completely different column names (e.g., German-only headers) is handled the same way as one with standard names.

---

## SQL Server Backup Extraction (`bak_reader.py`)

The `.bak` file is a raw SQL Server database backup. There is no SQL Server installed — it is parsed directly as binary.

### Page structure

SQL Server stores data in 8192-byte pages. Each page has:

- Bytes 0–1: page type (data page = 0x01)
- Bytes 60–61: object ID (identifies which table the page belongs to)
- Bytes 22–23: slot count (number of rows on the page)
- Bytes 94–95: `pminlen` (fixed-width portion length of each row)

### Object → table mapping

Hardcoded from the known schema:

```python
224 → tbImportAcData
227 → tbImportLabsData
230 → tbImportIcd10Data
232 → tbImportDeviceMotionData
234 → tbImportDevice1HzMotionData
237 → tbImportMedicationInpatientData
240 → tbImportNursingDailyReportsData
```

### Row parsing

For each page:

1. Read slot array (2 bytes each, little-endian) to get row offsets.
2. At each row offset, read the null bitmap (1 bit per column, 8 columns per byte).
3. Read fixed-width columns first (`bigint` = 8 bytes, `int` = 4, `smallint` = 2, `datetime` = 8, `numeric` = variable).
4. Read variable-length `nvarchar` columns using the variable-length column offset array at end of row.

`datetime` decoding: SQL Server stores datetime as `(days since 1900-01-01, ticks)` where ticks are 1/300 second. Converted to Python `datetime`.

`numeric` decoding: 1-byte sign + data bytes at scale=3.

### Schema source

Column definitions are parsed at runtime from `source/DB/CreateImportTables.sql` via regex — not hardcoded column lists. Adding a new column to the SQL schema file is all that's needed to extract it.

---

## Validation System (`validate_service.py`)

Four independent tests:

### 1. Pipeline test (clean files)

- Run `source/Endtestdaten_ohne_Fehler_/` through the pipeline.
- Measure: table detection accuracy, mapping coverage (columns mapped / total), field population rate, normalization success rate.
- No DB write — in-memory comparison.

### 2. Checkdata vs .bak comparison

- `source/Checkdata/` contains reference CSVs extracted from the SQL Server backup.
- Run those CSVs through the pipeline → normalize → export to SQLite.
- Field-by-field diff against `.bak`-extracted rows via `bak_reader.py`.
- Reports: discrepancy count per field, total match %.

### 3. Round-trip test

- Take clean files, inject the errors from `Endtestdaten_mit_Fehlern_/`.
- Run through pipeline.
- Compare recovered values against original clean values.
- Accuracy = `correctly_recovered_cells / total_cells`.

### 4. Cross-validation

- Ground truth: mandatory fields (case_id, patient_id) present in all rows.
- Join integrity: every case_id in labs/device/medication tables has a corresponding row in case_data.
- Sanity bounds: age ∈ [0, 130], sodium ∈ [100, 180], dates not in the future.
- Returns scored pass/fail per check.

---

## Why This Is Not Hardcoded

| Concern | How It's Addressed |
| --- | --- |
| **Column names** | 150+ aliases + LLM semantic matching + content inference — any reasonable column name works |
| **File format** | Separator sniffing, encoding fallback, no-header detection, PDF table + text extraction |
| **ID formats** | 3-phase fuzzy `parse_id()` handles arbitrary prefix patterns, not just `CASE-NNNN` |
| **Date formats** | 13+ patterns tried in order; German + English month names |
| **epaAC layout** | Auto-detects long vs wide format; pivots long-format to wide at runtime |
| **Clinic naming** | Clinic number parsed from filename; data type detected from column fingerprint, not filename |
| **New tables** | Adding a table = add a `TABLES` entry in `schema.py` + a Django model + a migration |
| **New .bak schema** | Column list re-parsed from `CreateImportTables.sql` at runtime, not hardcoded |
| **Missing LLM** | All 4-tier mapping tiers except Tier 2 are fully offline; pipeline degrades gracefully |

---

## Key Files Quick Reference

| File | Responsibility |
| --- | --- |
| `api/ingestion/reader.py` | Parse CSV / XLSX / PDF → DataFrame |
| `api/ingestion/schema.py` | Table fingerprints, alias dict, SID→field map |
| `api/ingestion/normalizer.py` | All per-cell normalisation functions |
| `api/ingestion/pipeline.py` | Orchestrate read→detect→map→normalize→flag (no DB) |
| `api/ingestion/normalize_service.py` | Session management, interactive edit/reflag/export |
| `api/ingestion/clinic_pipeline.py` | Multi-clinic batch harmonization + DB insert |
| `api/ingestion/bak_reader.py` | Binary SQL Server .bak extraction |
| `api/ingestion/validate_service.py` | All 4 validation test implementations |
| `api/ingestion/llm_service.py` | Ollama integration (column match, nursing NLP, anomaly detection) |
| `api/models.py` | 12 Django models (7 data tables + audit + API keys + clinics) |
| `api/views.py` | 40+ REST endpoints |
| `frontend/src/components/ImportPipeline.jsx` | 4-step upload→review→map→export UI |
