"""File reading: CSV (with separator sniffing), XLSX, PDF."""
import csv
import io

import pandas as pd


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
    """Read CSV with auto-detected separator."""
    sep = _sniff_separator(path)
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
    """Read XLSX file."""
    try:
        df = pd.read_excel(path, dtype=str, engine='openpyxl')
        # Handle CSV-in-Excel (all data in one column)
        if len(df.columns) == 1 and ',' in str(df.columns[0]):
            raw = pd.read_excel(path, dtype=str, engine='openpyxl', header=None)
            text = '\n'.join(raw.iloc[:, 0].astype(str).tolist())
            df = pd.read_csv(io.StringIO(str(df.columns[0]) + '\n' + text), dtype=str)
        return df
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
    return pd.DataFrame()


def _sniff_separator(path):
    """Auto-detect CSV separator (comma, semicolon, tab, pipe)."""
    try:
        with open(path, 'r', encoding='utf-8', errors='replace') as f:
            sample = f.read(4096)
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=',;\t|')
            return dialect.delimiter
        except csv.Error:
            pass
        # Fallback: count occurrences
        for sep in [';', '\t', ',', '|']:
            if sample.count(sep) > sample.count('\n'):
                return sep
    except Exception:
        pass
    return ','
