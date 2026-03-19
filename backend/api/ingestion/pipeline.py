"""Pipeline orchestrator: normalize → flag.

Workflow:
1. Read all error files
2. Normalize every row (parse IDs, dates, nulls, special chars)
3. Flag issues per row: missing keys, duplicate keys, format errors, KB conflicts
4. Return per-table results with flagged rows — NO database writes

The old DB-insertion pipeline is preserved in pipeline_db.py.
"""
import os
import re
from collections import Counter

from django.apps import apps
from django.conf import settings

from .normalizer import normalize_row, is_null, parse_id
from .reader import read_file
from .schema import TABLES, map_columns, detect_table

SOURCE_DIR = os.path.join(settings.BASE_DIR.parent, 'source')
CLEAN_DIR = os.path.join(SOURCE_DIR, 'Endtestdaten_ohne_Fehler_ einheitliche ID')
ERROR_DIR = os.path.join(SOURCE_DIR, 'Endtestdaten_mit_Fehlern_ einheitliche ID')

# Known file → table assignments
CLEAN_FILES = {
    'synth_labs_1000_cases.csv': 'import_labs_data',
    'synthetic_cases_icd10_ops.csv': 'import_icd10_data',
    'synthetic_device_motion_fall_data.csv': 'import_device_motion_data',
    'synthetic_device_raw_1hz_motion_fall.csv': 'import_device_1hz_motion_data',
    'synthetic_medication_raw_inpatient.csv': 'import_medication_inpatient_data',
    'synthetic_nursing_daily_reports_en.csv': 'import_nursing_daily_reports_data',
}

ERROR_FILES = {
    'synth_labs.csv': 'import_labs_data',
    'synth_labs.xlsx': 'import_labs_data',
    'synth_cases_icd10_ops.csv': 'import_icd10_data',
    'synth_cases_icd10_ops.xlsx': 'import_icd10_data',
    'synth_device_motion_fall.csv': 'import_device_motion_data',
    'synth_device_motion_fall.xlsx': 'import_device_motion_data',
    'synth_device_raw_1hz_motion_fall.csv': 'import_device_1hz_motion_data',
    'synth_device_raw_1hz_motion_fall.xlsx': 'import_device_1hz_motion_data',
    'synth_medication_raw_inpatient.csv': 'import_medication_inpatient_data',
    'synth_medication_raw_inpatient.xlsx': 'import_medication_inpatient_data',
    'synth_nursing_daily_reports.csv': 'import_nursing_daily_reports_data',
    'synth_nursing_daily_reports.xlsx': 'import_nursing_daily_reports_data',
}


# ── Flag severity levels ──
FLAG_ERROR = 'error'       # Row is corrupt / unrecoverable
FLAG_WARNING = 'warning'   # Suspicious but maybe salvageable
FLAG_INFO = 'info'         # Minor normalization applied


# ---------------------------------------------------------------------------
# Main pipeline: normalize + flag (no DB writes)
# ---------------------------------------------------------------------------

def run_pipeline():
    """Normalize all error files and flag data issues. No database writes."""
    results = {'tables': {}, 'status': 'running'}

    # 1. Normalize all error files → rows per table, with per-file tracking
    all_rows = {}   # table_name → [(normalized, flags, source_file), ...]

    for filename, table_name in ERROR_FILES.items():
        path = os.path.join(ERROR_DIR, filename)
        if not os.path.exists(path):
            continue
        rows_with_flags = _normalize_and_flag_file(path, table_name, filename)
        all_rows.setdefault(table_name, []).extend(rows_with_flags)

    # 2. Cross-row flagging: duplicates, KB conflicts, consensus checks
    for table_name, rows in all_rows.items():
        config = TABLES[table_name]
        _flag_cross_row_issues(rows, config)

    # 3. Build results per table
    for table_name, rows in all_rows.items():
        config = TABLES[table_name]
        total = len(rows)
        clean = sum(1 for _, flags, _ in rows if not flags)
        errors = sum(1 for _, flags, _ in rows
                     if any(f['severity'] == FLAG_ERROR for f in flags))
        warnings = sum(1 for _, flags, _ in rows
                       if any(f['severity'] == FLAG_WARNING for f in flags)
                       and not any(f['severity'] == FLAG_ERROR for f in flags))

        # Build flagged row samples (up to 50)
        flagged_sample = []
        for normalized, flags, src_file in rows:
            if flags and len(flagged_sample) < 50:
                flagged_sample.append({
                    'data': _preview_row(normalized),
                    'flags': flags,
                    'source_file': src_file,
                })

        # Per-file breakdown
        file_counts = {}
        for _, flags, src_file in rows:
            if src_file not in file_counts:
                file_counts[src_file] = {'total': 0, 'clean': 0, 'flagged': 0}
            file_counts[src_file]['total'] += 1
            if flags:
                file_counts[src_file]['flagged'] += 1
            else:
                file_counts[src_file]['clean'] += 1

        # Flag type breakdown
        flag_type_counts = {}
        for _, flags, _ in rows:
            for f in flags:
                key = f['type']
                flag_type_counts[key] = flag_type_counts.get(key, 0) + 1

        results['tables'][table_name] = {
            'label': _table_label(table_name),
            'total_rows': total,
            'clean_rows': clean,
            'error_rows': errors,
            'warning_rows': warnings,
            'clean_pct': round(clean / total * 100, 1) if total > 0 else 100.0,
            'files': file_counts,
            'flag_types': flag_type_counts,
            'flagged_sample': flagged_sample,
        }

    results['status'] = 'completed'
    # Overall summary
    total_all = sum(t['total_rows'] for t in results['tables'].values())
    clean_all = sum(t['clean_rows'] for t in results['tables'].values())
    results['summary'] = {
        'total_rows': total_all,
        'clean_rows': clean_all,
        'flagged_rows': total_all - clean_all,
        'clean_pct': round(clean_all / total_all * 100, 1) if total_all > 0 else 100.0,
        'tables_processed': len(results['tables']),
    }
    return results


def _preview_row(normalized):
    """Return a compact preview of a normalized row (first 8 non-null fields)."""
    preview = {}
    for k, v in normalized.items():
        if v is not None and str(v).strip():
            preview[k] = str(v)[:80]
            if len(preview) >= 8:
                break
    return preview


# ---------------------------------------------------------------------------
# Per-file normalize + flag
# ---------------------------------------------------------------------------

def _apply_llm_epac_mapping(df, existing_mapping):
    """Extend epaAC column mapping with LLM for unmapped columns.

    Gets valid model fields, finds unmapped columns, collects sample values,
    and calls map_epac_columns. Merges high-confidence results (>= 0.6).
    """
    from . import llm_service
    if not llm_service.is_available():
        return existing_mapping

    from django.apps import apps
    try:
        model = apps.get_model('api', 'ImportAcData')
        valid_fields = {
            f.name for f in model._meta.get_fields()
            if f.name.startswith(('e0i', 'e2i', 'e3i'))
        }
        # Also allow case_id, patient_id
        valid_fields |= {'case_id', 'patient_id'}
    except Exception:
        return existing_mapping

    already_mapped = set(existing_mapping.values())
    unmapped_cols = [c for c in df.columns if c not in existing_mapping]
    if not unmapped_cols:
        return existing_mapping

    # Build (col, sample_values) for each unmapped column
    col_samples = []
    for col in unmapped_cols:
        samples = df[col].dropna().astype(str).tolist()[:5]
        samples = [s for s in samples if s.strip() and s.lower() not in ('nan', 'none', '')]
        col_samples.append((col, samples))

    # Only send remaining valid fields (not already claimed)
    remaining_fields = valid_fields - already_mapped
    llm_results = llm_service.map_epac_columns(col_samples, remaining_fields)

    mapping = dict(existing_mapping)
    llm_mapped_count = 0
    for col, (field, conf) in llm_results.items():
        if conf >= 0.6 and col not in mapping and field not in set(mapping.values()):
            mapping[col] = field
            llm_mapped_count += 1

    if llm_mapped_count:
        import logging
        logging.getLogger(__name__).info(
            f'LLM mapped {llm_mapped_count} additional epaAC columns'
        )
    return mapping


def _normalize_and_flag_file(path, table_name, filename):
    """Read file, normalize rows, flag per-row issues.

    Returns list of (normalized_dict, flags_list, source_filename).
    Each flag: {'severity': 'error'|'warning'|'info', 'type': str, 'detail': str}
    """
    config = TABLES[table_name]
    df = read_file(path)
    if df.empty:
        return []

    mapping = map_columns(list(df.columns), table_name)

    # For epaAC data: use LLM to map columns not matched by alias/IID lookup.
    # This handles encrypted headers (Format 5) and novel German column names.
    if table_name == 'import_ac_data':
        mapping = _apply_llm_epac_mapping(df, mapping)

    if not mapping:
        return []

    rows = []
    for idx, row in df.iterrows():
        normalized, is_valid, issues = normalize_row(row.to_dict(), mapping, config)
        flags = []

        # Flag: missing mandatory key
        if not is_valid:
            for iss in issues:
                flags.append({
                    'severity': FLAG_ERROR,
                    'type': 'missing_key',
                    'detail': iss,
                })

        # Flag: null fields that shouldn't be (detect high-null rows)
        non_null_count = sum(1 for v in normalized.values()
                            if v is not None and str(v).strip())
        total_fields = len(normalized)
        if total_fields > 0 and non_null_count < total_fields * 0.3:
            flags.append({
                'severity': FLAG_WARNING,
                'type': 'sparse_row',
                'detail': f'Only {non_null_count}/{total_fields} fields have values',
            })

        # Flag: date parse failures (original had value but normalized to None)
        date_fields = [f for f in mapping.values()
                       if f in ('timestamp', 'specimen_datetime', 'admission_date',
                                'discharge_date', 'admission_datetime',
                                'discharge_datetime', 'order_start_datetime',
                                'order_stop_datetime', 'administration_datetime',
                                'report_date')]
        for src_col, model_field in mapping.items():
            if model_field in date_fields:
                raw = row.get(src_col)
                if raw is not None and str(raw).strip() and normalized.get(model_field) is None:
                    flags.append({
                        'severity': FLAG_WARNING,
                        'type': 'date_parse_fail',
                        'detail': f'{model_field}: could not parse "{str(raw)[:40]}"',
                    })

        # Flag: numeric parse issues
        for src_col, model_field in mapping.items():
            raw = row.get(src_col)
            if raw is None:
                continue
            raw_s = str(raw).strip()
            if not raw_s:
                continue
            norm_v = normalized.get(model_field)
            # If raw looks numeric but normalized to None (special char corruption)
            if norm_v is None and re.match(r'^[\d.,\-]+[^\d.,\-]', raw_s):
                flags.append({
                    'severity': FLAG_INFO,
                    'type': 'special_char_cleaned',
                    'detail': f'{model_field}: cleaned "{raw_s[:30]}"',
                })

        rows.append((normalized, flags, filename))

    return rows


# ---------------------------------------------------------------------------
# Cross-row flagging: duplicates, key conflicts, consensus
# ---------------------------------------------------------------------------

def _flag_cross_row_issues(rows, config):
    """Add flags for cross-row problems (mutates flags in place).

    - Duplicate primary keys in single-row tables
    - Conflicting secondary keys (case_id ↔ patient_id mismatches)
    - Consensus outliers (field values that deviate from the majority)
    """
    key_field = config['key']
    multi_row = config['multi_row']

    # Determine secondary key
    secondary_key = None
    if key_field == 'case_id':
        secondary_key = 'patient_id'
    elif key_field == 'patient_id':
        secondary_key = 'case_id'

    # Check if secondary key data exists
    has_secondary = False
    if secondary_key:
        for normalized, _, _ in rows:
            sv = normalized.get(secondary_key)
            if sv is not None and str(sv).strip():
                has_secondary = True
                break
    if not has_secondary:
        secondary_key = None

    # Group by primary key
    groups = {}
    for i, (normalized, flags, src) in enumerate(rows):
        kv = normalized.get(key_field)
        if kv is not None:
            groups.setdefault(kv, []).append(i)

    # ── Duplicate key flagging (single-row tables only) ──
    if not multi_row:
        for key_val, indices in groups.items():
            if len(indices) > 1:
                # Pick the best row via consensus, flag the rest
                group_rows = [(rows[i][0], rows[i][1]) for i in indices]
                winner = _pick_best_row_for_flagging(group_rows, key_field)
                for i in indices:
                    if rows[i][0] is not winner:
                        rows[i][1].append({
                            'severity': FLAG_WARNING,
                            'type': 'duplicate_key',
                            'detail': f'Duplicate {key_field}={key_val} '
                                      f'({len(indices)} copies, this is not the consensus winner)',
                        })

    # ── Secondary key conflict flagging ──
    if secondary_key:
        # Build a mini KB from the data itself (majority vote per primary key)
        key_to_secondary = {}
        for key_val, indices in groups.items():
            sec_vals = []
            for i in indices:
                sv = rows[i][0].get(secondary_key)
                if sv is not None and str(sv).strip():
                    sec_vals.append(str(sv).strip())
            if sec_vals:
                majority = Counter(sec_vals).most_common(1)[0][0]
                key_to_secondary[key_val] = majority

        # Flag rows whose secondary key disagrees with majority
        for key_val, indices in groups.items():
            expected = key_to_secondary.get(key_val)
            if not expected:
                continue
            for i in indices:
                sv = rows[i][0].get(secondary_key)
                if sv is not None and str(sv).strip() and str(sv).strip() != expected:
                    rows[i][1].append({
                        'severity': FLAG_ERROR,
                        'type': 'key_conflict',
                        'detail': f'{secondary_key}={sv} conflicts with majority '
                                  f'{secondary_key}={expected} for {key_field}={key_val}',
                    })


def _pick_best_row_for_flagging(group, key_field):
    """Pick the row closest to group consensus (for flagging, no DB)."""
    if len(group) < 2:
        return group[0][0] if group else None

    group_as_tuples = [(r, f) for r, f in group]
    all_fields = set()
    for r, _ in group_as_tuples:
        all_fields.update(r.keys())
    all_fields.discard(key_field)

    consensus = {}
    for field in all_fields:
        values = [str(r.get(field, '')).strip() for r, _ in group_as_tuples
                  if r.get(field) is not None and str(r.get(field, '')).strip()]
        if values:
            consensus[field] = Counter(values).most_common(1)[0][0]

    best_row = None
    best_score = -1
    best_nulls = float('inf')

    for r, _ in group_as_tuples:
        score = 0
        nulls = 0
        for field in all_fields:
            v = r.get(field)
            if v is None or str(v).strip() == '':
                nulls += 1
                continue
            if field in consensus and str(v).strip() == consensus[field]:
                score += 1
        if score > best_score or (score == best_score and nulls < best_nulls):
            best_score = score
            best_nulls = nulls
            best_row = r

    return best_row


# ---------------------------------------------------------------------------
# Shared helpers
# ---------------------------------------------------------------------------

def _normalize_file(path, table_name):
    """Read and normalize a file. Returns list of (normalized_dict, issues)."""
    config = TABLES[table_name]
    df = read_file(path)
    if df.empty:
        return []

    mapping = map_columns(list(df.columns), table_name)
    if not mapping:
        return []

    rows = []
    for _, row in df.iterrows():
        normalized, is_valid, issues = normalize_row(row.to_dict(), mapping, config)
        rows.append((normalized, issues))
    return rows


def _get_existing_keys(Model, key_field):
    """Get set of existing key values in DB."""
    if key_field == 'case_id':
        return set(Model.objects.values_list('case_id', flat=True).distinct())
    elif key_field == 'patient_id':
        vals = Model.objects.values_list('patient_id', flat=True).distinct()
        result = set()
        for v in vals:
            parsed = parse_id(v)
            if parsed is not None:
                result.add(parsed)
            elif v:
                result.add(v)
        return result
    return set()


def _get_model_fields(Model):
    """Get list of model field names (excluding id)."""
    return [f.name for f in Model._meta.get_fields()
            if f.name != 'id' and hasattr(f, 'column')]


def _build_kwargs(normalized, Model):
    """Build Django model kwargs from normalized dict.

    Only includes fields that exist on the model.
    Handles DateTimeField (timezone-aware) and IntegerField parsing.
    """
    from django.db import models
    from django.utils import timezone

    model_fields = {f.name for f in Model._meta.get_fields()
                    if f.name != 'id' and hasattr(f, 'column')}
    field_types = {f.name: f for f in Model._meta.get_fields()
                   if f.name != 'id' and hasattr(f, 'column')}

    kwargs = {}
    for field_name, value in normalized.items():
        if field_name not in model_fields:
            continue
        if value is None:
            kwargs[field_name] = None if _field_is_nullable(Model, field_name) else ''
            continue

        field = field_types.get(field_name)
        if field and isinstance(field, models.DateTimeField):
            try:
                from django.utils.dateparse import parse_datetime
                dt = parse_datetime(str(value).replace(' ', 'T', 1))
                if dt and dt.tzinfo is None:
                    dt = timezone.make_aware(dt)
                kwargs[field_name] = dt
            except Exception:
                kwargs[field_name] = None
        elif field and isinstance(field, (models.BigIntegerField, models.IntegerField, models.SmallIntegerField)):
            try:
                kwargs[field_name] = int(float(str(value)))
            except (ValueError, TypeError):
                kwargs[field_name] = None
        else:
            kwargs[field_name] = value

    return kwargs


def _field_is_nullable(Model, field_name):
    """Check if a model field allows null."""
    try:
        field = Model._meta.get_field(field_name)
        return field.null
    except Exception:
        return False


# ---------------------------------------------------------------------------
# Verification: clean-only pipeline + cell-by-cell comparison
# ---------------------------------------------------------------------------

def _process_clean_file(path, table_name):
    """Read a clean file and insert all rows directly into DB."""
    config = TABLES[table_name]
    Model = apps.get_model('api', config['model'])

    df = read_file(path)
    if df.empty:
        return 0

    mapping = map_columns(list(df.columns), table_name)
    if not mapping:
        return 0

    objects = []
    for _, row in df.iterrows():
        normalized, is_valid, _ = normalize_row(row.to_dict(), mapping, config)
        if not is_valid:
            continue
        kwargs = _build_kwargs(normalized, Model)
        if kwargs:
            objects.append(Model(**kwargs))

    if objects:
        Model.objects.bulk_create(objects, batch_size=500)
    return len(objects)


def run_verification():
    """Run pipeline on clean files only, then compare DB against source files."""
    # 1. Clear all tables
    for table_name, config in TABLES.items():
        Model = apps.get_model('api', config['model'])
        Model.objects.all().delete()

    # 2. Insert clean files only
    inserted = {}
    for filename, table_name in CLEAN_FILES.items():
        path = os.path.join(CLEAN_DIR, filename)
        if not os.path.exists(path):
            continue
        count = _process_clean_file(path, table_name)
        inserted[table_name] = count

    # 3. Compare DB against source files
    results = []
    for filename, table_name in CLEAN_FILES.items():
        path = os.path.join(CLEAN_DIR, filename)
        if not os.path.exists(path):
            continue
        res = _verify_table(path, filename, table_name, inserted.get(table_name, 0))
        results.append(res)

    return results


def _verify_table(path, filename, table_name, rows_inserted):
    """Compare DB contents against a single clean source file."""
    config = TABLES[table_name]
    Model = apps.get_model('api', config['model'])
    key_field = config['key']

    df = read_file(path)
    mapping = map_columns(list(df.columns), table_name)
    if not mapping:
        return {
            'file': filename, 'table': table_name, 'status': 'no_mapping',
            'label': _table_label(table_name),
        }

    source_rows = {}
    for _, row in df.iterrows():
        normalized, is_valid, _ = normalize_row(row.to_dict(), mapping, config)
        if not is_valid:
            continue
        key_val = normalized.get(key_field)
        if key_val is None:
            continue
        if config['multi_row']:
            source_rows.setdefault(key_val, []).append(normalized)
        else:
            source_rows[key_val] = normalized

    db_rows = {}
    model_fields = _get_model_fields(Model)
    for obj in Model.objects.all().iterator():
        row = {}
        for f in model_fields:
            row[f] = getattr(obj, f, None)
        kv = row.get(key_field)
        if kv is None:
            continue
        if config['multi_row']:
            db_rows.setdefault(kv, []).append(row)
        else:
            db_rows[kv] = row

    mapped_fields = sorted(set(mapping.values()) & set(model_fields) - {key_field})

    if config['multi_row']:
        return _compare_multi_row(
            filename, table_name, key_field, mapped_fields,
            source_rows, db_rows, rows_inserted,
        )
    else:
        return _compare_single_row(
            filename, table_name, key_field, mapped_fields,
            source_rows, db_rows, rows_inserted,
        )


def _compare_single_row(filename, table_name, key_field, fields,
                         source_rows, db_rows, rows_inserted):
    src_keys = set(source_rows.keys())
    db_keys = set(db_rows.keys())
    matched_keys = src_keys & db_keys

    field_results = []
    all_mismatches = []
    total_cells = 0
    correct_cells = 0

    for field in fields:
        total = 0
        correct = 0
        mismatches = []
        for key in sorted(matched_keys):
            src_val = _norm_val(source_rows[key].get(field))
            db_val = _norm_val(db_rows[key].get(field))
            total += 1
            if _vals_match(src_val, db_val):
                correct += 1
            else:
                mismatches.append({
                    'key': str(key), 'field': field,
                    'expected': src_val, 'got': db_val,
                })
        acc = round(correct / total * 100, 1) if total > 0 else 100.0
        field_results.append({
            'field': field, 'total': total, 'correct': correct,
            'wrong': total - correct, 'accuracy': acc,
            'mismatches': mismatches[:5],
        })
        total_cells += total
        correct_cells += correct
        all_mismatches.extend(mismatches)

    overall = round(correct_cells / total_cells * 100, 1) if total_cells > 0 else 100.0

    return {
        'file': filename, 'table': table_name,
        'label': _table_label(table_name), 'status': 'verified',
        'source_rows': len(src_keys), 'db_rows': len(db_keys),
        'rows_inserted': rows_inserted,
        'matched_keys': len(matched_keys),
        'missing_from_db': len(src_keys - db_keys),
        'extra_in_db': len(db_keys - src_keys),
        'overall_accuracy': overall,
        'total_cells': total_cells, 'correct_cells': correct_cells,
        'wrong_cells': total_cells - correct_cells,
        'field_results': field_results, 'mismatch_sample': all_mismatches[:30],
    }


def _compare_multi_row(filename, table_name, key_field, fields,
                        source_rows, db_rows, rows_inserted):
    src_total = sum(len(v) for v in source_rows.values())
    db_total = sum(len(v) for v in db_rows.values())
    src_keys = set(source_rows.keys())
    db_keys = set(db_rows.keys())
    matched_keys = src_keys & db_keys

    row_count_match = 0
    row_count_mismatch = 0
    field_results = []
    all_mismatches = []
    total_cells = 0
    correct_cells = 0

    for key in sorted(matched_keys):
        src_list = source_rows[key]
        db_list = db_rows.get(key, [])
        if len(src_list) == len(db_list):
            row_count_match += 1
        else:
            row_count_mismatch += 1

    for field in fields:
        total = 0
        correct = 0
        mismatches = []
        for key in sorted(matched_keys):
            src_list = source_rows[key]
            db_list = db_rows.get(key, [])
            if not src_list or not db_list:
                continue
            src_val = _norm_val(src_list[0].get(field))
            db_val = _norm_val(db_list[0].get(field))
            total += 1
            if _vals_match(src_val, db_val):
                correct += 1
            else:
                if len(mismatches) < 5:
                    mismatches.append({
                        'key': str(key), 'field': field,
                        'expected': src_val, 'got': db_val,
                    })
        acc = round(correct / total * 100, 1) if total > 0 else 100.0
        field_results.append({
            'field': field, 'total': total, 'correct': correct,
            'wrong': total - correct, 'accuracy': acc,
            'mismatches': mismatches,
        })
        total_cells += total
        correct_cells += correct
        all_mismatches.extend(mismatches)

    overall = round(correct_cells / total_cells * 100, 1) if total_cells > 0 else 100.0

    return {
        'file': filename, 'table': table_name,
        'label': _table_label(table_name), 'status': 'verified',
        'source_rows': src_total, 'db_rows': db_total,
        'rows_inserted': rows_inserted,
        'matched_keys': len(matched_keys),
        'missing_from_db': len(src_keys - db_keys),
        'extra_in_db': len(db_keys - src_keys),
        'row_count_match': row_count_match,
        'row_count_mismatch': row_count_mismatch,
        'overall_accuracy': overall,
        'total_cells': total_cells, 'correct_cells': correct_cells,
        'wrong_cells': total_cells - correct_cells,
        'field_results': field_results, 'mismatch_sample': all_mismatches[:30],
    }


def _norm_val(v):
    if v is None:
        return ''
    s = str(v).strip()
    if s.lower() in ('nan', 'none', 'null', ''):
        return ''
    if re.match(r'^-?\d+\.0$', s):
        s = s[:-2]
    return s


def _vals_match(a, b):
    if a == b:
        return True
    if not a and not b:
        return True
    try:
        if abs(float(a) - float(b)) < 0.01:
            return True
    except (ValueError, TypeError):
        pass
    if len(a) >= 10 and len(b) >= 10 and a[:10] == b[:10]:
        return True
    return False


def _table_label(table_name):
    labels = {
        'import_labs_data': 'Lab Results',
        'import_icd10_data': 'ICD-10 / OPS',
        'import_device_motion_data': 'Device Motion (Hourly)',
        'import_device_1hz_motion_data': 'Device Motion (1Hz)',
        'import_medication_inpatient_data': 'Medications',
        'import_nursing_daily_reports_data': 'Nursing Reports',
    }
    return labels.get(table_name, table_name)


# ---------------------------------------------------------------------------
# Cross-Validation: prove the error pipeline output is correct
# ---------------------------------------------------------------------------

def run_cross_validation():
    """Run after the error pipeline. Validates DB contents via multiple strategies:

    1. Ground truth comparison — load clean files, compare overlapping case_ids cell-by-cell
    2. Cross-table join consistency — patient_id must agree across all tables for same case_id
    3. Referential integrity — case_id coverage across tables
    4. Duplicate detection — no duplicate primary keys in single-row tables
    5. Medical sanity checks — lab ranges, ICD-10 format, timestamp ordering
    """
    results = {
        'ground_truth': _validate_ground_truth(),
        'cross_table_joins': _validate_cross_table_joins(),
        'referential_integrity': _validate_referential_integrity(),
        'duplicate_check': _validate_no_duplicates(),
        'medical_sanity': _validate_medical_sanity(),
    }

    # Compute overall pass/fail
    all_checks = []
    for section in results.values():
        if isinstance(section, list):
            all_checks.extend(section)
        elif isinstance(section, dict) and 'checks' in section:
            all_checks.extend(section['checks'])

    passed = sum(1 for c in all_checks if c.get('passed', False))
    total = len(all_checks)
    results['summary'] = {
        'total_checks': total,
        'passed': passed,
        'failed': total - passed,
        'score': round(passed / total * 100, 1) if total > 0 else 0,
    }
    return results


def _validate_ground_truth():
    """Load clean files into memory, compare against error-pipeline DB contents.

    For each overlapping case_id: every non-null DB cell must match the clean source.
    This is the strongest proof — corrupted data, once processed, matches ground truth.
    """
    checks = []

    for filename, table_name in CLEAN_FILES.items():
        path = os.path.join(CLEAN_DIR, filename)
        if not os.path.exists(path):
            continue

        config = TABLES[table_name]
        Model = apps.get_model('api', config['model'])
        key_field = config['key']

        # Load clean data into memory (normalized)
        df = read_file(path)
        if df.empty:
            continue
        mapping = map_columns(list(df.columns), table_name)
        if not mapping:
            continue

        clean_rows = {}
        for _, row in df.iterrows():
            normalized, is_valid, _ = normalize_row(row.to_dict(), mapping, config)
            if not is_valid:
                continue
            kv = normalized.get(key_field)
            if kv is None:
                continue
            if config['multi_row']:
                clean_rows.setdefault(kv, []).append(normalized)
            else:
                clean_rows[kv] = normalized

        # Load DB data
        model_fields = _get_model_fields(Model)
        db_rows = {}
        for obj in Model.objects.all().iterator():
            row = {f: getattr(obj, f, None) for f in model_fields}
            kv = row.get(key_field)
            if kv is None:
                continue
            if config['multi_row']:
                db_rows.setdefault(kv, []).append(row)
            else:
                db_rows[kv] = row

        # Compare overlapping keys
        overlap_keys = set(clean_rows.keys()) & set(db_rows.keys())
        total_cells = 0
        matching_cells = 0
        mismatches = []

        mapped_fields = sorted(set(mapping.values()) & set(model_fields) - {key_field})

        for kv in sorted(overlap_keys):
            if config['multi_row']:
                # Compare first row of each group
                src = clean_rows[kv][0] if clean_rows[kv] else {}
                db = db_rows[kv][0] if db_rows.get(kv) else {}
            else:
                src = clean_rows[kv]
                db = db_rows[kv]

            for field in mapped_fields:
                sv = _norm_val(src.get(field))
                dv = _norm_val(db.get(field))
                if not sv and not dv:
                    continue  # Both empty — skip
                total_cells += 1
                if _vals_match(sv, dv):
                    matching_cells += 1
                elif len(mismatches) < 10:
                    mismatches.append({
                        'key': str(kv), 'field': field,
                        'clean': sv, 'db': dv,
                    })

        accuracy = round(matching_cells / total_cells * 100, 2) if total_cells > 0 else 100.0

        checks.append({
            'name': f'Ground truth: {_table_label(table_name)}',
            'passed': accuracy >= 99.0,
            'overlap_keys': len(overlap_keys),
            'clean_keys': len(clean_rows),
            'db_keys': len(db_rows),
            'total_cells': total_cells,
            'matching_cells': matching_cells,
            'accuracy': accuracy,
            'mismatches': mismatches,
        })

    return {'checks': checks}


def _validate_cross_table_joins():
    """JOIN tables on case_id and check that patient_id is consistent.

    If case_id=135 has patient_id=PAT-042 in nursing, it must also be PAT-042
    in device_motion, 1hz, and medication. Any contradiction = pipeline bug.
    """
    checks = []

    # Collect case_id → patient_id mappings from every table that has both
    table_mappings = {}
    tables_with_both = {
        'ImportDeviceMotionData': 'Device Motion',
        'ImportDevice1HzMotionData': 'Device 1Hz',
        'ImportMedicationInpatientData': 'Medications',
        'ImportNursingDailyReportsData': 'Nursing Reports',
    }

    for model_name, label in tables_with_both.items():
        Model = apps.get_model('api', model_name)
        mappings = {}
        for row in Model.objects.values('case_id', 'patient_id').distinct():
            cid = row.get('case_id')
            pid = row.get('patient_id')
            if cid and pid and str(pid).strip():
                mappings[cid] = str(pid).strip()
        table_mappings[label] = mappings

    # Pairwise compare: for every pair of tables, check that overlapping
    # case_ids have the SAME patient_id
    table_names = list(table_mappings.keys())
    for i in range(len(table_names)):
        for j in range(i + 1, len(table_names)):
            t1, t2 = table_names[i], table_names[j]
            m1, m2 = table_mappings[t1], table_mappings[t2]
            overlap = set(m1.keys()) & set(m2.keys())
            conflicts = []
            for cid in sorted(overlap):
                if m1[cid] != m2[cid]:
                    if len(conflicts) < 5:
                        conflicts.append({
                            'case_id': cid,
                            f'{t1}_patient_id': m1[cid],
                            f'{t2}_patient_id': m2[cid],
                        })

            checks.append({
                'name': f'JOIN {t1} ↔ {t2} on case_id→patient_id',
                'passed': len(conflicts) == 0,
                'overlapping_case_ids': len(overlap),
                'conflicts': len([cid for cid in overlap if m1[cid] != m2[cid]]),
                'conflict_samples': conflicts,
            })

    # Also check: each case_id maps to exactly ONE patient_id globally
    global_map = {}
    for label, mappings in table_mappings.items():
        for cid, pid in mappings.items():
            global_map.setdefault(cid, set()).add(pid)

    multi_patient = {cid: pids for cid, pids in global_map.items() if len(pids) > 1}
    checks.append({
        'name': 'Global case_id→patient_id is 1:1 (no contradictions)',
        'passed': len(multi_patient) == 0,
        'total_case_ids': len(global_map),
        'contradictions': len(multi_patient),
        'contradiction_samples': [
            {'case_id': cid, 'patient_ids': sorted(pids)}
            for cid, pids in list(multi_patient.items())[:5]
        ],
    })

    return {'checks': checks}


def _validate_referential_integrity():
    """Check case_id coverage across tables.

    E.g., what % of labs case_ids also appear in nursing? High coverage = good signal.
    """
    checks = []

    # Collect case_ids per table
    case_ids = {}
    for table_name, config in TABLES.items():
        Model = apps.get_model('api', config['model'])
        key_field = config['key']
        if key_field == 'case_id':
            ids = set(Model.objects.values_list('case_id', flat=True).distinct())
            case_ids[table_name] = ids
        else:
            # For patient_id-keyed tables, collect case_ids if they exist
            if hasattr(Model, 'case_id'):
                ids = set(Model.objects.values_list('case_id', flat=True).distinct())
                ids.discard(None)
                case_ids[table_name] = ids

    # Pairwise coverage
    table_names = list(case_ids.keys())
    for i in range(len(table_names)):
        for j in range(i + 1, len(table_names)):
            t1, t2 = table_names[i], table_names[j]
            s1, s2 = case_ids[t1], case_ids[t2]
            if not s1 or not s2:
                continue
            overlap = s1 & s2
            coverage = round(len(overlap) / min(len(s1), len(s2)) * 100, 1) if min(len(s1), len(s2)) > 0 else 0

            checks.append({
                'name': f'case_id overlap: {_table_label(t1)} ↔ {_table_label(t2)}',
                'passed': True,  # Informational
                f'{_table_label(t1)}_count': len(s1),
                f'{_table_label(t2)}_count': len(s2),
                'overlap': len(overlap),
                'coverage_pct': coverage,
            })

    return {'checks': checks}


def _validate_no_duplicates():
    """Verify no duplicate primary keys in single-row tables."""
    checks = []

    for table_name, config in TABLES.items():
        if config['multi_row']:
            continue
        Model = apps.get_model('api', config['model'])
        key_field = config['key']

        from django.db.models import Count
        dupes = (
            Model.objects.values(key_field)
            .annotate(cnt=Count('id'))
            .filter(cnt__gt=1)
        )
        dupe_list = list(dupes[:5])
        checks.append({
            'name': f'No duplicate {key_field} in {_table_label(table_name)}',
            'passed': len(dupe_list) == 0,
            'total_rows': Model.objects.count(),
            'duplicate_keys': len(list(dupes)),
            'samples': [{key_field: d[key_field], 'count': d['cnt']} for d in dupe_list],
        })

    return {'checks': checks}


def _validate_medical_sanity():
    """Domain-specific sanity checks on actual data values."""
    checks = []

    # 1. Lab value ranges — sodium should be 100-180, potassium 2-8, etc.
    LabModel = apps.get_model('api', 'ImportLabsData')
    lab_ranges = {
        'sodium_mmol_l': (100, 180, 'Sodium'),
        'potassium_mmol_l': (2.0, 8.0, 'Potassium'),
        'hemoglobin_g_dl': (3.0, 25.0, 'Hemoglobin'),
        'crp_mg_l': (0, 500, 'CRP'),
        'glucose_mg_dl': (20, 800, 'Glucose'),
    }
    for field, (low, high, label) in lab_ranges.items():
        total = 0
        in_range = 0
        outliers = []
        for obj in LabModel.objects.all().iterator():
            val_str = getattr(obj, field, '')
            if not val_str or str(val_str).strip() == '':
                continue
            try:
                val = float(str(val_str).replace(',', '.'))
            except (ValueError, TypeError):
                continue
            total += 1
            if low <= val <= high:
                in_range += 1
            elif len(outliers) < 3:
                outliers.append({'case_id': obj.case_id, field: val_str})

        pct = round(in_range / total * 100, 1) if total > 0 else 100.0
        checks.append({
            'name': f'{label} in range [{low}-{high}]',
            'passed': pct >= 95.0,
            'total_values': total,
            'in_range': in_range,
            'pct_in_range': pct,
            'outlier_samples': outliers,
        })

    # 2. ICD-10 code format: should match pattern like A00-Z99 with optional subcode
    IcdModel = apps.get_model('api', 'ImportIcd10Data')
    icd_total = 0
    icd_valid = 0
    icd_bad = []
    icd_pattern = re.compile(r'^[A-Z]\d{2}(\.\d{1,2})?$', re.IGNORECASE)
    for obj in IcdModel.objects.all().iterator():
        code = str(getattr(obj, 'primary_icd10_code', '') or '').strip()
        if not code:
            continue
        icd_total += 1
        if icd_pattern.match(code):
            icd_valid += 1
        elif len(icd_bad) < 5:
            icd_bad.append({'case_id': obj.case_id, 'code': code})

    icd_pct = round(icd_valid / icd_total * 100, 1) if icd_total > 0 else 100.0
    checks.append({
        'name': 'ICD-10 codes match valid format (X00.00)',
        'passed': icd_pct >= 90.0,
        'total_codes': icd_total,
        'valid_codes': icd_valid,
        'pct_valid': icd_pct,
        'invalid_samples': icd_bad,
    })

    # 3. Timestamps are chronologically reasonable (2020-2030 range)
    DeviceModel = apps.get_model('api', 'ImportDeviceMotionData')
    ts_total = 0
    ts_reasonable = 0
    from datetime import datetime
    from django.utils import timezone
    ts_low = timezone.make_aware(datetime(2020, 1, 1))
    ts_high = timezone.make_aware(datetime(2030, 12, 31))
    for obj in DeviceModel.objects.only('timestamp').all()[:1000].iterator():
        ts = obj.timestamp
        if ts is None:
            continue
        ts_total += 1
        if ts_low <= ts <= ts_high:
            ts_reasonable += 1

    ts_pct = round(ts_reasonable / ts_total * 100, 1) if ts_total > 0 else 100.0
    checks.append({
        'name': 'Device motion timestamps in 2020-2030 range',
        'passed': ts_pct >= 95.0,
        'total_timestamps': ts_total,
        'reasonable': ts_reasonable,
        'pct_reasonable': ts_pct,
    })

    # 4. Nursing notes are non-empty text (not just whitespace)
    NursingModel = apps.get_model('api', 'ImportNursingDailyReportsData')
    note_total = NursingModel.objects.count()
    note_with_text = 0
    for obj in NursingModel.objects.only('nursing_note_free_text').all().iterator():
        txt = str(getattr(obj, 'nursing_note_free_text', '') or '').strip()
        if len(txt) > 5:
            note_with_text += 1

    note_pct = round(note_with_text / note_total * 100, 1) if note_total > 0 else 100.0
    checks.append({
        'name': 'Nursing notes contain meaningful text (>5 chars)',
        'passed': note_pct >= 90.0,
        'total_notes': note_total,
        'with_text': note_with_text,
        'pct_with_text': note_pct,
    })

    return {'checks': checks}


# ---------------------------------------------------------------------------
# Accuracy Test: error pipeline → compare against clean ground truth
# ---------------------------------------------------------------------------

def run_accuracy_test():
    """Full end-to-end accuracy test:
    1. Clear all tables
    2. Run full DB-insertion error pipeline (iterative insert + disambiguation)
    3. Load clean files as ground truth
    4. Compare every DB cell against ground truth, per table and per field

    Returns detailed per-table, per-field accuracy with mismatch samples.
    """
    # ── Step 1: Run the DB-insertion error pipeline ──
    from .pipeline_db import run_pipeline as run_db_pipeline
    pipeline_result = run_db_pipeline()

    # ── Step 2: Load clean ground truth into memory ──
    ground_truth = {}
    for filename, table_name in CLEAN_FILES.items():
        path = os.path.join(CLEAN_DIR, filename)
        if not os.path.exists(path):
            continue
        config = TABLES[table_name]
        df = read_file(path)
        if df.empty:
            continue
        mapping = map_columns(list(df.columns), table_name)
        if not mapping:
            continue

        rows = {}
        for _, row in df.iterrows():
            normalized, is_valid, _ = normalize_row(row.to_dict(), mapping, config)
            if not is_valid:
                continue
            kv = normalized.get(config['key'])
            if kv is None:
                continue
            if config['multi_row']:
                rows.setdefault(kv, []).append(normalized)
            else:
                rows[kv] = normalized
        ground_truth[table_name] = rows

    # ── Step 3: Compare DB against ground truth per table ──
    table_results = []
    overall_total_cells = 0
    overall_correct_cells = 0

    for table_name, clean_rows in ground_truth.items():
        config = TABLES[table_name]
        Model = apps.get_model('api', config['model'])
        key_field = config['key']

        # Load DB data
        model_fields = _get_model_fields(Model)
        db_rows = {}
        for obj in Model.objects.all().iterator():
            row = {f: getattr(obj, f, None) for f in model_fields}
            kv = row.get(key_field)
            if kv is None:
                continue
            if config['multi_row']:
                db_rows.setdefault(kv, []).append(row)
            else:
                db_rows[kv] = row

        clean_keys = set(clean_rows.keys())
        db_keys = set(db_rows.keys())
        matched_keys = clean_keys & db_keys
        missing_keys = clean_keys - db_keys
        extra_keys = db_keys - clean_keys

        # Get mapped fields for comparison
        clean_filename = [f for f, t in CLEAN_FILES.items() if t == table_name][0]
        clean_path = os.path.join(CLEAN_DIR, clean_filename)
        mapping = map_columns(list(read_file(clean_path).columns), table_name)
        compare_fields = sorted(
            set(mapping.values()) & set(model_fields) - {key_field, 'source_clinic'}
        )

        field_results = []
        table_total_cells = 0
        table_correct_cells = 0
        table_mismatches = []

        for field in compare_fields:
            total = 0
            correct = 0
            mismatches = []

            for kv in sorted(matched_keys):
                if config['multi_row']:
                    clean_list = clean_rows[kv]
                    db_list = db_rows.get(kv, [])
                    if not clean_list or not db_list:
                        continue
                    sv = _norm_val(clean_list[0].get(field))
                    dv = _norm_val(db_list[0].get(field))
                else:
                    sv = _norm_val(clean_rows[kv].get(field))
                    dv = _norm_val(db_rows[kv].get(field))

                if not sv and not dv:
                    continue
                total += 1
                if _vals_match(sv, dv):
                    correct += 1
                elif len(mismatches) < 3:
                    mismatches.append({
                        'key': str(kv), 'expected': sv, 'got': dv,
                    })

            acc = round(correct / total * 100, 1) if total > 0 else 100.0
            field_results.append({
                'field': field,
                'total': total,
                'correct': correct,
                'wrong': total - correct,
                'accuracy': acc,
                'mismatches': mismatches,
            })
            table_total_cells += total
            table_correct_cells += correct
            table_mismatches.extend(
                [dict(m, field=field) for m in mismatches]
            )

        table_accuracy = round(
            table_correct_cells / table_total_cells * 100, 2
        ) if table_total_cells > 0 else 100.0

        p_table = pipeline_result.get('tables', {}).get(table_name, {})

        table_results.append({
            'table': table_name,
            'label': _table_label(table_name),
            'clean_rows': len(clean_keys),
            'db_rows': len(db_keys),
            'matched_keys': len(matched_keys),
            'missing_from_db': len(missing_keys),
            'extra_in_db': len(extra_keys),
            'recovery_rate': round(
                len(matched_keys) / len(clean_keys) * 100, 1
            ) if clean_keys else 100.0,
            'error_rows_ingested': p_table.get('error_rows_total', 0),
            'rows_inserted': p_table.get('inserted', 0),
            'corrupted_dropped': p_table.get('corrupted_remaining', 0),
            'overall_accuracy': table_accuracy,
            'total_cells': table_total_cells,
            'correct_cells': table_correct_cells,
            'wrong_cells': table_total_cells - table_correct_cells,
            'field_results': field_results,
            'mismatch_sample': table_mismatches[:20],
        })

        overall_total_cells += table_total_cells
        overall_correct_cells += table_correct_cells

    overall_accuracy = round(
        overall_correct_cells / overall_total_cells * 100, 2
    ) if overall_total_cells > 0 else 100.0

    return {
        'status': 'completed',
        'pipeline_iterations': pipeline_result.get('iterations', 0),
        'overall_accuracy': overall_accuracy,
        'overall_total_cells': overall_total_cells,
        'overall_correct_cells': overall_correct_cells,
        'overall_wrong_cells': overall_total_cells - overall_correct_cells,
        'tables': table_results,
    }
