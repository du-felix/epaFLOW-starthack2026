"""Validation service: run ohneFehler files through the pipeline,
verify table detection, mapping coverage, normalization, and clean rate.
"""
import logging
import os

import pandas as pd

from .normalizer import normalize_row
from .schema import TABLES, detect_table, has_real_headers

logger = logging.getLogger(__name__)

# (filename, expected_table, key_field)
_OHNE_FEHLER_FILES = [
    ('synth_labs_1000_cases.csv', 'import_labs_data', 'case_id'),
    ('synth_labs_1000_cases.xlsx', 'import_labs_data', 'case_id'),
    ('synthetic_cases_icd10_ops.csv', 'import_icd10_data', 'case_id'),
    ('synthetic_device_motion_fall_data.csv', 'import_device_motion_data', 'patient_id'),
    ('synthetic_device_raw_1hz_motion_fall.csv', 'import_device_1hz_motion_data', 'patient_id'),
    ('synthetic_medication_raw_inpatient.csv', 'import_medication_inpatient_data', 'patient_id'),
    ('synthetic_nursing_daily_reports_en.csv', 'import_nursing_daily_reports_data', 'case_id'),
    ('epaAC-Data-1.csv', 'import_ac_data', 'case_id'),
    ('epaAC-Data-2.csv', 'import_ac_data', 'case_id'),
    ('epaAC-Data-3.csv', 'import_ac_data', 'case_id'),
    ('epaAC-Data-5.csv', 'import_ac_data', 'case_id'),
]


def _get_ohne_dir():
    from django.conf import settings
    source_dir = os.path.join(settings.BASE_DIR.parent, 'source')
    return os.path.join(source_dir, 'Endtestdaten_ohne_Fehler_ einheitliche ID')


def _read_csv_flexible(path):
    """Read CSV with auto-detected separator and encoding fallback."""
    with open(path, 'r', encoding='utf-8', errors='replace') as f:
        first_line = f.readline()
    sep = ','
    best = 1
    for s in [',', ';', '\t', '|']:
        c = first_line.count(s) + 1
        if c > best:
            best = c
            sep = s
    for enc in ('utf-8', 'latin-1'):
        try:
            return pd.read_csv(path, sep=sep, dtype=str, on_bad_lines='skip',
                               encoding=enc)
        except (UnicodeDecodeError, Exception):
            continue
    return pd.DataFrame()


def _read_file(path):
    if path.endswith('.xlsx') or path.endswith('.xls'):
        try:
            return pd.read_excel(path, dtype=str, engine='openpyxl')
        except Exception:
            return pd.DataFrame()
    return _read_csv_flexible(path)


def _run_pipeline_test(filepath, expected_table, key_field):
    """Run a single file through the pipeline and return metrics."""
    from .normalize_service import (
        _is_ac_long_format, _pivot_ac_long_to_wide, _get_column_mapping,
    )

    df = _read_file(filepath)
    if df.empty:
        return {'status': 'error', 'detail': 'Could not read file'}

    had_no_headers = False
    if not has_real_headers(df):
        if filepath.endswith('.xlsx') or filepath.endswith('.xls'):
            try:
                df = pd.read_excel(filepath, dtype=str, header=None,
                                   engine='openpyxl')
            except Exception:
                return {'status': 'error', 'detail': 'Failed re-read without headers'}
        else:
            with open(filepath, 'r', encoding='utf-8', errors='replace') as f:
                first_line = f.readline()
            sep = ','
            best = 1
            for s in [',', ';', '\t', '|']:
                c = first_line.count(s) + 1
                if c > best:
                    best = c
                    sep = s
            for enc in ('utf-8', 'latin-1'):
                try:
                    df = pd.read_csv(filepath, sep=sep, dtype=str, header=None,
                                     on_bad_lines='skip', encoding=enc)
                    break
                except Exception:
                    continue
        had_no_headers = True

    detected_table = detect_table(list(df.columns), df)
    table_correct = detected_table == expected_table

    if expected_table == 'import_ac_data' and _is_ac_long_format(df):
        df = _pivot_ac_long_to_wide(df)
        had_no_headers = False

    config = TABLES[expected_table]

    mapping, confidences, method = _get_column_mapping(
        df, expected_table, had_no_headers,
    )

    if not mapping:
        return {
            'status': 'error',
            'detail': 'No columns mapped',
            'table_detected': detected_table,
            'table_correct': table_correct,
        }

    all_target_fields = set(config.get('aliases', {}).values())
    mapped_fields = set(mapping.values())
    field_coverage = round(len(mapped_fields) / max(len(all_target_fields), 1) * 100, 1)
    source_coverage = round(len(mapping) / max(len(df.columns), 1) * 100, 1)

    total_rows = len(df)
    clean_rows = 0
    key_populated = 0

    for _, raw_row in df.iterrows():
        original = {col: str(val) if pd.notna(val) else ''
                    for col, val in raw_row.items()}
        normalized, is_valid, issues = normalize_row(original, mapping, config)

        kv = normalized.get(key_field)
        if kv is not None and str(kv).strip():
            key_populated += 1

        if kv is not None and (not isinstance(kv, str) or kv.strip()):
            clean_rows += 1

    clean_pct = round(clean_rows / total_rows * 100, 1) if total_rows else 0

    return {
        'status': 'ok',
        'table_detected': detected_table,
        'table_correct': table_correct,
        'mapping_method': method,
        'columns_mapped': len(mapping),
        'columns_total': len(df.columns),
        'field_coverage': field_coverage,
        'source_coverage': source_coverage,
        'total_rows': total_rows,
        'clean_rows': clean_rows,
        'clean_pct': clean_pct,
        'key_populated': key_populated,
        'had_no_headers': had_no_headers,
        'avg_confidence': round(
            sum(confidences.values()) / len(confidences), 3
        ) if confidences else 0,
    }


def run_validation():
    """Run pipeline tests on ohneFehler files and return results."""
    ohne_dir = _get_ohne_dir()

    tests = []

    for filename, expected_table, key_field in _OHNE_FEHLER_FILES:
        filepath = os.path.join(ohne_dir, filename)
        if not os.path.isfile(filepath):
            tests.append({
                'file': filename,
                'table': expected_table,
                'status': 'skip',
                'detail': 'File not found',
            })
            continue

        try:
            result = _run_pipeline_test(filepath, expected_table, key_field)
        except Exception as e:
            logger.exception('Pipeline test failed for %s', filename)
            result = {'status': 'error', 'detail': str(e)[:200]}

        result['file'] = filename
        result['table'] = expected_table
        tests.append(result)

    ok = [t for t in tests if t.get('status') == 'ok']
    summary = {
        'total': len(tests),
        'ok': len(ok),
        'errors': len([t for t in tests if t.get('status') == 'error']),
        'skipped': len([t for t in tests if t.get('status') == 'skip']),
        'table_detection_correct': len([t for t in ok if t.get('table_correct')]),
        'avg_clean_pct': round(
            sum(t.get('clean_pct', 0) for t in ok) / len(ok), 1
        ) if ok else 0,
        'avg_field_coverage': round(
            sum(t.get('field_coverage', 0) for t in ok) / len(ok), 1
        ) if ok else 0,
    }

    return {'tests': tests, 'summary': summary}
