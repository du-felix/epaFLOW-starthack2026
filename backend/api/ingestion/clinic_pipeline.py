"""Clinic harmonization pipeline: ingest multi-clinic data with heterogeneous schemas.

Scans split_data_pat_case_altered for clinic_N_type files, infers column mappings
from cell values, normalizes, and bulk-inserts into the DB.
"""
import os
import re
import logging

import pandas as pd
from django.apps import apps
from django.conf import settings

from .normalizer import normalize_row, is_null, parse_id
from .reader import read_file
from .schema import (
    TABLES, map_columns, detect_table, infer_columns, has_real_headers,
)

logger = logging.getLogger(__name__)

SOURCE_DIR = os.path.join(settings.BASE_DIR.parent, 'source')
CLINIC_DATA_DIR = os.path.join(
    SOURCE_DIR,
    'Endtestdaten_ohne_Fehler_ einheitliche ID',
    'split_data_pat_case_altered',
    'split_data_pat_case_altered',
)

# File types to process (skip epaAC-Data)
KNOWN_TYPES = {
    'icd_ops': 'import_icd10_data',
    'labs': 'import_labs_data',
    'medication': 'import_medication_inpatient_data',
    'nursing': 'import_nursing_daily_reports_data',
    'device_1hz': 'import_device_1hz_motion_data',
    'device': 'import_device_motion_data',
}

SKIP_TYPES = {'epaac-data'}


def _parse_clinic_filename(filename):
    """Parse clinic_N_type.ext into (clinic_number, data_type, extension).

    Returns (clinic_str, type_str) or (None, None) if not matching.
    """
    base = os.path.splitext(filename)[0]
    ext = os.path.splitext(filename)[1].lower()

    m = re.match(r'^clinic_(\d+)_(.+)$', base, re.IGNORECASE)
    if m:
        return f'clinic_{m.group(1)}', m.group(2).lower(), ext
    return None, None, ext


def _read_clinic_file(filepath):
    """Read a clinic file, handling no-header cases.

    Returns (df, had_no_headers) where had_no_headers indicates the first row
    was data and we re-read with header=None.
    """
    df = read_file(filepath)
    if len(df.columns) == 0:
        return pd.DataFrame(), False

    # Check if headers are real (even if 0 data rows — the "header" might be data)
    if not has_real_headers(df):
        # Re-read without headers -- first row is data
        path_lower = str(filepath).lower()
        if path_lower.endswith('.csv'):
            from .reader import _sniff_separator
            sep = _sniff_separator(filepath)
            try:
                df = pd.read_csv(filepath, sep=sep, dtype=str, header=None,
                                 encoding='utf-8', on_bad_lines='skip')
            except Exception:
                try:
                    df = pd.read_csv(filepath, sep=sep, dtype=str, header=None,
                                     encoding='latin-1', on_bad_lines='skip')
                except Exception:
                    return pd.DataFrame(), False
        elif path_lower.endswith(('.xlsx', '.xls')):
            try:
                df = pd.read_excel(filepath, dtype=str, header=None,
                                   engine='openpyxl')
            except Exception:
                return pd.DataFrame(), False
        return df, True

    return df, False


def _get_column_mapping(df, table_name, had_no_headers):
    """Get column mapping, trying alias-based first then content-based fallback.

    Returns (mapping, confidences, method) where method is 'alias' or 'infer'.
    """
    # Try alias-based mapping first (only if we have real named headers)
    if not had_no_headers:
        alias_mapping = map_columns(list(df.columns), table_name)
        # Check coverage: what fraction of model fields did we map?
        config = TABLES.get(table_name, {})
        all_fields = set(config.get('aliases', {}).values())
        matched_fields = set(alias_mapping.values())
        coverage = len(matched_fields) / max(len(all_fields), 1)

        if coverage >= 0.5:
            confidences = {col: 1.0 for col in alias_mapping}
            return alias_mapping, confidences, 'alias'

    # Fallback: content-based inference
    inferred, confidences = infer_columns(df, table_name=table_name)
    if inferred:
        return inferred, confidences, 'infer'

    return {}, {}, 'none'


def _normalize_and_collect(df, mapping, table_name, source_clinic):
    """Normalize all rows and collect model instances for bulk insert.

    Returns (objects_list, stats_dict).
    """
    config = TABLES[table_name]
    model_name = config['model']
    Model = apps.get_model('api', model_name)

    objects = []
    rows_ok = 0
    rows_failed = 0

    for _, row in df.iterrows():
        # Keep original column types as keys (int for no-header, str otherwise)
        # to match the mapping keys from infer_columns / map_columns
        row_dict = {col: str(val) if pd.notna(val) else ''
                    for col, val in row.items()}

        normalized, is_valid, issues = normalize_row(row_dict, mapping, config)

        if not is_valid:
            rows_failed += 1
            continue

        # Add source_clinic
        normalized['source_clinic'] = source_clinic

        # Build model instance
        field_map = {f.name: f for f in Model._meta.get_fields() if hasattr(f, 'column')}
        kwargs = {}
        for field, value in normalized.items():
            if field in field_map:
                model_field = field_map[field]
                if value is None:
                    # Use None for nullable fields, '' for char/text fields
                    if getattr(model_field, 'null', False):
                        kwargs[field] = None
                    else:
                        kwargs[field] = ''
                else:
                    kwargs[field] = value

        try:
            objects.append(Model(**kwargs))
            rows_ok += 1
        except Exception as e:
            rows_failed += 1
            logger.debug(f'Row build error: {e}')

    return objects, {'rows_ok': rows_ok, 'rows_failed': rows_failed}


def run_clinic_harmonization():
    """Main entry point: scan clinic files, infer schemas, normalize, and insert.

    Returns a results dict with per-clinic/per-table statistics.
    """
    results = {
        'clinics': {},
        'summary': {
            'total_files': 0,
            'total_rows_inserted': 0,
            'total_rows_failed': 0,
            'low_confidence_alerts': [],
        },
    }

    if not os.path.isdir(CLINIC_DATA_DIR):
        results['error'] = f'Data directory not found: {CLINIC_DATA_DIR}'
        return results

    # Discover and group files by clinic
    clinic_files = {}
    for fname in sorted(os.listdir(CLINIC_DATA_DIR)):
        clinic, dtype, ext = _parse_clinic_filename(fname)
        if clinic is None:
            continue
        if dtype in SKIP_TYPES:
            continue
        if clinic not in clinic_files:
            clinic_files[clinic] = []
        clinic_files[clinic].append((fname, dtype, ext))

    # Process each clinic
    for clinic in sorted(clinic_files.keys()):
        clinic_results = {}

        for fname, dtype, ext in clinic_files[clinic]:
            filepath = os.path.join(CLINIC_DATA_DIR, fname)
            results['summary']['total_files'] += 1

            file_result = {
                'filename': fname,
                'status': 'pending',
                'table': None,
                'method': None,
                'rows_inserted': 0,
                'rows_failed': 0,
                'mapping_confidence': 0.0,
                'unmapped_columns': [],
                'alerts': [],
            }

            try:
                # Read file
                df, had_no_headers = _read_clinic_file(filepath)
                if df.empty:
                    file_result['status'] = 'empty'
                    file_result['alerts'].append('File is empty or unreadable')
                    clinic_results[dtype] = file_result
                    continue

                if had_no_headers:
                    file_result['alerts'].append('No real headers detected; inferred from content')

                # Detect table type
                # Use dtype hint to pick the right table
                table_name = KNOWN_TYPES.get(dtype)

                if table_name is None:
                    # Try auto-detection
                    table_name = detect_table(list(df.columns), df=df)

                if table_name is None:
                    file_result['status'] = 'skipped'
                    file_result['alerts'].append(f'Could not detect table type for {dtype}')
                    clinic_results[dtype] = file_result
                    continue

                file_result['table'] = table_name

                # Get column mapping
                mapping, confidences, method = _get_column_mapping(
                    df, table_name, had_no_headers)

                file_result['method'] = method

                if not mapping:
                    file_result['status'] = 'no_mapping'
                    file_result['alerts'].append('Could not map any columns')
                    clinic_results[dtype] = file_result
                    continue

                # Compute average confidence
                if confidences:
                    avg_conf = sum(confidences.values()) / len(confidences)
                    file_result['mapping_confidence'] = round(avg_conf, 3)
                    if avg_conf < 0.7:
                        alert = (f'{fname}: low avg confidence {avg_conf:.2f} '
                                 f'for {len(mapping)} mapped columns')
                        file_result['alerts'].append(alert)
                        results['summary']['low_confidence_alerts'].append(alert)

                # Find unmapped columns
                all_cols = set(str(c) for c in df.columns)
                mapped_cols = set(str(c) for c in mapping.keys())
                file_result['unmapped_columns'] = sorted(all_cols - mapped_cols)

                # Normalize and collect objects
                objects, stats = _normalize_and_collect(
                    df, mapping, table_name, clinic)

                # Bulk insert
                if objects:
                    Model = apps.get_model('api', TABLES[table_name]['model'])
                    Model.objects.bulk_create(objects, batch_size=1000)

                file_result['rows_inserted'] = stats['rows_ok']
                file_result['rows_failed'] = stats['rows_failed']
                file_result['status'] = 'ok'

                results['summary']['total_rows_inserted'] += stats['rows_ok']
                results['summary']['total_rows_failed'] += stats['rows_failed']

            except Exception as e:
                file_result['status'] = 'error'
                file_result['alerts'].append(str(e))
                logger.exception(f'Error processing {fname}')

            clinic_results[dtype] = file_result

        results['clinics'][clinic] = clinic_results

    return results
