"""Upload → normalize → flag → edit → re-flag → export service.

In-memory session storage for the full data-cleaning workflow.

Mapping chain (ported from clinic_pipeline):
  1. Alias-based mapping (exact header match against TABLES aliases)
  2. LLM semantic matching for unmapped columns (if Ollama available)
  3. Content-based column inference (infer_columns — reference ranges, value
     patterns, positional heuristics)
  4. No-header detection: re-reads files with header=None when first row is data
"""
import csv
import hashlib
import io
import logging
import os
import re
import uuid
from collections import Counter

import pandas as pd

from .normalizer import (
    id_was_fuzzy,
    is_null,
    normalize_date,
    normalize_numeric,
    normalize_row,
    parse_id,
    strip_special,
)
from .reader import read_file
from .schema import (
    TABLES, detect_table, map_columns, infer_columns, has_real_headers,
)

logger = logging.getLogger(__name__)

# Module-level session store (single-user hackathon)
_sessions = {}

# Lab value ranges for out-of-range warnings
LAB_RANGES = {
    'sodium_mmol_l': (100, 180),
    'potassium_mmol_l': (2.0, 8.0),
    'hemoglobin_g_dl': (3.0, 25.0),
    'crp_mg_l': (0, 500),
    'glucose_mg_dl': (20, 800),
    'creatinine_mg_dl': (0.1, 15.0),
}

FLAG_ERROR = 'error'
FLAG_WARNING = 'warning'
FLAG_INFO = 'info'

DATE_FIELDS = frozenset({
    'timestamp', 'specimen_datetime', 'admission_date', 'discharge_date',
    'admission_datetime', 'discharge_datetime', 'order_start_datetime',
    'order_stop_datetime', 'administration_datetime', 'report_date',
})


# ---------------------------------------------------------------------------
# Clinic detection from filename
# ---------------------------------------------------------------------------

def _detect_clinic(filename):
    """Extract clinic identifier from filename.

    Recognizes patterns like:
      clinic_1_labs.csv → 'Clinic 1'
      clinic_2_device_1hz.csv → 'Clinic 2'
      Clinic3_medication.xlsx → 'Clinic 3'

    Returns clinic name string or None if not detected.
    """
    m = re.search(r'(?i)clinic[_\s-]?(\d+)', filename)
    if m:
        return f'Clinic {m.group(1)}'
    return None


# Filename patterns → table name (same as clinic_pipeline KNOWN_TYPES)
_FILENAME_TABLE_HINTS = {
    'icd_ops': 'import_icd10_data',
    'icd': 'import_icd10_data',
    'labs': 'import_labs_data',
    'lab': 'import_labs_data',
    'medication': 'import_medication_inpatient_data',
    'med': 'import_medication_inpatient_data',
    'nursing': 'import_nursing_daily_reports_data',
    'nurse': 'import_nursing_daily_reports_data',
    'device_1hz': 'import_device_1hz_motion_data',
    'device1hz': 'import_device_1hz_motion_data',
    'raw_1hz': 'import_device_1hz_motion_data',
    'device': 'import_device_motion_data',
    'motion': 'import_device_motion_data',
    'epaac': 'import_ac_data',
    'epac': 'import_ac_data',
    'ac_data': 'import_ac_data',
    'ac-data': 'import_ac_data',
}


def _detect_table_from_filename(filename):
    """Detect target table from filename patterns.

    Uses keyword matching against known data type patterns.
    Order matters: 'device_1hz' must be checked before 'device'.
    Returns table_name or None.
    """
    base = os.path.splitext(filename)[0].lower()

    # Check longest patterns first (device_1hz before device)
    for pattern in sorted(_FILENAME_TABLE_HINTS.keys(),
                          key=len, reverse=True):
        if pattern in base:
            return _FILENAME_TABLE_HINTS[pattern]
    return None


# ---------------------------------------------------------------------------
# Duplicate detection
# ---------------------------------------------------------------------------

def _file_fingerprint(df):
    """Hash sorted column names + first 5 rows to detect duplicate files."""
    cols = sorted(str(c).strip().lower() for c in df.columns)
    sample_rows = []
    for i, row in df.head(5).iterrows():
        vals = tuple(str(v).strip().lower() for v in row.values)
        sample_rows.append(vals)
    raw = repr((cols, sample_rows))
    return hashlib.sha256(raw.encode()).hexdigest()


# ---------------------------------------------------------------------------
# Per-row flagging
# ---------------------------------------------------------------------------

def _flag_row(normalized, original, mapping, table_config):
    """Generate flags for a single normalized row."""
    flags = []
    key_field = table_config['key']

    # missing_key: mandatory key is null
    key_val = normalized.get(key_field)
    if key_val is None or (isinstance(key_val, str) and not key_val.strip()):
        flags.append({
            'severity': FLAG_ERROR,
            'type': 'missing_key',
            'detail': f'Missing mandatory field: {key_field}',
        })

    # null_mandatory: case_id or patient_id null (beyond just the key)
    for mf in ('case_id', 'patient_id'):
        if mf in normalized and mf != key_field:
            v = normalized.get(mf)
            if v is None or (isinstance(v, str) and not v.strip()):
                flags.append({
                    'severity': FLAG_ERROR,
                    'type': 'null_mandatory',
                    'detail': f'Mandatory field {mf} is null',
                })

    # sparse_row: less than 30% of fields populated
    non_null = sum(
        1 for v in normalized.values()
        if v is not None and str(v).strip()
    )
    total = len(normalized)
    if total > 0 and non_null < total * 0.3:
        flags.append({
            'severity': FLAG_WARNING,
            'type': 'sparse_row',
            'detail': f'Only {non_null}/{total} fields populated',
        })

    # date_parse_fail: original had value but normalized to None
    for src_col, model_field in mapping.items():
        if model_field in DATE_FIELDS:
            raw = original.get(src_col)
            if raw is not None and str(raw).strip() and not is_null(raw):
                if normalized.get(model_field) is None:
                    flags.append({
                        'severity': FLAG_WARNING,
                        'type': 'date_parse_fail',
                        'detail': f'{model_field}: could not parse "{str(raw)[:40]}"',
                    })

    # special_char_cleaned: trailing special chars removed
    for src_col, model_field in mapping.items():
        raw = original.get(src_col)
        if raw is None:
            continue
        raw_s = str(raw).strip()
        if not raw_s:
            continue
        norm_v = normalized.get(model_field)
        if norm_v is not None and raw_s != str(norm_v):
            if re.search(r'[$^@#ß%&*üöä]+$', raw_s):
                flags.append({
                    'severity': FLAG_INFO,
                    'type': 'special_char_cleaned',
                    'detail': f'{model_field}: cleaned "{raw_s[:30]}"',
                })

    # id_fuzzy_resolved: ID was recovered from a garbled/typo prefix
    for id_field in ('case_id', 'patient_id'):
        if id_field not in mapping.values():
            continue
        # Find the source column that maps to this ID field
        for src_col, mf in mapping.items():
            if mf == id_field:
                raw = original.get(src_col)
                if raw is not None and not is_null(raw) and id_was_fuzzy(raw):
                    parsed = normalized.get(id_field)
                    flags.append({
                        'severity': FLAG_INFO,
                        'type': 'id_fuzzy_resolved',
                        'detail': (
                            f'{id_field}: "{str(raw).strip()}" '
                            f'resolved to {parsed} (fuzzy)'
                        ),
                    })
                break

    # value_out_of_range: lab values outside expected range
    for field, (lo, hi) in LAB_RANGES.items():
        v = normalized.get(field)
        if v is not None:
            try:
                fv = float(v)
                if fv < lo or fv > hi:
                    flags.append({
                        'severity': FLAG_WARNING,
                        'type': 'value_out_of_range',
                        'detail': f'{field}={fv} outside range [{lo}, {hi}]',
                    })
            except (ValueError, TypeError):
                pass

    return flags


def _flag_cross_row(rows, config):
    """Cross-row flagging: duplicate keys, key conflicts. Mutates flags."""
    key_field = config['key']
    multi_row = config.get('multi_row', False)

    # Group by primary key
    groups = {}
    for i, row in enumerate(rows):
        kv = row['normalized'].get(key_field)
        if kv is not None:
            groups.setdefault(kv, []).append(i)

    # Duplicate key in single-row tables
    if not multi_row:
        for key_val, indices in groups.items():
            if len(indices) > 1:
                # Find best row (most non-null fields)
                best_idx = max(
                    indices,
                    key=lambda i: sum(
                        1 for v in rows[i]['normalized'].values()
                        if v is not None and str(v).strip()
                    ),
                )
                for i in indices:
                    if i != best_idx:
                        # Remove old duplicate_key flags first
                        rows[i]['flags'] = [
                            f for f in rows[i]['flags']
                            if f['type'] != 'duplicate_key'
                        ]
                        rows[i]['flags'].append({
                            'severity': FLAG_WARNING,
                            'type': 'duplicate_key',
                            'detail': (
                                f'Duplicate {key_field}={key_val} '
                                f'({len(indices)} copies)'
                            ),
                        })
                # Ensure best row has no stale duplicate flag
                rows[best_idx]['flags'] = [
                    f for f in rows[best_idx]['flags']
                    if f['type'] != 'duplicate_key'
                ]

    # Key conflict: case_id ↔ patient_id mismatch
    secondary_key = None
    if key_field == 'case_id':
        secondary_key = 'patient_id'
    elif key_field == 'patient_id':
        secondary_key = 'case_id'

    if secondary_key:
        has_secondary = any(
            rows[i]['normalized'].get(secondary_key) not in (None, '')
            for indices in groups.values()
            for i in indices
        )
        if has_secondary:
            key_to_secondary = {}
            for key_val, indices in groups.items():
                sec_vals = []
                for i in indices:
                    sv = rows[i]['normalized'].get(secondary_key)
                    if sv is not None and str(sv).strip():
                        sec_vals.append(str(sv).strip())
                if sec_vals:
                    key_to_secondary[key_val] = Counter(
                        sec_vals
                    ).most_common(1)[0][0]

            for key_val, indices in groups.items():
                expected = key_to_secondary.get(key_val)
                if not expected:
                    continue
                for i in indices:
                    sv = rows[i]['normalized'].get(secondary_key)
                    if (
                        sv is not None
                        and str(sv).strip()
                        and str(sv).strip() != expected
                    ):
                        # Remove old conflict flags
                        rows[i]['flags'] = [
                            f for f in rows[i]['flags']
                            if f['type'] != 'key_conflict'
                        ]
                        rows[i]['flags'].append({
                            'severity': FLAG_ERROR,
                            'type': 'key_conflict',
                            'detail': (
                                f'{secondary_key}={sv} conflicts with majority '
                                f'{secondary_key}={expected} for '
                                f'{key_field}={key_val}'
                            ),
                        })


def _update_is_clean(row):
    """Set is_clean based on whether any ERROR-level flags exist."""
    row['is_clean'] = not any(
        f['severity'] == FLAG_ERROR for f in row['flags']
    )


def _compute_stats(rows):
    """Compute summary stats for a table's rows."""
    total = len(rows)
    clean = sum(1 for r in rows if r['is_clean'])
    errors = sum(
        1 for r in rows
        if any(f['severity'] == FLAG_ERROR for f in r['flags'])
    )
    warnings = sum(
        1 for r in rows
        if any(f['severity'] == FLAG_WARNING for f in r['flags'])
        and not any(f['severity'] == FLAG_ERROR for f in r['flags'])
    )

    flag_type_counts = {}
    for r in rows:
        for f in r['flags']:
            flag_type_counts[f['type']] = flag_type_counts.get(f['type'], 0) + 1

    return {
        'total_rows': total,
        'clean_rows': clean,
        'error_rows': errors,
        'warning_rows': warnings,
        'clean_pct': round(clean / total * 100, 1) if total > 0 else 100.0,
        'flag_types': flag_type_counts,
    }


# ---------------------------------------------------------------------------
# Upload & normalize
# ---------------------------------------------------------------------------

def upload_and_normalize(uploaded_files):
    """Process uploaded files: read, detect dupes, normalize, flag.

    Mapping chain per file:
      1. Alias-based mapping (exact header match)
      2. LLM semantic matching for unmapped columns (if available)
      3. Content-based column inference (infer_columns)
      4. No-header re-read if first row is data

    Args:
        uploaded_files: list of Django UploadedFile objects

    Returns:
        dict with session_id, files info, tables with rows/stats/flags
    """
    session_id = str(uuid.uuid4())
    session = {'files': [], 'tables': {}}

    fingerprints = {}

    for uf in uploaded_files:
        filename = uf.name
        clinic = _detect_clinic(filename)

        # Read into DataFrame (with no-header detection)
        df, had_no_headers = _read_uploaded_file(uf)
        if df.empty:
            session['files'].append({
                'name': filename,
                'status': 'error',
                'detail': 'Could not read file',
            })
            continue

        # Duplicate detection
        fp = _file_fingerprint(df)
        if fp in fingerprints:
            session['files'].append({
                'name': filename,
                'status': 'duplicate',
                'duplicate_of': fingerprints[fp],
            })
            continue
        fingerprints[fp] = filename

        # Detect target table — filename hint first, then header/content
        table_name = _detect_table_from_filename(filename)
        if not table_name:
            table_name = detect_table(list(df.columns), df)
        if not table_name:
            session['files'].append({
                'name': filename,
                'status': 'error',
                'detail': 'Could not detect target table',
            })
            continue

        config = TABLES[table_name]

        # Full mapping chain: alias → LLM → infer
        mapping, confidences, method = _get_column_mapping(
            df, table_name, had_no_headers,
        )

        if not mapping:
            session['files'].append({
                'name': filename,
                'status': 'error',
                'detail': f'No columns matched for table {table_name}',
            })
            continue

        # Compute average confidence
        avg_conf = 0.0
        if confidences:
            avg_conf = round(
                sum(confidences.values()) / len(confidences), 3
            )

        alerts = []
        if had_no_headers:
            alerts.append('No real headers detected; inferred from content')
        if avg_conf < 0.7 and confidences:
            alerts.append(
                f'Low avg confidence {avg_conf:.2f} for {len(mapping)} '
                f'mapped columns'
            )

        # Find unmapped columns
        all_cols = set(str(c) for c in df.columns)
        mapped_cols = set(str(c) for c in mapping.keys())
        unmapped = sorted(all_cols - mapped_cols)

        session['files'].append({
            'name': filename,
            'status': 'ok',
            'table': table_name,
            'clinic': clinic,
            'rows': len(df),
            'columns_mapped': len(mapping),
            'columns_total': len(df.columns),
            'unmapped_columns': unmapped,
            'mapping_method': method,
            'mapping_confidence': avg_conf,
            'alerts': alerts,
        })

        # Initialize table entry if needed
        if table_name not in session['tables']:
            session['tables'][table_name] = {
                'rows': [],
                'config': config,
                'mapping': mapping,
                'confidences': {str(k): v for k, v in confidences.items()},
                'method': method,
            }

        # Normalize and flag each row
        for idx, (_, raw_row) in enumerate(df.iterrows()):
            original = {col: str(val) if pd.notna(val) else ''
                        for col, val in raw_row.items()}
            normalized, _is_valid, _issues = normalize_row(
                original, mapping, config
            )
            flags = _flag_row(normalized, original, mapping, config)
            row_entry = {
                'idx': idx,
                'original': original,
                'normalized': normalized,
                'flags': flags,
                'is_clean': False,
                'edited': False,
                'source_file': filename,
                'clinic': clinic,
            }
            _update_is_clean(row_entry)
            session['tables'][table_name]['rows'].append(row_entry)

    # Cross-row flagging per table
    for table_name, table_data in session['tables'].items():
        _flag_cross_row(table_data['rows'], table_data['config'])
        for row in table_data['rows']:
            _update_is_clean(row)

    # Store session
    _sessions[session_id] = session

    # Build response
    return _build_session_response(session_id)


def _get_column_mapping(df, table_name, had_no_headers):
    """Get column mapping using the full chain: alias → LLM → infer.

    Returns (mapping, confidences, method) where method is one of:
      'alias', 'llm+alias', 'infer', 'none'
    """
    # Step 1: Try alias-based mapping (only if we have real named headers)
    if not had_no_headers:
        alias_mapping = map_columns(list(df.columns), table_name)
        config = TABLES.get(table_name, {})
        all_fields = set(config.get('aliases', {}).values())
        matched_fields = set(alias_mapping.values())
        coverage = len(matched_fields) / max(len(all_fields), 1)

        source_coverage = len(alias_mapping) / max(len(df.columns), 1)

        if coverage >= 0.5 and source_coverage >= 0.5:
            confidences = {col: 1.0 for col in alias_mapping}
            return alias_mapping, confidences, 'alias'

        # Step 2: Alias coverage is low — try LLM semantic matching
        try:
            from . import llm_service
            if llm_service.is_available():
                unmapped_cols = [c for c in df.columns
                                 if c not in alias_mapping]
                remaining_fields = [f for f in all_fields
                                    if f not in matched_fields]
                if unmapped_cols and remaining_fields:
                    llm_matches = llm_service.semantic_column_match(
                        [str(c) for c in unmapped_cols],
                        list(remaining_fields),
                        table_context=table_name,
                    )
                    for src_str, (target, conf) in llm_matches.items():
                        for col in unmapped_cols:
                            if (str(col) == src_str
                                    and target not in alias_mapping.values()):
                                alias_mapping[col] = target
                                break

                    matched_fields = set(alias_mapping.values())
                    new_coverage = len(matched_fields) / max(len(all_fields), 1)
                    if new_coverage >= 0.3:
                        confidences = {}
                        for col in alias_mapping:
                            src_str = str(col)
                            if src_str in llm_matches:
                                confidences[col] = llm_matches[src_str][1]
                            else:
                                confidences[col] = 1.0
                        return alias_mapping, confidences, 'llm+alias'
        except (ImportError, Exception):
            pass

        # If alias got some matches (even <50%), still use it before falling
        # through to infer — combine alias + infer
        if alias_mapping:
            # Try infer for the unmapped columns
            inferred, inf_conf = infer_columns(df, table_name=table_name)
            if inferred:
                # Merge: alias takes precedence
                combined = dict(alias_mapping)
                combined_conf = {col: 1.0 for col in alias_mapping}
                for col, target in inferred.items():
                    if col not in combined and target not in combined.values():
                        combined[col] = target
                        combined_conf[col] = inf_conf.get(col, 0.7)
                if len(combined) > len(alias_mapping):
                    return combined, combined_conf, 'alias+infer'
            # Return alias-only if it matched anything
            confidences = {col: 1.0 for col in alias_mapping}
            return alias_mapping, confidences, 'alias'

    # Step 3: Content-based inference (no headers or alias failed completely)
    inferred, confidences = infer_columns(df, table_name=table_name)
    if inferred:
        return inferred, confidences, 'infer'

    return {}, {}, 'none'


def _read_uploaded_file(uploaded_file):
    """Read a Django UploadedFile into a DataFrame.

    Returns (df, had_no_headers) where had_no_headers indicates the first row
    was data and the file was re-read with header=None.
    """
    filename = uploaded_file.name.lower()
    content = uploaded_file.read()

    df = pd.DataFrame()

    if filename.endswith('.xlsx') or filename.endswith('.xls'):
        try:
            df = pd.read_excel(
                io.BytesIO(content), dtype=str, engine='openpyxl'
            )
            # Handle CSV-in-Excel: data crammed into one column as
            # comma-separated text
            if len(df.columns) > 0 and ',' in str(df.columns[0]):
                raw = pd.read_excel(
                    io.BytesIO(content), dtype=str, engine='openpyxl',
                    header=None,
                )
                lines = []
                for _, row in raw.iterrows():
                    parts = [
                        str(v) for v in row.values
                        if v is not None and str(v).strip() != 'nan'
                    ]
                    lines.append(','.join(parts))
                if lines:
                    text = '\n'.join(lines)
                    try:
                        df = pd.read_csv(
                            io.StringIO(text), dtype=str,
                            on_bad_lines='skip',
                        )
                    except Exception:
                        pass
        except Exception:
            return pd.DataFrame(), False
    elif filename.endswith('.pdf'):
        import tempfile
        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tmp:
            tmp.write(content)
            tmp.flush()
            df = read_file(tmp.name)
    else:
        # CSV — use first-line column-count heuristic for separator
        text = content.decode('utf-8', errors='replace')
        sep = _sniff_sep_from_text(text)
        try:
            df = pd.read_csv(
                io.StringIO(text), sep=sep, dtype=str, on_bad_lines='skip'
            )
        except Exception:
            try:
                text = content.decode('latin-1', errors='replace')
                df = pd.read_csv(
                    io.StringIO(text), sep=sep, dtype=str,
                    on_bad_lines='skip',
                )
            except Exception:
                return pd.DataFrame(), False

    if len(df.columns) == 0:
        return df, False

    # Check if headers are real or if first row is data.
    # Also check when df has 0 rows — the single data line was consumed as
    # column names (common for 1-line CSVs without headers).
    if not has_real_headers(df) or (df.empty and len(df.columns) > 0):
        # Re-read without headers
        if filename.endswith('.xlsx') or filename.endswith('.xls'):
            try:
                df = pd.read_excel(
                    io.BytesIO(content), dtype=str, header=None,
                    engine='openpyxl',
                )
            except Exception:
                return pd.DataFrame(), False
        elif not filename.endswith('.pdf'):
            text = content.decode('utf-8', errors='replace')
            sep = _sniff_sep_from_text(text)
            try:
                df = pd.read_csv(
                    io.StringIO(text), sep=sep, dtype=str, header=None,
                    on_bad_lines='skip',
                )
            except Exception:
                return pd.DataFrame(), False
        return df, True

    return df, False


def _sniff_sep_from_text(text):
    """Auto-detect CSV separator from text using first-line column count."""
    first_line = text.split('\n')[0] if text else ''
    best_sep = ','
    best_count = 1
    for sep in [',', ';', '\t', '|']:
        count = first_line.count(sep) + 1
        if count > best_count:
            best_count = count
            best_sep = sep
    return best_sep


# ---------------------------------------------------------------------------
# Edit
# ---------------------------------------------------------------------------

def edit_row(session_id, table_name, row_index, field, value):
    """Edit a single cell, re-normalize, re-flag the whole table.

    Returns updated row and table stats, or error dict.
    """
    session = _sessions.get(session_id)
    if not session:
        return {'error': 'Session not found'}

    table_data = session['tables'].get(table_name)
    if not table_data:
        return {'error': f'Table {table_name} not found in session'}

    if row_index < 0 or row_index >= len(table_data['rows']):
        return {'error': f'Row index {row_index} out of range'}

    row = table_data['rows'][row_index]
    config = table_data['config']
    mapping = table_data['mapping']

    # Apply edit to normalized data
    row['normalized'][field] = _normalize_single_value(field, value, config)
    row['edited'] = True

    # Re-flag this row (clear old single-row flags, keep cross-row for now)
    row['flags'] = _flag_row(
        row['normalized'], row['original'], mapping, config
    )

    # Re-run cross-row flagging on entire table
    _flag_cross_row(table_data['rows'], config)
    for r in table_data['rows']:
        _update_is_clean(r)

    return {
        'row': _serialize_row(row),
        'table_stats': _compute_stats(table_data['rows']),
    }


def bulk_edit(session_id, table_name, edits):
    """Apply multiple edits, re-flag once.

    edits: list of {row_index, field, value}
    Returns updated table stats and count of rows updated.
    """
    session = _sessions.get(session_id)
    if not session:
        return {'error': 'Session not found'}

    table_data = session['tables'].get(table_name)
    if not table_data:
        return {'error': f'Table {table_name} not found in session'}

    config = table_data['config']
    mapping = table_data['mapping']
    rows = table_data['rows']
    rows_updated = set()

    for edit in edits:
        ri = edit['row_index']
        if ri < 0 or ri >= len(rows):
            continue
        row = rows[ri]
        row['normalized'][edit['field']] = _normalize_single_value(
            edit['field'], edit['value'], config
        )
        row['edited'] = True
        rows_updated.add(ri)

    # Re-flag all edited rows individually
    for ri in rows_updated:
        rows[ri]['flags'] = _flag_row(
            rows[ri]['normalized'], rows[ri]['original'], mapping, config
        )

    # Cross-row flagging once
    _flag_cross_row(rows, config)
    for r in rows:
        _update_is_clean(r)

    return {
        'table_stats': _compute_stats(rows),
        'rows_updated': len(rows_updated),
    }


def _normalize_single_value(field, value, config):
    """Normalize a single value based on field name."""
    if is_null(value):
        return None
    if field == 'case_id':
        return parse_id(value)
    if field == 'patient_id':
        pid = parse_id(value)
        return str(pid) if pid is not None else strip_special(value)
    if field in DATE_FIELDS:
        return normalize_date(value)
    if field == 'gender':
        from .normalizer import normalize_gender
        return normalize_gender(value)
    if field.endswith('_flag'):
        from .normalizer import normalize_flag
        return normalize_flag(value)
    # Numeric fields (lab values, refs, etc.)
    nv = normalize_numeric(value)
    if nv is not None:
        return nv
    return strip_special(value)


# ---------------------------------------------------------------------------
# Re-flag
# ---------------------------------------------------------------------------

def reflag_table(session_id, table_name):
    """Re-run all flagging on a session table."""
    session = _sessions.get(session_id)
    if not session:
        return {'error': 'Session not found'}

    table_data = session['tables'].get(table_name)
    if not table_data:
        return {'error': f'Table {table_name} not found in session'}

    config = table_data['config']
    mapping = table_data['mapping']

    for row in table_data['rows']:
        row['flags'] = _flag_row(
            row['normalized'], row['original'], mapping, config
        )

    _flag_cross_row(table_data['rows'], config)
    for row in table_data['rows']:
        _update_is_clean(row)

    return {
        'table_stats': _compute_stats(table_data['rows']),
        'rows': [_serialize_row(r) for r in table_data['rows']],
    }


# ---------------------------------------------------------------------------
# Export
# ---------------------------------------------------------------------------

def export_clean_csv(session_id, table_name):
    """Export clean rows as CSV string.

    Returns (csv_string, column_names) or (None, error_message).
    """
    session = _sessions.get(session_id)
    if not session:
        return None, 'Session not found'

    table_data = session['tables'].get(table_name)
    if not table_data:
        return None, f'Table {table_name} not found in session'

    # Get target schema columns from mapping values
    mapping = table_data['mapping']
    columns = sorted(set(mapping.values()))

    clean_rows = [r for r in table_data['rows'] if r['is_clean']]

    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=columns, extrasaction='ignore')
    writer.writeheader()
    for row in clean_rows:
        writer.writerow(
            {k: (v if v is not None else '') for k, v in row['normalized'].items()}
        )

    return output.getvalue(), columns


def export_clinic_zip(session_id, clinic_name):
    """Export all clean data for a clinic as a ZIP of CSV files.

    Each table that has rows from the given clinic gets its own CSV file,
    using the DB schema column names.

    Returns (zip_bytes, filename) or (None, error_message).
    """
    import zipfile

    session = _sessions.get(session_id)
    if not session:
        return None, 'Session not found'

    buf = io.BytesIO()
    file_count = 0
    safe_name = clinic_name.lower().replace(' ', '_')

    with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as zf:
        for table_name, table_data in session['tables'].items():
            mapping = table_data['mapping']
            columns = sorted(set(mapping.values()))

            # Filter to clean rows belonging to this clinic
            clinic_rows = [
                r for r in table_data['rows']
                if r.get('clinic') == clinic_name and r['is_clean']
            ]
            if not clinic_rows:
                continue

            csv_buf = io.StringIO()
            writer = csv.DictWriter(
                csv_buf, fieldnames=columns, extrasaction='ignore',
            )
            writer.writeheader()
            for row in clinic_rows:
                writer.writerow(
                    {k: (v if v is not None else '')
                     for k, v in row['normalized'].items()}
                )

            zf.writestr(f'{safe_name}_{table_name}.csv', csv_buf.getvalue())
            file_count += 1

    if file_count == 0:
        return None, f'No clean data found for {clinic_name}'

    return buf.getvalue(), f'{safe_name}_export.zip'


# ---------------------------------------------------------------------------
# Session retrieval
# ---------------------------------------------------------------------------

def get_session(session_id):
    """Get full session state."""
    if session_id not in _sessions:
        return {'error': 'Session not found'}
    return _build_session_response(session_id)


def _build_session_response(session_id):
    """Build the full response for a session."""
    session = _sessions[session_id]
    tables_response = {}

    for table_name, table_data in session['tables'].items():
        rows = table_data['rows']
        tables_response[table_name] = {
            'rows': [_serialize_row(r) for r in rows],
            'stats': _compute_stats(rows),
            'mapping': {str(k): v for k, v in table_data['mapping'].items()},
            'confidences': table_data.get('confidences', {}),
            'method': table_data.get('method', 'unknown'),
        }

    # Build clinic summary from files
    clinics = {}
    for f in session['files']:
        c = f.get('clinic')
        if c and f.get('status') == 'ok':
            if c not in clinics:
                clinics[c] = {'files': [], 'tables': set(), 'total_rows': 0}
            clinics[c]['files'].append(f['name'])
            clinics[c]['tables'].add(f['table'])
            clinics[c]['total_rows'] += f.get('rows', 0)
    # Serialize sets to lists
    clinics_list = [
        {'name': name, 'files': info['files'],
         'tables': sorted(info['tables']), 'total_rows': info['total_rows']}
        for name, info in sorted(clinics.items())
    ]

    return {
        'session_id': session_id,
        'files': session['files'],
        'tables': tables_response,
        'clinics': clinics_list,
    }


def _serialize_row(row):
    """Serialize a row for JSON response."""
    return {
        'idx': row['idx'],
        'original': {k: (str(v) if v is not None else None) for k, v in row['original'].items()},
        'normalized': {k: (str(v) if v is not None else None) for k, v in row['normalized'].items()},
        'flags': row['flags'],
        'is_clean': row['is_clean'],
        'edited': row['edited'],
        'source_file': row.get('source_file', ''),
        'clinic': row.get('clinic'),
    }


# ---------------------------------------------------------------------------
# Mapping management
# ---------------------------------------------------------------------------

def update_mapping(session_id, table_name, new_mapping):
    """Update column mapping for a table and re-normalize all rows.

    new_mapping: {source_col: model_field} — full replacement mapping.
    Re-normalizes every row from original data using the new mapping.
    Returns updated session table data.
    """
    session = _sessions.get(session_id)
    if not session:
        return {'error': 'Session not found'}

    table_data = session['tables'].get(table_name)
    if not table_data:
        return {'error': f'Table {table_name} not found in session'}

    config = table_data['config']
    old_mapping = table_data['mapping']

    # Update mapping
    table_data['mapping'] = new_mapping

    # Re-normalize all rows from original data
    for row in table_data['rows']:
        normalized, _is_valid, _issues = normalize_row(
            row['original'], new_mapping, config
        )
        row['normalized'] = normalized
        row['flags'] = _flag_row(normalized, row['original'], new_mapping, config)

    # Cross-row flagging
    _flag_cross_row(table_data['rows'], config)
    for row in table_data['rows']:
        _update_is_clean(row)

    return {
        'mapping': new_mapping,
        'stats': _compute_stats(table_data['rows']),
        'rows': [_serialize_row(r) for r in table_data['rows']],
    }


def export_mapped_csv(session_id, table_name, clean_only=False):
    """Export rows as CSV with mapped schema column names.

    Args:
        clean_only: if True, only export clean rows; otherwise export all.

    Returns (csv_string, filename) or (None, error_message).
    """
    session = _sessions.get(session_id)
    if not session:
        return None, 'Session not found'

    table_data = session['tables'].get(table_name)
    if not table_data:
        return None, f'Table {table_name} not found in session'

    mapping = table_data['mapping']
    columns = sorted(set(mapping.values()))

    rows = table_data['rows']
    if clean_only:
        rows = [r for r in rows if r['is_clean']]

    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=columns, extrasaction='ignore')
    writer.writeheader()
    for row in rows:
        writer.writerow(
            {k: (v if v is not None else '') for k, v in row['normalized'].items()}
        )

    suffix = '_clean' if clean_only else '_mapped'
    return output.getvalue(), f'{table_name}{suffix}.csv'


def get_available_fields(table_name):
    """Get all available model fields for a target table."""
    config = TABLES.get(table_name)
    if not config:
        return []
    return sorted(config.get('aliases', {}).values())
