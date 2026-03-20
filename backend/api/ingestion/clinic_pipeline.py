"""Clinic harmonization pipeline: ingest multi-clinic data with heterogeneous schemas.

Scans split_data_pat_case_altered for clinic_N_type files, infers column mappings
from cell values, normalizes, and bulk-inserts into the DB.

Supports dry_run mode (no DB writes) and verbose logging for full transparency.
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
from . import llm_service

logger = logging.getLogger(__name__)

SOURCE_DIR = os.path.join(settings.BASE_DIR.parent, 'source')
CLINIC_DATA_DIR = os.path.join(
    SOURCE_DIR,
    'Endtestdaten_ohne_Fehler_ einheitliche ID',
    'split_data_pat_case_altered',
    'split_data_pat_case_altered',
)

# File types to process
KNOWN_TYPES = {
    'icd_ops': 'import_icd10_data',
    'labs': 'import_labs_data',
    'medication': 'import_medication_inpatient_data',
    'nursing': 'import_nursing_daily_reports_data',
    'device_1hz': 'import_device_1hz_motion_data',
    'device': 'import_device_motion_data',
    'epaac-data': 'import_ac_data',
}

SKIP_TYPES = set()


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


def _read_clinic_file(filepath, dtype=None):
    """Read a clinic file, handling no-header cases.

    Returns (df, had_no_headers) where had_no_headers indicates the first row
    was data and we re-read with header=None.

    Note: epaAC dual-header detection (German labels row 0 + E_I codes row 1)
    is handled automatically inside read_file → _read_csv.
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
    """Get column mapping, trying alias-based first, then LLM, then heuristics.

    Returns (mapping, confidences, method) where method is 'alias', 'llm+alias',
    'llm+infer', or 'infer'.
    """
    # Try alias-based mapping first (only if we have real named headers)
    if not had_no_headers:
        alias_mapping = map_columns(list(df.columns), table_name)
        config = TABLES.get(table_name, {})
        all_fields = set(config.get('aliases', {}).values())
        matched_fields = set(alias_mapping.values())
        coverage = len(matched_fields) / max(len(all_fields), 1)

        source_coverage = len(alias_mapping) / max(len(df.columns), 1)
        if source_coverage >= 0.8:
            confidences = {col: 1.0 for col in alias_mapping}
            return alias_mapping, confidences, 'alias'

        # Alias source coverage < 80% — try LLM semantic matching for unmapped columns
        if llm_service.is_available():
            unmapped_cols = [c for c in df.columns if c not in alias_mapping]
            remaining_fields = [f for f in all_fields if f not in matched_fields]
            if unmapped_cols and remaining_fields:
                llm_matches = llm_service.semantic_column_match(
                    [str(c) for c in unmapped_cols],
                    list(remaining_fields),
                    table_context=table_name,
                )
                for src_str, (target, conf) in llm_matches.items():
                    # Find the original column key matching this string
                    for col in unmapped_cols:
                        if str(col) == src_str and target not in alias_mapping.values():
                            alias_mapping[col] = target
                            break

                # Recheck coverage
                matched_fields = set(alias_mapping.values())
                new_coverage = len(matched_fields) / max(len(all_fields), 1)
                if new_coverage >= 0.3:
                    confidences = {}
                    for col in alias_mapping:
                        src_str = str(col)
                        if src_str in llm_matches:
                            confidences[col] = llm_matches[src_str][1]
                        else:
                            confidences[col] = 1.0  # alias-matched
                    return alias_mapping, confidences, 'llm+alias'

    # Fallback: content-based inference
    inferred, confidences = infer_columns(df, table_name=table_name)
    if inferred:
        return inferred, confidences, 'infer'

    return {}, {}, 'none'


def _normalize_and_collect(df, mapping, table_name, source_clinic, dry_run=False):
    """Normalize all rows and collect model instances for bulk insert.

    Returns (objects_list, stats_dict).
    """
    config = TABLES[table_name]
    model_name = config['model']
    Model = apps.get_model('api', model_name)

    objects = []
    rows_ok = 0
    rows_failed = 0
    flagged_rows = []  # captures failed/warned rows for UI display
    MAX_FLAGGED = 200

    for _, row in df.iterrows():
        # Keep original column types as keys (int for no-header, str otherwise)
        # to match the mapping keys from infer_columns / map_columns
        row_dict = {col: str(val) if pd.notna(val) else ''
                    for col, val in row.items()}

        normalized, is_valid, issues = normalize_row(row_dict, mapping, config)

        if not is_valid:
            rows_failed += 1
            if len(flagged_rows) < MAX_FLAGGED:
                flagged_rows.append({
                    'data': {str(k): str(v) for k, v in row_dict.items()
                             if v and str(v).strip()},
                    'flags': issues,
                })
            continue

        # Capture rows that have warnings (valid but flagged)
        if issues and len(flagged_rows) < MAX_FLAGGED:
            flagged_rows.append({
                'data': {str(k): str(v) for k, v in normalized.items()
                         if v is not None and str(v).strip()},
                'flags': issues,
            })

        # Add source_clinic
        normalized['source_clinic'] = source_clinic

        if dry_run:
            rows_ok += 1
            continue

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
            if len(flagged_rows) < MAX_FLAGGED:
                flagged_rows.append({
                    'data': {str(k): str(v) for k, v in normalized.items()
                             if v is not None and str(v).strip()},
                    'flags': [{'type': 'build_error', 'severity': 'error',
                                'detail': str(e)}],
                })

    return objects, {
        'rows_ok': rows_ok,
        'rows_failed': rows_failed,
        'flagged_rows': flagged_rows,
    }


def _build_confidence_breakdown(confidences):
    """Build a detailed breakdown of how confidence was calculated.

    Returns a dict with per-column scores and the weighted average formula.
    """
    if not confidences:
        return {'columns': {}, 'formula': 'N/A', 'average': 0.0}

    col_scores = {str(col): score for col, score in confidences.items()}
    total = sum(confidences.values())
    count = len(confidences)
    avg = total / count

    return {
        'columns': col_scores,
        'formula': f'sum({total:.2f}) / count({count}) = {avg:.4f}',
        'average': round(avg, 4),
    }


def _build_mapped_column_samples(df, mapping, n=5):
    """Build sample values for every mapped column.

    Returns {source_col_str: [val1, val2, ...]} with up to n unique non-empty
    samples, preserving order of first appearance.
    """
    samples = {}
    for col, target in mapping.items():
        vals = df[col].dropna().astype(str).tolist()
        seen = set()
        unique = []
        for v in vals:
            v = v.strip()
            if v and v not in seen:
                seen.add(v)
                unique.append(v)
                if len(unique) >= n:
                    break
        samples[str(col)] = unique
    return samples


def _build_unmapped_column_details(df, mapping):
    """Build detailed info about unmapped/dropped columns including sample data."""
    all_cols = list(df.columns)
    mapped_keys = set(mapping.keys())
    details = []

    for col in all_cols:
        if col in mapped_keys:
            continue
        vals = df[col].dropna().astype(str).tolist()
        non_empty = [v for v in vals if v.strip()]
        sample = non_empty[:5] if non_empty else []

        details.append({
            'column': str(col),
            'total_rows': len(vals),
            'non_empty_count': len(non_empty),
            'sample_values': sample,
            'reason': 'empty column' if not non_empty else 'no matching schema field',
        })

    return details


def run_clinic_harmonization(dry_run=False, verbose=False):
    """Main entry point: scan clinic files, infer schemas, normalize, and insert.

    Args:
        dry_run: If True, skip all DB insertions. All mapping and normalization
                 still runs, and the results dict shows what *would* happen.
        verbose: If True, include detailed confidence breakdowns, full column
                 mapping dictionaries, and unmapped column contents in output.

    Returns a results dict with per-clinic/per-table statistics.
    """
    results = {
        'dry_run': dry_run,
        'verbose': verbose,
        'clinics': {},
        'summary': {
            'total_files': 0,
            'total_rows_inserted': 0,
            'total_rows_failed': 0,
            'low_confidence_alerts': [],
        },
    }

    if dry_run:
        logger.info('[DRY RUN] Database insertion is DISABLED')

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

    if verbose:
        logger.info(f'Discovered {sum(len(v) for v in clinic_files.values())} '
                     f'files across {len(clinic_files)} clinics')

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
                'flagged_rows': [],
                'mapping_confidence': 0.0,
                'unmapped_columns': [],
                'alerts': [],
            }

            try:
                # Read file
                df, had_no_headers = _read_clinic_file(filepath, dtype=dtype)
                if df.empty:
                    file_result['status'] = 'empty'
                    file_result['alerts'].append('File is empty or unreadable')
                    clinic_results[dtype] = file_result
                    if verbose:
                        logger.info(f'  [{fname}] EMPTY — skipping')
                    continue

                if had_no_headers:
                    file_result['alerts'].append('No real headers detected; inferred from content')

                if verbose:
                    logger.info(f'  [{fname}] {len(df)} rows x {len(df.columns)} cols | '
                                f'headers={"named" if not had_no_headers else "none/generic"}')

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
                    if verbose:
                        logger.info(f'  [{fname}] SKIPPED — unknown table type')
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
                    if verbose:
                        logger.info(f'  [{fname}] NO MAPPING — 0 columns matched')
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

                # Verbose: include full mapping dict and confidence breakdown
                if verbose:
                    file_result['column_mapping'] = {
                        str(src): target for src, target in mapping.items()
                    }
                    file_result['confidence_breakdown'] = _build_confidence_breakdown(
                        confidences)
                    file_result['unmapped_column_details'] = _build_unmapped_column_details(
                        df, mapping)
                    file_result['mapped_column_samples'] = _build_mapped_column_samples(
                        df, mapping)

                    logger.info(
                        f'  [{fname}] table={table_name} method={method} '
                        f'mapped={len(mapping)}/{len(df.columns)} '
                        f'avg_confidence={file_result["mapping_confidence"]}'
                    )
                    logger.info(f'    Column mapping: {file_result["column_mapping"]}')
                    if file_result['unmapped_column_details']:
                        for ud in file_result['unmapped_column_details']:
                            logger.info(
                                f'    UNMAPPED {ud["column"]}: '
                                f'{ud["non_empty_count"]}/{ud["total_rows"]} non-empty | '
                                f'reason={ud["reason"]} | '
                                f'sample={ud["sample_values"]}'
                            )
                    conf_bd = file_result['confidence_breakdown']
                    logger.info(f'    Confidence: {conf_bd["formula"]}')
                    for col_name, score in conf_bd['columns'].items():
                        target = file_result['column_mapping'].get(col_name, '?')
                        logger.info(f'      {col_name} -> {target}: {score}')

                # Normalize and collect objects
                objects, stats = _normalize_and_collect(
                    df, mapping, table_name, clinic, dry_run=dry_run)

                # Bulk insert (skipped in dry_run)
                if objects and not dry_run:
                    Model = apps.get_model('api', TABLES[table_name]['model'])
                    Model.objects.bulk_create(objects, batch_size=1000)

                file_result['rows_inserted'] = stats['rows_ok']
                file_result['rows_failed'] = stats['rows_failed']
                file_result['flagged_rows'] = stats['flagged_rows']
                file_result['status'] = 'ok' if not dry_run else 'dry_run'

                results['summary']['total_rows_inserted'] += stats['rows_ok']
                results['summary']['total_rows_failed'] += stats['rows_failed']

                if verbose:
                    action = 'would insert' if dry_run else 'inserted'
                    logger.info(
                        f'  [{fname}] {action} {stats["rows_ok"]} rows, '
                        f'{stats["rows_failed"]} failed'
                    )

            except Exception as e:
                file_result['status'] = 'error'
                file_result['alerts'].append(str(e))
                logger.exception(f'Error processing {fname}')

            clinic_results[dtype] = file_result

        results['clinics'][clinic] = clinic_results

    if dry_run:
        results['summary']['note'] = (
            'DRY RUN: No data was written to the database. '
            'row counts show what would be inserted.'
        )
    else:
        # Enrich CaseData from all ingested tables
        case_data_stats = _enrich_case_data()
        results['case_data_enrichment'] = case_data_stats

    return results


def _enrich_case_data():
    """Populate CaseData table by joining data from all other ingested tables.

    Collects unique case_ids from labs, ICD, medication, etc., then builds
    CaseData rows by aggregating demographics (age, gender, patient_id),
    diagnoses (ICD), and dates (admission/discharge) from across tables.

    Returns stats dict with counts.
    """
    from django.db.models import Q
    CaseData = apps.get_model('api', 'CaseData')
    ImportLabsData = apps.get_model('api', 'ImportLabsData')
    ImportIcd10Data = apps.get_model('api', 'ImportIcd10Data')
    ImportMedicationInpatientData = apps.get_model('api', 'ImportMedicationInpatientData')
    ImportNursingDailyReportsData = apps.get_model('api', 'ImportNursingDailyReportsData')
    ImportDeviceMotionData = apps.get_model('api', 'ImportDeviceMotionData')

    # Collect all unique case_ids across tables
    case_ids = set()
    for Model in [ImportLabsData, ImportIcd10Data, ImportMedicationInpatientData,
                  ImportNursingDailyReportsData, ImportDeviceMotionData]:
        ids = Model.objects.exclude(case_id__isnull=True).values_list(
            'case_id', flat=True).distinct()
        case_ids.update(ids)

    if not case_ids:
        return {'cases_created': 0, 'cases_updated': 0, 'total_cases': 0}

    created = 0
    updated = 0

    for cid in sorted(case_ids):
        case_obj, was_created = CaseData.objects.get_or_create(
            e2i222=cid,
            defaults={},
        )
        changed = False

        # ── From Labs: age, gender, patient_id ──
        lab = ImportLabsData.objects.filter(case_id=cid).first()
        if lab:
            if lab.age and not case_obj.age_years:
                try:
                    case_obj.age_years = int(lab.age)
                    changed = True
                except (ValueError, TypeError):
                    pass
            if lab.gender and not case_obj.gender:
                case_obj.gender = lab.gender
                changed = True
            if lab.patient_id and not case_obj.patient_id:
                try:
                    case_obj.patient_id = int(parse_id(lab.patient_id))
                    changed = True
                except (ValueError, TypeError):
                    pass

        # ── From ICD: primary diagnosis, admission/discharge dates ──
        icd = ImportIcd10Data.objects.filter(case_id=cid).first()
        if icd:
            if icd.primary_icd10_code and not case_obj.icd:
                case_obj.icd = icd.primary_icd10_code
                changed = True
            if icd.patient_id and not case_obj.patient_id:
                try:
                    pid = parse_id(icd.patient_id)
                    if pid is not None:
                        case_obj.patient_id = pid
                        changed = True
                except (ValueError, TypeError):
                    pass

        # ── From Medication: admission/discharge dates, ward ──
        med = ImportMedicationInpatientData.objects.filter(case_id=cid).first()
        if med:
            if hasattr(med, 'admission_datetime') and med.admission_datetime and not case_obj.e2i223:
                try:
                    from django.utils.dateparse import parse_datetime
                    dt = parse_datetime(str(med.admission_datetime))
                    if dt:
                        case_obj.e2i223 = dt
                        changed = True
                except Exception:
                    pass
            if hasattr(med, 'discharge_datetime') and med.discharge_datetime and not case_obj.e2i228:
                try:
                    from django.utils.dateparse import parse_datetime
                    dt = parse_datetime(str(med.discharge_datetime))
                    if dt:
                        case_obj.e2i228 = dt
                        changed = True
                except Exception:
                    pass

        if changed:
            case_obj.save()
            if was_created:
                created += 1
            else:
                updated += 1
        elif was_created:
            case_obj.save()
            created += 1

    return {
        'cases_created': created,
        'cases_updated': updated,
        'total_cases': CaseData.objects.count(),
    }
