"""File reading: CSV (with separator sniffing), XLSX, PDF."""
import csv
import io
import re

import pandas as pd

# Matches the primary E_I code at the start of a header cell, e.g.:
#   'E2_I_226'  or  'E2_I_222 (E3_I_0889)(STRING)'
_EI_HEADER_RE = re.compile(r'^(E[02])_I_(\d+)', re.IGNORECASE)


def _normalize_ei_col(raw):
    """Normalise a dual-header E_I cell to a model field name.

    'E2_I_226'                      → 'e2i226'
    'E0_I_001 (E3_I_0889)(STRING)'  → 'e0i001'
    Returns None if no E_I code is present.
    """
    m = _EI_HEADER_RE.match(str(raw).strip())
    if not m:
        return None
    prefix = m.group(1).lower().replace('_', '')   # 'e2' or 'e0'
    return f'{prefix}i{m.group(2)}'


def _try_read_epaac_two_row(path, sep):
    """Try to read an epaAC CSV that has a two-row header structure.

    Row 0 — German verbose labels (used as pandas header by default)
    Row 1 — E_I codes (e.g. E2_I_226, E0_I_001)
    Row 2+ — Actual data

    Detects the structure by checking whether row 1 contains a majority
    of E_I-pattern cells.  If detected, returns a DataFrame whose columns
    are the normalised E_I names ('e2i226', 'e0i001', …).

    Returns None if the structure is not detected.
    """
    for enc in ('utf-8', 'latin-1'):
        try:
            raw = pd.read_csv(path, sep=sep, dtype=str, header=None,
                              encoding=enc, on_bad_lines='skip')
            break
        except Exception:
            raw = None
    if raw is None or len(raw) < 3:
        return None

    ei_row = raw.iloc[1]
    ei_hits = sum(1 for v in ei_row if _EI_HEADER_RE.match(str(v).strip()))
    # Require at least 10 E_I hits and ≥ 40% of columns
    if ei_hits < max(10, len(ei_row) * 0.4):
        return None

    german_row = raw.iloc[0]
    seen = {}
    new_cols = []
    for i, (ei_val, de_val) in enumerate(zip(ei_row, german_row)):
        norm = _normalize_ei_col(ei_val)
        if norm is None:
            # Fall back to the German label for this column
            norm = str(de_val).strip().lower() or f'col_{i}'
        # Deduplicate: e0i009_2, e0i009_3, … for repeated codes
        if norm in seen:
            seen[norm] += 1
            norm = f'{norm}_{seen[norm]}'
        else:
            seen[norm] = 1
        new_cols.append(norm)

    data = raw.iloc[2:].copy()
    data.columns = new_cols
    return data.reset_index(drop=True)


def read_file(path):
    """Read a file into a DataFrame (all columns as strings).

    Handles CSV (with auto-detected separator), XLSX, and PDF.
    Returns DataFrame or empty DataFrame on failure.
    """
    path_lower = str(path).lower()

    if path_lower.endswith('.xlsx') or path_lower.endswith('.xls'):
        return _read_excel(path)
    elif path_lower.endswith('.pdf'):
        return _read_pdf(path)
    else:
        return _read_csv(path)


def _read_csv(path):
    """Read CSV with auto-detected separator.

    Automatically detects the epaAC dual-header format (German labels in row 0,
    E_I codes in row 1) and normalises column names to 'e2i226' style when found.
    """
    sep = _sniff_separator(path)

    # Try dual-header detection first (epaAC Data-3 format)
    df2 = _try_read_epaac_two_row(path, sep)
    if df2 is not None:
        return df2

    try:
        return pd.read_csv(path, sep=sep, dtype=str, encoding='utf-8',
                           on_bad_lines='skip')
    except Exception:
        try:
            return pd.read_csv(path, sep=sep, dtype=str, encoding='latin-1',
                               on_bad_lines='skip')
        except Exception:
            return pd.DataFrame()


def _read_excel(path):
    """Read XLSX file.

    Handles "CSV-in-Excel" files where someone saved CSV text into a
    spreadsheet — all data ends up in one (or a few) columns as
    comma-separated strings.  We detect this and reconstruct the
    proper DataFrame from the raw cell text.
    """
    try:
        df = pd.read_excel(path, dtype=str, engine='openpyxl')

        # Detect CSV-in-Excel: first column header contains commas
        if ',' in str(df.columns[0]):
            df = _rebuild_csv_in_excel(path)

        return df
    except Exception:
        return pd.DataFrame()


def _rebuild_csv_in_excel(path):
    """Reconstruct a proper DataFrame from a CSV-in-Excel file."""
    raw = pd.read_excel(path, dtype=str, engine='openpyxl', header=None)

    # Join all columns per row (handles data that spilled into
    # multiple columns due to embedded commas in values)
    lines = []
    for _, row in raw.iterrows():
        parts = [
            str(v) for v in row.values
            if v is not None and str(v).strip() != 'nan'
        ]
        lines.append(','.join(parts))

    if not lines:
        return pd.DataFrame()

    text = '\n'.join(lines)
    try:
        return pd.read_csv(
            io.StringIO(text), dtype=str, on_bad_lines='skip'
        )
    except Exception:
        return pd.DataFrame()


def _read_pdf(path):
    """Read tables from PDF using pdfplumber."""
    try:
        import pdfplumber
    except ImportError:
        return pd.DataFrame()

    all_rows = []
    columns = None
    try:
        with pdfplumber.open(path) as pdf:
            for page in pdf.pages:
                for table in page.extract_tables():
                    if not table:
                        continue
                    if columns is None:
                        columns = [str(c).strip() if c else f'col_{i}'
                                   for i, c in enumerate(table[0])]
                        data_rows = table[1:]
                    else:
                        data_rows = table
                    for row in data_rows:
                        padded = list(row) + [''] * max(0, len(columns) - len(row))
                        all_rows.append(padded[:len(columns)])
    except Exception:
        return pd.DataFrame()

    if columns and all_rows:
        return pd.DataFrame(all_rows, columns=columns)

    # Fallback: parse structured text pages (e.g., nursing reports)
    return _parse_pdf_text(path)


def _parse_pdf_text(path):
    """Parse structured text PDF pages into a DataFrame.

    Extracts key-value pairs from each page using heuristic line parsing.
    Each page becomes one row.
    """
    import re
    try:
        import pdfplumber
    except ImportError:
        return pd.DataFrame()

    rows = []
    try:
        with pdfplumber.open(path) as pdf:
            for page in pdf.pages:
                text = page.extract_text()
                if not text:
                    continue
                row = {}
                report_lines = []
                in_report = False
                for line in text.split('\n'):
                    line = line.strip()
                    if not line:
                        continue
                    # Combined Date + Shift line
                    dm = re.match(
                        r'^Date\s*:\s*(\S+)\s+Shift\s*:\s*(.+)$', line, re.I)
                    if dm:
                        row['date'] = dm.group(1).strip()
                        row['shift'] = dm.group(2).strip()
                        in_report = False
                        continue
                    # Key: Value patterns
                    m = re.match(r'^(Date|Shift|Patient\s*ID|Case\s*ID|Ward)\s*:\s*(.+)$',
                                 line, re.IGNORECASE)
                    if m:
                        key = m.group(1).strip().lower().replace(' ', '_')
                        val = m.group(2).strip()
                        row[key] = val
                        in_report = False
                        continue
                    if line.lower() in ('report', 'patient information'):
                        in_report = line.lower() == 'report'
                        continue
                    if in_report or (not m and row and 'date' in row):
                        report_lines.append(line)
                if report_lines:
                    row['report_text'] = ' '.join(report_lines)
                if row:
                    rows.append(row)
    except Exception:
        return pd.DataFrame()

    if not rows:
        return pd.DataFrame()

    return pd.DataFrame(rows).fillna('')


def _sniff_separator(path):
    """Auto-detect CSV separator (comma, semicolon, tab, pipe).

    Uses the first line column count as ground truth — the separator
    that produces the most columns in line 1 wins.
    """
    try:
        with open(path, 'r', encoding='utf-8', errors='replace') as f:
            sample = f.read(8192)

        first_line = sample.split('\n')[0]

        # Pick the separator that splits the header into the most columns
        best_sep = ','
        best_count = 1
        for sep in [',', ';', '\t', '|']:
            count = first_line.count(sep) + 1
            if count > best_count:
                best_count = count
                best_sep = sep

        return best_sep
    except Exception:
        pass
    return ','
