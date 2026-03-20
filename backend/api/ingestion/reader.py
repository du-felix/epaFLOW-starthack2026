"""File reading: CSV (with separator sniffing), XLSX, PDF."""
import csv
import io
import re

import pandas as pd

# epaAC dual-header patterns (row 1 of the clinic_3 CSV format)
_EI_RE          = re.compile(r'^(E[02])_I_(\d+)',      re.IGNORECASE)  # E2_I_226
_ZWRT_RE        = re.compile(r'^ZWrt_(E[02])_I_(\d+)', re.IGNORECASE)  # ZWrt_E2_I_167
_ZDAT_RE        = re.compile(r'^ZDat_(E[02])_I_(\d+)', re.IGNORECASE)  # ZDat_E2_I_167
# Finds ALL E[02]_I_NNN codes anywhere in a cell (for parenthetical extraction)
_EI_FINDALL_RE  = re.compile(r'(E[02])_I_(\d+)',        re.IGNORECASE)


def _norm_epaac_col(raw, fallback=''):
    """Normalise a single epaAC dual-header cell to a column name.

    Handles patterns found in row 1:
      E2_I_226                        → 'e2i226'
      E0_I_009 (E0_I_0161)(STRING)    → 'e0i009'   (primary E[02] code used)
      E2_I_222 (E3_I_0889)(STRING)    → 'e2i222'   (E3 ignored, primary used)
      ZWrt_E2_I_167                   → 'zwrt_e2i167'
      ZDat_E2_I_167                   → 'zdat_e2i167'

    Duplicate primary codes are deduplicated by the caller (_build_dual_header_cols).

    Falls back to lowercased `fallback` (the German row-0 label) or empty string.
    """
    s = str(raw).strip()

    # ZWrt / ZDat: handled before general E_I check
    m = _ZWRT_RE.match(s)
    if m:
        prefix = m.group(1).lower().replace('_', '')
        return f'zwrt_{prefix}i{m.group(2)}'
    m = _ZDAT_RE.match(s)
    if m:
        prefix = m.group(1).lower().replace('_', '')
        return f'zdat_{prefix}i{m.group(2)}'

    # Extract the FIRST E[02]_I_NNN code (primary identifier)
    all_codes = _EI_FINDALL_RE.findall(s)
    if not all_codes:
        return str(fallback).strip().lower() if str(fallback).strip() else ''

    first = all_codes[0]
    prefix = first[0].lower().replace('_', '')
    return f'{prefix}i{first[1]}'


def _build_dual_header_cols(raw_df):
    """Build normalised column names from a raw dual-header DataFrame.

    raw_df must have at least 3 rows:
      row 0 — German verbose labels
      row 1 — epaAC codes (E_I / ZWrt / ZDat)
      row 2+ — actual data

    Returns (new_columns_list, data_df) or (None, None) if the structure
    is not recognised (fewer than 40 % of row 1 cells contain known codes).
    """
    if len(raw_df) < 3:
        return None, None

    ei_row     = raw_df.iloc[1]
    german_row = raw_df.iloc[0]
    ncols      = len(ei_row)

    # Count how many cells in row 1 are recognisable epaAC codes
    hits = sum(
        1 for v in ei_row
        if _EI_FINDALL_RE.search(str(v).strip())
        or _ZWRT_RE.match(str(v).strip())
        or _ZDAT_RE.match(str(v).strip())
    )
    if hits < max(10, ncols * 0.4):
        return None, None

    seen = {}
    new_cols = []
    for i, (ei_val, de_val) in enumerate(zip(ei_row, german_row)):
        norm = _norm_epaac_col(ei_val, fallback=de_val) or f'col_{i}'
        # Deduplicate repeated codes: e0i009 → e0i009_2, e0i009_3, …
        if norm in seen:
            seen[norm] += 1
            norm = f'{norm}_{seen[norm]}'
        else:
            seen[norm] = 1
        new_cols.append(norm)

    data = raw_df.iloc[2:].copy()
    data.columns = new_cols
    return new_cols, data.reset_index(drop=True)


def parse_epaac_dual_header(source, sep=';'):
    """Public entry-point: detect and parse an epaAC dual-header CSV.

    `source` may be:
      - a file-system path (str / Path)  → reads with latin-1 fallback
      - a text string (decoded CSV text) → wraps in io.StringIO

    Returns a normalised DataFrame or None if the structure is not detected.
    """
    # Read into a raw header-less DataFrame
    def _try_parse(src):
        try:
            return pd.read_csv(src, sep=sep, dtype=str, header=None,
                               on_bad_lines='skip')
        except Exception:
            return None

    if isinstance(source, str) and '\n' in source:
        # Looks like text content, not a path
        raw = _try_parse(io.StringIO(source))
    else:
        raw = None
        for enc in ('utf-8', 'latin-1'):
            try:
                raw = pd.read_csv(str(source), sep=sep, dtype=str,
                                  header=None, encoding=enc,
                                  on_bad_lines='skip')
                break
            except Exception:
                pass

    if raw is None:
        return None

    _, data = _build_dual_header_cols(raw)
    return data


def _try_read_epaac_two_row(path, sep):
    """Internal helper used by _read_csv."""
    return parse_epaac_dual_header(path, sep=sep)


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
