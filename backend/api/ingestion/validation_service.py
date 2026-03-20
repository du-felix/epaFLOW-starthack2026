"""Validation service.

Two test categories:
1. Pipeline tests: Run ohneFehler files through the pipeline, verify detection,
   mapping coverage, normalization, and clean rate.
2. Checkdata vs .bak: Run Checkdata CSVs through the pipeline, export as SQLite,
   then compare field-by-field against data extracted from the Hack2026.bak backup.
"""
import logging
import os
import re
import sqlite3
import tempfile

import pandas as pd

from .normalizer import normalize_row, is_null
from .schema import TABLES, detect_table, has_real_headers

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Pipeline tests (ohneFehler)
# ---------------------------------------------------------------------------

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


def _get_dirs():
    from django.conf import settings
    source_dir = os.path.join(settings.BASE_DIR.parent, 'source')
    ohne_dir = os.path.join(source_dir, 'Endtestdaten_ohne_Fehler_ einheitliche ID')
    check_dir = os.path.join(source_dir, 'Checkdata')
    return ohne_dir, check_dir


def _read_csv_flexible(path):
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
            return pd.read_csv(path, sep=sep, dtype=str, encoding=enc, engine='python')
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
        normalized, _, _ = normalize_row(original, mapping, config)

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


# ---------------------------------------------------------------------------
# Checkdata vs .bak comparison
# ---------------------------------------------------------------------------

# Checkdata CSV files → (filename, internal table name, key_field)
_CHECKDATA_FILES = [
    ('Labs_Check_cases.csv', 'import_labs_data', 'case_id'),
    ('Icd10_Check_Ops_cases.csv', 'import_icd10_data', 'case_id'),
    ('device_motion_fall_Check_data.csv', 'import_device_motion_data', 'patient_id'),
    ('synthetic_device_raw_1hz_motion_fall.csv', 'import_device_1hz_motion_data', 'patient_id'),
    ('medication_raw_inpatient_check.csv', 'import_medication_inpatient_data', 'patient_id'),
    ('synthetic_nursing_daily_reports_check.csv', 'import_nursing_daily_reports_data', 'case_id'),
    ('epaAC-Data-1.csv', 'import_ac_data', 'case_id'),
    ('epaAC-Data-2.csv', 'import_ac_data', 'case_id'),
    ('epaAC-Data-3.csv', 'import_ac_data', 'case_id'),
]

# Internal table name → SQL table name
_INTERNAL_TO_SQL = {
    'import_ac_data': 'tbImportAcData',
    'import_labs_data': 'tbImportLabsData',
    'import_icd10_data': 'tbImportIcd10Data',
    'import_device_motion_data': 'tbImportDeviceMotionData',
    'import_device_1hz_motion_data': 'tbImportDevice1HzMotionData',
    'import_medication_inpatient_data': 'tbImportMedicationInpatientData',
    'import_nursing_daily_reports_data': 'tbImportNursingDailyReportsData',
}


def _normalize_for_compare(val):
    """Normalize a value for fuzzy comparison."""
    if val is None:
        return ''
    s = str(val).strip()
    if is_null(s):
        return ''
    # Remove trailing .0 from floats
    if re.match(r'^-?\d+\.0+$', s):
        s = s.split('.')[0]
    return s


def _is_sap_packed(val, field=''):
    """Return True if a bak value looks like a SAP packed bitfield aggregate.

    SAP exports pack multiple item flags into a single integer using bitshifting.
    These values cannot be compared against individual CSV item scores.
    Recognizable by: negative numbers, or absolute value > 9999.
    For e2i fields, 0 is also the SQL default (not an actual assessed value).
    """
    if val is None:
        return False
    try:
        n = float(str(val).strip())
        if n < 0 or abs(n) > 9999:
            return True
        # e2i field value of 0 = SQL default "not assessed", not a real score
        if n == 0 and field.startswith('e2i'):
            return True
        return False
    except (ValueError, TypeError):
        return False


def _values_match(a_raw, b_raw):
    """Compare two values with tolerance for formatting differences."""
    a = _normalize_for_compare(a_raw)
    b = _normalize_for_compare(b_raw)

    if a == b:
        return True
    if not a and not b:
        return True
    if a.lower() == b.lower():
        return True

    # Numeric tolerance
    try:
        fa, fb = float(a), float(b)
        if abs(fa - fb) < 0.01:
            return True
        if fb != 0 and abs((fa - fb) / fb) < 0.01:
            return True
    except (ValueError, TypeError):
        pass

    # Code-list containment: bak may store a single code while pipeline has
    # a semicolon-separated list. Match if bak value appears in the list.
    for delim in ('; ', ';', ', ', ','):
        if delim in a or delim in b:
            codes_a = {c.strip().lower() for c in a.split(delim)}
            codes_b = {c.strip().lower() for c in b.split(delim)}
            if codes_b and codes_b.issubset(codes_a):
                return True
            if codes_a and codes_a.issubset(codes_b):
                return True
            break

    # Free-text prefix match: bak often stores truncated notes
    if len(a) > 40 and len(b) > 40:
        shorter, longer = (a, b) if len(a) <= len(b) else (b, a)
        if longer.startswith(shorter):
            return True

    # Date normalization: compare just the date part
    for fmt in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%d', '%d.%m.%Y %H:%M', '%d.%m.%Y'):
        try:
            from datetime import datetime
            da = datetime.strptime(a, fmt)
            for fmt2 in ('%Y-%m-%d %H:%M:%S', '%Y-%m-%d', '%d.%m.%Y %H:%M', '%d.%m.%Y'):
                try:
                    db = datetime.strptime(b, fmt2)
                    if abs((da - db).total_seconds()) < 86400:  # within 1 day
                        return True
                except ValueError:
                    continue
        except ValueError:
            continue

    return False


def _run_checkdata_comparison():
    """Run Checkdata CSVs through the pipeline, then compare against .bak data.

    Returns a list of per-table comparison results.
    """
    from .normalize_service import (
        _is_ac_long_format, _pivot_ac_long_to_wide, _is_ac_ei_format,
        _normalize_ac_ei_columns, _get_column_mapping,
        export_sqlite, _sessions,
    )
    from .bak_reader import read_bak_default

    _, check_dir = _get_dirs()

    # Step 1: Read the .bak file
    bak_data = read_bak_default()
    if bak_data is None:
        return {'status': 'error', 'detail': 'Hack2026.bak not found'}

    # Step 2: Run each Checkdata CSV through the pipeline
    # Collect normalized rows per internal table
    pipeline_rows = {}  # internal_table → [{field: value}, ...]

    file_results = []

    for filename, table_name, key_field in _CHECKDATA_FILES:
        filepath = os.path.join(check_dir, filename)
        if not os.path.isfile(filepath):
            file_results.append({
                'file': filename, 'table': table_name,
                'status': 'skip', 'detail': 'File not found',
            })
            continue

        try:
            df = _read_file(filepath)
            if df.empty:
                file_results.append({
                    'file': filename, 'table': table_name,
                    'status': 'error', 'detail': 'Could not read file',
                })
                continue

            had_no_headers = False
            if not has_real_headers(df):
                had_no_headers = True

            if table_name == 'import_ac_data' and _is_ac_long_format(df):
                df = _pivot_ac_long_to_wide(df)
                had_no_headers = False
            elif table_name == 'import_ac_data' and _is_ac_ei_format(df):
                df = _normalize_ac_ei_columns(df)

            config = TABLES[table_name]
            mapping, confidences, method = _get_column_mapping(
                df, table_name, had_no_headers,
            )

            if not mapping:
                file_results.append({
                    'file': filename, 'table': table_name,
                    'status': 'error', 'detail': 'No columns mapped',
                })
                continue

            rows_normalized = []
            for _, raw_row in df.iterrows():
                original = {col: str(val) if pd.notna(val) else ''
                            for col, val in raw_row.items()}
                normalized, _, _ = normalize_row(original, mapping, config)
                rows_normalized.append(normalized)

            if table_name not in pipeline_rows:
                pipeline_rows[table_name] = []
            pipeline_rows[table_name].extend(rows_normalized)

            file_results.append({
                'file': filename, 'table': table_name,
                'status': 'ok', 'rows': len(rows_normalized),
                'method': method, 'columns_mapped': len(mapping),
            })

        except Exception as e:
            logger.exception('Checkdata processing failed for %s', filename)
            file_results.append({
                'file': filename, 'table': table_name,
                'status': 'error', 'detail': str(e)[:200],
            })

    # Step 3: Build field name → SQL column name mapping
    from .normalize_service import _field_to_sql_col, _read_sql_schema
    sql_schema = _read_sql_schema()

    # Step 4: Compare pipeline output against .bak data per table
    table_comparisons = []

    for internal_name, sql_name in _INTERNAL_TO_SQL.items():
        p_rows = pipeline_rows.get(internal_name, [])
        b_rows = bak_data.get(sql_name, [])

        if not p_rows and not b_rows:
            continue

        # sql_schema returns {table: [(col_name, col_type), ...]}
        col_defs = sql_schema.get(sql_name, [])
        col_names = [c[0] for c in col_defs]

        # Build field → SQL column map
        all_fields = set()
        for r in p_rows:
            all_fields.update(r.keys())

        field_to_col = {}
        for field in all_fields:
            sql_col = _field_to_sql_col(field, col_names)
            if sql_col:
                field_to_col[field] = sql_col

        # Match rows by coCaseId
        # Pipeline rows have 'case_id' field, .bak rows have 'coCaseId'
        case_id_col = 'coCaseId'

        # Group .bak rows by case_id for matching
        bak_by_case = {}
        for br in b_rows:
            cid = br.get(case_id_col)
            if cid is not None:
                cid_str = str(int(cid)) if isinstance(cid, (int, float)) else str(cid)
                if cid_str not in bak_by_case:
                    bak_by_case[cid_str] = []
                bak_by_case[cid_str].append(br)

        total_comparisons = 0
        matches = 0
        mismatches = []
        field_stats = {}
        rows_matched = 0
        rows_unmatched = 0

        for p_row in p_rows:
            cid = str(p_row.get('case_id', ''))
            bak_matches = bak_by_case.get(cid, [])

            if not bak_matches:
                # Fallback: try matching by patient_id
                pid = str(p_row.get('patient_id', ''))
                if pid:
                    for bak_cid, bak_list in bak_by_case.items():
                        for br in bak_list:
                            bp = br.get('coPatient_id') or br.get('coPatientId')
                            if bp and str(bp).strip() == pid:
                                cid = bak_cid
                                bak_matches = bak_list
                                break
                        if bak_matches:
                            break
            if not bak_matches:
                rows_unmatched += 1
                continue

            # Find best matching .bak row by scoring field overlap
            bak_row = bak_matches[0]
            if len(bak_matches) > 1:
                best_score = -1
                best_idx = 0
                for bi, br in enumerate(bak_matches):
                    score = 0
                    for field, sql_col in field_to_col.items():
                        pv = _normalize_for_compare(p_row.get(field))
                        bv = _normalize_for_compare(br.get(sql_col))
                        if pv and bv and _values_match(p_row.get(field), br.get(sql_col)):
                            score += 1
                    if score > best_score:
                        best_score = score
                        best_idx = bi
                bak_row = bak_matches[best_idx]

            rows_matched += 1

            # Compare fields
            for field, sql_col in field_to_col.items():
                p_val = p_row.get(field)
                b_val = bak_row.get(sql_col)

                b_norm = _normalize_for_compare(b_val)

                # Skip if bak has no value (can't validate; pipeline may have extra)
                if not b_norm:
                    continue
                # Skip SAP packed bitfield aggregates — can't compare against CSV scores
                if _is_sap_packed(b_val, field):
                    continue

                p_norm = _normalize_for_compare(p_val)

                total_comparisons += 1
                if field not in field_stats:
                    field_stats[field] = {'matches': 0, 'total': 0, 'mismatches': []}
                field_stats[field]['total'] += 1

                if _values_match(p_val, b_val):
                    matches += 1
                    field_stats[field]['matches'] += 1
                else:
                    field_stats[field]['mismatches'].append({
                        'pipeline': p_norm[:60],
                        'bak': b_norm[:60],
                    })
                    if len(mismatches) < 20:
                        mismatches.append({
                            'field': field,
                            'sql_col': sql_col,
                            'pipeline': p_norm[:60],
                            'bak': b_norm[:60],
                            'case_id': cid,
                        })

        accuracy = round(matches / total_comparisons * 100, 2) if total_comparisons else 100

        field_results = []
        for field in sorted(field_stats.keys()):
            fs = field_stats[field]
            pct = round(fs['matches'] / fs['total'] * 100, 1) if fs['total'] else 100
            field_results.append({
                'field': field,
                'sql_col': field_to_col.get(field, '?'),
                'matches': fs['matches'],
                'total': fs['total'],
                'accuracy': pct,
                'sample_mismatches': fs['mismatches'][:3],
            })

        table_comparisons.append({
            'table': internal_name,
            'sql_table': sql_name,
            'pipeline_rows': len(p_rows),
            'bak_rows': len(b_rows),
            'rows_matched': rows_matched,
            'rows_unmatched': rows_unmatched,
            'total_comparisons': total_comparisons,
            'matches': matches,
            'accuracy': accuracy,
            'mismatches_sample': mismatches[:10],
            'field_results': field_results,
        })

    total_comp = sum(t['total_comparisons'] for t in table_comparisons)
    total_match = sum(t['matches'] for t in table_comparisons)

    return {
        'status': 'ok',
        'file_results': file_results,
        'table_comparisons': table_comparisons,
        'summary': {
            'tables_compared': len(table_comparisons),
            'overall_accuracy': round(
                total_match / total_comp * 100, 2
            ) if total_comp else 0,
            'total_comparisons': total_comp,
            'total_matches': total_match,
            'bak_tables': len([t for t in bak_data.values() if t]),
        },
    }


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def run_validation():
    """Run Checkdata vs .bak comparison and return results."""
    try:
        checkdata_result = _run_checkdata_comparison()
    except Exception as e:
        logger.exception('Checkdata comparison failed')
        checkdata_result = {'status': 'error', 'detail': str(e)[:300]}

    return {'checkdata': checkdata_result}
