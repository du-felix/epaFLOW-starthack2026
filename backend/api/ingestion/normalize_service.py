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
    get_sid_to_field_map,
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
# epaAC long-format → wide-format pivoting
# ---------------------------------------------------------------------------

_AC_LONG_HEADER_COLS = {'fallid', 'pid', 'einschätzung', 'aufnahme',
                        'entlassund', 'station', 'account'}
_AC_LONG_SID_COL = 'sid'
_AC_LONG_VAL_COL = 'sid_value'


def _is_ac_long_format(df):
    """Check if a DataFrame is epaAC long format (9 cols with SID/SID_value)."""
    cols = {str(c).strip().lower() for c in df.columns}
    return (_AC_LONG_SID_COL in cols and _AC_LONG_VAL_COL in cols
            and len(df.columns) <= 12)


def _pivot_ac_long_to_wide(df):
    """Pivot epaAC long format (one SID per row) to wide format (one row per
    assessment with SID values as columns).

    Groups by (FallID, PID, Einschätzung, Aufnahme, Entlassund, Station,
    Account) and maps each SID to its E0I/E2I field name.

    Returns a wide DataFrame ready for normal normalization.
    """
    sid_map = get_sid_to_field_map()
    if not sid_map:
        logger.warning('SID→field map is empty; cannot pivot epaAC long format')
        return df

    # Normalize column names for lookup
    col_lower = {str(c).strip().lower(): c for c in df.columns}
    sid_col = col_lower.get(_AC_LONG_SID_COL)
    val_col = col_lower.get(_AC_LONG_VAL_COL)
    if not sid_col or not val_col:
        return df

    # Identify header columns (everything except SID and SID_value)
    header_cols = [c for c in df.columns
                   if str(c).strip().lower() not in {_AC_LONG_SID_COL,
                                                     _AC_LONG_VAL_COL}]

    # Group by header columns to form assessments
    groups = {}
    for _, row in df.iterrows():
        # Build group key from header columns
        key_parts = tuple(str(row.get(c, '')).strip() for c in header_cols)
        if key_parts not in groups:
            groups[key_parts] = {c: row[c] for c in header_cols}

        sid = str(row[sid_col]).strip()
        val = str(row[val_col]).strip() if pd.notna(row[val_col]) else ''

        # Map SID to field name
        field = sid_map.get(sid)
        if field:
            groups[key_parts][field] = val
        else:
            # Keep unmapped SIDs as-is (they might be sub-SIDs with values)
            groups[key_parts][sid] = val

    if not groups:
        return df

    wide_rows = list(groups.values())
    wide_df = pd.DataFrame(wide_rows).fillna('')

    # Rename header columns to their alias targets
    ac_aliases = TABLES['import_ac_data']['aliases']
    alias_lower = {k.lower(): v for k, v in ac_aliases.items()}
    rename_map = {}
    for c in header_cols:
        target = alias_lower.get(str(c).strip().lower())
        if target and c in wide_df.columns:
            rename_map[c] = target
    wide_df.rename(columns=rename_map, inplace=True)

    # Deduplicate column names: when a header column (e.g. 'Einschätzung') and
    # a SID entry both rename to the same field, keep the rightmost (last) one.
    if wide_df.columns.duplicated().any():
        seen = {}
        for i, col in enumerate(wide_df.columns):
            seen[col] = i
        keep_set = set(seen.values())
        wide_df = wide_df.iloc[:, [i for i in range(len(wide_df.columns)) if i in keep_set]]

    logger.info('Pivoted epaAC long format: %d rows → %d assessments, %d columns',
                len(df), len(wide_df), len(wide_df.columns))
    return wide_df


# ---------------------------------------------------------------------------
# epaAC Data-3 E_I format detection and normalization
# ---------------------------------------------------------------------------

_AC_EI_PATTERN = re.compile(r'^E[02]_I_\d+', re.IGNORECASE)


def _is_ac_ei_format(df):
    """Check if DataFrame has E0_I_/E2_I_ column naming (Data-3 format)."""
    count = sum(1 for c in df.columns if _AC_EI_PATTERN.match(str(c)))
    return count >= 5


def _normalize_ac_ei_columns(df):
    """Normalize E2_I_222 (E3_I_0889)(STRING) -> e2i222 column names for Data-3.

    Also handles duplicate columns like E2_I_166_1 / E2_I_166_2 (numbered
    suffix added by the export tool when a column appears more than once).
    Drops ZWrt_/ZDat_ prefix columns (SAP reference/date columns).
    """
    rename = {}
    drop_cols = []
    seen_fields = {}
    for col in df.columns:
        col_str = str(col)
        # Drop SAP Z-value/Z-date reference columns
        if re.match(r'^Z(?:Wrt|Dat)_', col_str, re.IGNORECASE):
            drop_cols.append(col)
            continue
        # Strip parenthetical suffixes: " (E3_I_0889)(STRING)" " (intRef)"
        base = re.sub(r'\s*\([^)]+\)\s*(\([^)]+\))?', '', col_str).strip()
        # Strip trailing duplicate index: _1, _2, _3 (added for repeated cols)
        base = re.sub(r'_\d+$', '', base).strip()
        m = re.match(r'^E([02])_I_(\d+)$', base, re.IGNORECASE)
        if m:
            field = 'e' + m.group(1).lower() + 'i' + m.group(2)
            if field in seen_fields:
                drop_cols.append(col)
            else:
                seen_fields[field] = col
                rename[col] = field
    df = df.drop(columns=drop_cols, errors='ignore')
    df = df.rename(columns=rename)
    return df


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

    # Expand archives into flat (filename, content_bytes) pairs
    # Simple wrapper to unify UploadedFile and raw bytes through the same pipeline
    class _RawFile:
        """Minimal file-like wrapper for bytes that came from an archive."""
        def __init__(self, name, content):
            self.name = name
            self._content = content
            self._read = False

        def read(self):
            return self._content

    flat_files = []
    for uf in uploaded_files:
        name_lower = uf.name.lower()
        if name_lower.endswith('.zip') or name_lower.endswith('.tar') \
                or name_lower.endswith('.tar.gz') or name_lower.endswith('.tgz') \
                or name_lower.endswith('.tar.bz2'):
            content = uf.read()
            extracted = _extract_archive(content, uf.name)
            if extracted:
                session['files'].append({
                    'name': uf.name,
                    'status': 'archive',
                    'detail': f'Extracted {len(extracted)} file(s)',
                })
                for member_name, member_bytes in extracted:
                    flat_files.append(_RawFile(member_name, member_bytes))
            else:
                session['files'].append({
                    'name': uf.name,
                    'status': 'error',
                    'detail': 'Archive is empty or contains no CSV/XLSX files',
                })
        else:
            flat_files.append(uf)

    for uf in flat_files:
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

        # Pivot epaAC long format (SID/SID_value rows → wide columns)
        if table_name == 'import_ac_data' and _is_ac_long_format(df):
            df = _pivot_ac_long_to_wide(df)
            had_no_headers = False  # wide df has proper column names

        # Normalize epaAC Data-3 E_I column naming (E2_I_222 → e2i222)
        if table_name == 'import_ac_data' and _is_ac_ei_format(df):
            df = _normalize_ac_ei_columns(df)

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
            # For epaAC files with many EPA-numbered columns (Data-2 format),
            # infer produces wrong matches — trust alias-only.
            epa_col_count = sum(
                1 for c in df.columns
                if re.match(r'^EPA\d{4}', str(c), re.IGNORECASE)
            )
            if epa_col_count >= 20 and len(alias_mapping) >= 10:
                confidences = {col: 1.0 for col in alias_mapping}
                return alias_mapping, confidences, 'alias'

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


def _excel_engine(filename_lower):
    """Return the right pandas excel engine for a filename."""
    return 'xlrd' if filename_lower.endswith('.xls') else 'openpyxl'


def _read_excel_content(content, filename_lower):
    """Read Excel bytes → best DataFrame across all non-empty sheets.

    Strategy per sheet:
      1. Read with header=0; if columns look like data, re-read header=None.
      2. Skip sheets with <2 rows or <2 columns.
      3. Handle CSV-in-Excel (all data jammed into one comma-separated column).
    Returns (df, had_no_headers) for the largest usable sheet.
    """
    engine = _excel_engine(filename_lower)
    buf = io.BytesIO(content)
    best_df, best_no_hdr = pd.DataFrame(), False

    try:
        xl = pd.ExcelFile(buf, engine=engine)
        sheet_names = xl.sheet_names
    except Exception as e:
        logger.warning('ExcelFile open failed (%s): %s', filename_lower, e)
        return pd.DataFrame(), False

    for sheet in sheet_names:
        try:
            df = xl.parse(sheet, dtype=str)
        except Exception:
            continue

        if df.empty:
            continue

        # CSV-in-Excel: CSV text stored raw in cells (one or multiple columns).
        # Covers:
        #   a) Single column where entire row is one comma-separated string
        #   b) Multiple columns where first column name contains commas
        #      (header packed as CSV in cell A1; data split across cells at
        #       field boundaries to stay under ~255-char Excel cell limit)
        # Must check BEFORE the < 2 columns guard.
        first_col = str(df.columns[0])
        unnamed_count = sum(1 for c in df.columns if str(c).startswith('Unnamed:'))
        is_csv_in_excel = (
            ',' in first_col and (
                len(df.columns) == 1
                or unnamed_count > 0
            )
        )
        if is_csv_in_excel:
            try:
                import csv as _csv
                raw = xl.parse(sheet, dtype=str, header=None)
                # Each row's cells are CSV fragments split at field boundaries.
                # Join them back with comma to reconstruct the original CSV row,
                # then parse with csv.reader. Rows with more fields than the
                # header are truncated (not dropped) to preserve case_id etc.
                row_texts = []
                for _, row in raw.iterrows():
                    parts = [
                        str(v) for v in row.values
                        if v is not None and str(v) not in ('nan', '') and str(v).strip()
                    ]
                    if parts:
                        row_texts.append(','.join(parts))
                if row_texts:
                    reader = _csv.reader(row_texts)
                    headers = next(reader, None)
                    if headers:
                        n = len(headers)
                        data_rows = []
                        for row in reader:
                            if not row:
                                continue
                            if len(row) >= n:
                                data_rows.append(row[:n])
                            elif len(row) >= max(1, n - 3):
                                data_rows.append(row + [''] * (n - len(row)))
                        if data_rows:
                            df = pd.DataFrame(data_rows, columns=headers)
            except Exception:
                pass

        if len(df.columns) < 2:
            continue

        # If headers look like data, re-read without header
        no_hdr = False
        if not has_real_headers(df) or (df.empty and len(df.columns) > 0):
            try:
                df = xl.parse(sheet, dtype=str, header=None)
                no_hdr = True
            except Exception:
                continue

        # Handle XLSX where first N rows are metadata before real headers
        # Look for the first row where >50% of cells are non-null strings
        if not no_hdr and len(df) > 0:
            null_frac = df.iloc[0].isna().mean() if not df.empty else 1.0
            if null_frac > 0.5:
                # Try finding header row among first 10 rows
                try:
                    raw_no_hdr = xl.parse(sheet, dtype=str, header=None)
                    for r in range(min(10, len(raw_no_hdr))):
                        row_vals = raw_no_hdr.iloc[r].dropna()
                        if len(row_vals) >= max(2, len(df.columns) * 0.4):
                            df = xl.parse(sheet, dtype=str, header=r)
                            df = df.dropna(how='all').reset_index(drop=True)
                            break
                except Exception:
                    pass

        if df.empty or len(df.columns) < 2:
            continue

        # Keep the sheet with the most rows
        if len(df) > len(best_df):
            best_df, best_no_hdr = df, no_hdr

    return best_df, best_no_hdr


def _read_uploaded_file(uploaded_file):
    """Read a Django UploadedFile into a DataFrame.

    Returns (df, had_no_headers).
    """
    filename = uploaded_file.name.lower()
    content = uploaded_file.read()

    if filename.endswith('.xlsx') or filename.endswith('.xls'):
        return _read_excel_content(content, filename)

    if filename.endswith('.pdf'):
        import tempfile
        with tempfile.NamedTemporaryFile(suffix='.pdf', delete=False) as tmp:
            tmp.write(content)
            tmp.flush()
            df = read_file(tmp.name)
        return (df, False) if not df.empty else (pd.DataFrame(), False)

    # CSV — sniff encoding + separator
    # Decode strictly (no errors='replace') so a wrong encoding raises and we
    # fall through to the next candidate instead of silently mangling ä/ö/ü/ß.
    text = None
    for encoding in ('utf-8-sig', 'utf-8', 'cp1252', 'latin-1'):
        try:
            text = content.decode(encoding, errors='strict')
            break
        except (UnicodeDecodeError, Exception):
            continue
    if text is None:
        # Last resort: latin-1 is a superset of the byte range 0x00-0xFF,
        # so it never raises — use it as a guaranteed fallback.
        text = content.decode('latin-1', errors='replace')


    sep = _sniff_sep_from_text(text)

    # Try epaAC dual-header format first (German labels row 0 + E_I codes row 1)
    from .reader import parse_epaac_dual_header
    df_dual = parse_epaac_dual_header(text, sep=sep)
    if df_dual is not None and not df_dual.empty:
        return df_dual, False

    df = pd.DataFrame()
    try:
        # Python engine handles quoted fields with embedded separators (e.g. "0;8")
        df = pd.read_csv(io.StringIO(text), sep=sep, dtype=str, engine='python')
    except Exception:
        try:
            df = pd.read_csv(io.StringIO(text), sep=sep, dtype=str, on_bad_lines='skip')
        except Exception:
            return pd.DataFrame(), False

    if len(df.columns) == 0:
        return pd.DataFrame(), False

    if not has_real_headers(df) or (df.empty and len(df.columns) > 0):
        try:
            df = pd.read_csv(
                io.StringIO(text), sep=sep, dtype=str, header=None,
                on_bad_lines='skip',
            )
        except Exception:
            return pd.DataFrame(), False
        return df, True

    return df, False


def _extract_archive(content, archive_name):
    """Extract a ZIP or TAR archive into a list of (filename, bytes) tuples.

    Only extracts CSV and XLSX/XLS files; skips directories and other types.
    """
    import zipfile
    import tarfile

    results = []
    name_lower = archive_name.lower()

    def _is_data_file(name):
        n = name.lower()
        return n.endswith('.csv') or n.endswith('.xlsx') or n.endswith('.xls')

    if zipfile.is_zipfile(io.BytesIO(content)):
        try:
            with zipfile.ZipFile(io.BytesIO(content)) as zf:
                for info in zf.infolist():
                    if info.is_dir():
                        continue
                    # Use just the basename so clinic detection still works
                    member_name = info.filename.split('/')[-1]
                    if not _is_data_file(member_name):
                        continue
                    try:
                        results.append((member_name, zf.read(info.filename)))
                    except Exception as e:
                        logger.warning('ZIP extract %s failed: %s', info.filename, e)
        except Exception as e:
            logger.warning('ZIP open failed: %s', e)
        return results

    try:
        with tarfile.open(fileobj=io.BytesIO(content)) as tf:
            for member in tf.getmembers():
                if not member.isfile():
                    continue
                member_name = member.name.split('/')[-1]
                if not _is_data_file(member_name):
                    continue
                try:
                    f = tf.extractfile(member)
                    if f:
                        results.append((member_name, f.read()))
                except Exception as e:
                    logger.warning('TAR extract %s failed: %s', member.name, e)
    except Exception as e:
        logger.warning('TAR open failed: %s', e)

    return results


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

    # Re-flag ALL rows (an edit can affect other rows via cross-row checks)
    for r in table_data['rows']:
        r['flags'] = _flag_row(
            r['normalized'], r['original'], mapping, config
        )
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

    # Re-flag ALL rows (edits can affect other rows via cross-row checks)
    for r in rows:
        r['flags'] = _flag_row(
            r['normalized'], r['original'], mapping, config
        )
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


def _derive_case_data(session):
    """Derive case_data from all other cleaned tables in the session.

    Extracts unique case_id + patient_id pairs and enriches with data from
    other tables: ICD codes, admission/discharge dates, ward, demographics.

    Returns list of dicts with case_data fields.
    """
    cases = {}  # case_id → {field: value}

    for table_name, table_data in session['tables'].items():
        for row in table_data['rows']:
            if not row['is_clean']:
                continue
            n = row['normalized']

            cid = n.get('case_id')
            if not cid:
                continue

            if cid not in cases:
                cases[cid] = {
                    'case_id': cid,
                    'patient_id': n.get('patient_id', ''),
                }

            c = cases[cid]

            # Fill patient_id if missing
            if not c['patient_id'] and n.get('patient_id'):
                c['patient_id'] = n['patient_id']

            # ICD data
            if table_name == 'import_icd10_data':
                for f in ('primary_icd10_code', 'primary_icd10_description_en',
                          'secondary_icd10_codes', 'ops_codes', 'ward',
                          'admission_date', 'discharge_date',
                          'length_of_stay_days'):
                    if n.get(f) and not c.get(f):
                        c[f] = n[f]

            # Medication data → ward, admission
            if table_name == 'import_medication_inpatient_data':
                for f in ('ward', 'admission_datetime', 'discharge_datetime'):
                    target = f.replace('_datetime', '_date')
                    if n.get(f) and not c.get(target):
                        c[target] = n[f]

            # Nursing data → ward
            if table_name == 'import_nursing_daily_reports_data':
                if n.get('ward') and not c.get('ward'):
                    c['ward'] = n['ward']

            # epaAC data → assessment info
            if table_name == 'import_ac_data':
                if n.get('e0i014') and not c.get('weight'):
                    c['weight'] = n['e0i014']
                if n.get('e0i015') and not c.get('height'):
                    c['height'] = n['e0i015']
                if n.get('e0i021') and not c.get('bmi'):
                    c['bmi'] = n['e0i021']

    return sorted(cases.values(), key=lambda x: str(x.get('case_id', '')))


# Standard columns for the derived case_data CSV
_CASE_DATA_COLUMNS = [
    'case_id', 'patient_id', 'ward', 'admission_date', 'discharge_date',
    'length_of_stay_days', 'primary_icd10_code',
    'primary_icd10_description_en', 'secondary_icd10_codes', 'ops_codes',
    'weight', 'height', 'bmi',
]


def _write_table_csv(table_data, filter_fn=None):
    """Write rows from a table as CSV string. Optional filter_fn(row) → bool."""
    mapping = table_data['mapping']
    columns = sorted(set(mapping.values()))
    rows = table_data['rows']
    if filter_fn:
        rows = [r for r in rows if filter_fn(r)]
    if not rows:
        return None
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=columns, extrasaction='ignore')
    writer.writeheader()
    for row in rows:
        writer.writerow({k: (v if v is not None else '')
                         for k, v in row['normalized'].items()})
    return buf.getvalue()


def export_clinic_zip(session_id, clinic_name):
    """Export all clean data for a clinic as a ZIP of CSV files.

    Includes one CSV per table (clean rows only) plus a derived case_data CSV
    and a mega-merged CSV with all tables combined.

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
            csv_str = _write_table_csv(
                table_data,
                filter_fn=lambda r, cn=clinic_name: (
                    r.get('clinic') == cn and r['is_clean']
                ),
            )
            if csv_str:
                zf.writestr(f'{safe_name}_{table_name}.csv', csv_str)
                file_count += 1

        # Derived case_data CSV
        case_rows = _derive_case_data(session)
        # Filter to cases that appear in this clinic's data
        clinic_case_ids = set()
        for td in session['tables'].values():
            for r in td['rows']:
                if r.get('clinic') == clinic_name and r['is_clean']:
                    cid = r['normalized'].get('case_id')
                    if cid:
                        clinic_case_ids.add(str(cid))
        clinic_cases = [c for c in case_rows
                        if str(c.get('case_id', '')) in clinic_case_ids]
        if clinic_cases:
            csv_buf = io.StringIO()
            writer = csv.DictWriter(csv_buf, fieldnames=_CASE_DATA_COLUMNS,
                                    extrasaction='ignore')
            writer.writeheader()
            for c in clinic_cases:
                writer.writerow({k: c.get(k, '') for k in _CASE_DATA_COLUMNS})
            zf.writestr(f'{safe_name}_case_data.csv', csv_buf.getvalue())
            file_count += 1

        # Mega merged CSV (all tables + case_data in one file)
        mega = _build_mega_csv(
            session, clinic_name=clinic_name, case_rows=clinic_cases,
        )
        if mega:
            zf.writestr(f'{safe_name}_ALL_MERGED.csv', mega)

    if file_count == 0:
        return None, f'No clean data found for {clinic_name}'

    return buf.getvalue(), f'{safe_name}_export.zip'


def _build_mega_csv(session, clinic_name=None, case_rows=None):
    """Build a single CSV merging all tables with a _table column."""
    all_fields = set()
    rows_out = []

    for table_name, table_data in session['tables'].items():
        mapping = table_data['mapping']
        columns = set(mapping.values())
        all_fields |= columns
        for r in table_data['rows']:
            if not r['is_clean']:
                continue
            if clinic_name and r.get('clinic') != clinic_name:
                continue
            row_dict = {'_table': table_name}
            for k, v in r['normalized'].items():
                if k in columns:
                    row_dict[k] = v if v is not None else ''
            rows_out.append(row_dict)

    # Add case_data rows
    if case_rows:
        all_fields |= set(_CASE_DATA_COLUMNS)
        for c in case_rows:
            row_dict = {'_table': 'case_data'}
            for k in _CASE_DATA_COLUMNS:
                row_dict[k] = c.get(k, '')
            rows_out.append(row_dict)

    if not rows_out:
        return None

    all_fields = ['_table'] + sorted(all_fields)
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=all_fields, extrasaction='ignore')
    writer.writeheader()
    for r in rows_out:
        writer.writerow(r)
    return buf.getvalue()


def export_mega_csv(session_id):
    """Export all clean data across all tables as one merged CSV.

    Returns (csv_string, filename) or (None, error_message).
    """
    session = _sessions.get(session_id)
    if not session:
        return None, 'Session not found'

    case_rows = _derive_case_data(session)
    mega = _build_mega_csv(session, case_rows=case_rows)
    if not mega:
        return None, 'No clean data to export'
    return mega, 'all_tables_merged.csv'


# ---------------------------------------------------------------------------
# SQLite export (matches SQL Server schema from CreateImportTables.sql)
# ---------------------------------------------------------------------------

def _read_sql_schema():
    """Parse CreateImportTables.sql and return {table_name: [(col, type), ...]}."""
    from django.conf import settings
    sql_path = os.path.join(
        settings.BASE_DIR.parent, 'source', 'DB', 'CreateImportTables.sql',
    )
    with open(sql_path, 'r', encoding='utf-8') as f:
        sql = f.read()

    tables = {}
    # Split on 'create table'
    parts = re.split(r'create\s+table\s+', sql, flags=re.IGNORECASE)
    for part in parts[1:]:  # skip preamble
        # Table name
        m = re.match(r'(\w+)\s*\(', part)
        if not m:
            continue
        tbl_name = m.group(1)
        # Extract column definitions
        body = part[m.end():]
        cols = []
        for line in body.split('\n'):
            line = line.strip().rstrip(',')
            if not line or line.startswith('constraint') or line.startswith(')'):
                continue
            tokens = line.split()
            if len(tokens) >= 2 and not tokens[0].lower().startswith('constraint'):
                col_name = tokens[0]
                col_type = tokens[1].lower()
                if 'identity' in line.lower():
                    continue  # skip auto-increment ID columns
                cols.append((col_name, col_type))
        tables[tbl_name] = cols
    return tables


# Map our internal table names → SQL table names
_TABLE_NAME_TO_SQL = {
    'case_data': 'tbCaseData',
    'import_ac_data': 'tbImportAcData',
    'import_labs_data': 'tbImportLabsData',
    'import_icd10_data': 'tbImportIcd10Data',
    'import_device_motion_data': 'tbImportDeviceMotionData',
    'import_device_1hz_motion_data': 'tbImportDevice1HzMotionData',
    'import_medication_inpatient_data': 'tbImportMedicationInpatientData',
    'import_nursing_daily_reports_data': 'tbImportNursingDailyReportsData',
}


def _field_to_sql_col(field_name, sql_cols_lower):
    """Map a normalized field name to the SQL column name.

    Strategy:
    - Try 'co' + field_name (case-insensitive)
    - Try 'co' + CamelCase(field_name)
    - Try exact match (some cols like 'prescriber_role' have no co prefix)
    """
    lower_map = {c.lower(): c for c in sql_cols_lower}

    # Direct: co + field
    candidate = f'co{field_name}'.lower()
    if candidate in lower_map:
        return lower_map[candidate]

    # CamelCase: co + CamelCase
    parts = field_name.split('_')
    camel = 'co' + ''.join(p.capitalize() for p in parts)
    if camel.lower() in lower_map:
        return lower_map[camel.lower()]

    # No prefix
    if field_name.lower() in lower_map:
        return lower_map[field_name.lower()]

    # E0I/E2I/E3I fields: co + uppercase
    if re.match(r'e[023]i\d+', field_name, re.IGNORECASE):
        upper = f'co{field_name.upper()}'
        if upper.lower() in lower_map:
            return lower_map[upper.lower()]

    return None


def _sqlite_type(sql_type):
    """Map SQL Server type to SQLite type."""
    sql_type = sql_type.split('(')[0].lower()
    if sql_type in ('bigint', 'smallint', 'int'):
        return 'INTEGER'
    if sql_type in ('datetime',):
        return 'TEXT'
    if sql_type.startswith('numeric'):
        return 'REAL'
    return 'TEXT'


def export_sqlite(session_id, clinic_name=None):
    """Export session data as SQLite3 database matching the SQL Server schema.

    Returns (sqlite_bytes, filename) or (None, error_message).
    """
    import sqlite3
    import tempfile

    session = _sessions.get(session_id)
    if not session:
        return None, 'Session not found'

    sql_schema = _read_sql_schema()

    # Create temp SQLite file
    tmp = tempfile.NamedTemporaryFile(suffix='.sqlite3', delete=False)
    tmp.close()

    try:
        conn = sqlite3.connect(tmp.name)
        cursor = conn.cursor()

        # Create all tables from the SQL schema
        for sql_table, columns in sql_schema.items():
            # Add coId as auto-increment primary key
            col_defs = ['coId INTEGER PRIMARY KEY AUTOINCREMENT']
            for col_name, col_type in columns:
                col_defs.append(f'{col_name} {_sqlite_type(col_type)}')
            create_sql = f'CREATE TABLE {sql_table} ({", ".join(col_defs)})'
            cursor.execute(create_sql)

        # Build field→SQL column mappings for each table
        for internal_name, sql_name in _TABLE_NAME_TO_SQL.items():
            if sql_name not in sql_schema:
                continue
            sql_cols = {c[0]: c[1] for c in sql_schema[sql_name]}
            sql_col_names = list(sql_cols.keys())

            if internal_name == 'case_data':
                # Insert derived case data
                case_rows = _derive_case_data(session)
                if clinic_name:
                    clinic_case_ids = set()
                    for td in session['tables'].values():
                        for r in td['rows']:
                            if r.get('clinic') == clinic_name and r['is_clean']:
                                cid = r['normalized'].get('case_id')
                                if cid:
                                    clinic_case_ids.add(str(cid))
                    case_rows = [c for c in case_rows
                                 if str(c.get('case_id', '')) in clinic_case_ids]

                # Map case_data fields to SQL columns
                field_map = {}
                for field in _CASE_DATA_COLUMNS:
                    sql_col = _field_to_sql_col(field, sql_col_names)
                    if sql_col:
                        field_map[field] = sql_col

                # Special mapping: case_id → coE2I222, patient_id → coPatientId
                if 'case_id' not in field_map:
                    field_map['case_id'] = 'coE2I222'
                if 'patient_id' not in field_map:
                    field_map['patient_id'] = 'coPatientId'

                for row in case_rows:
                    mapped_cols = []
                    vals = []
                    for field, sql_col in field_map.items():
                        v = row.get(field)
                        if v is not None and str(v).strip():
                            mapped_cols.append(sql_col)
                            vals.append(str(v))
                    if mapped_cols:
                        placeholders = ', '.join(['?'] * len(vals))
                        col_str = ', '.join(mapped_cols)
                        cursor.execute(
                            f'INSERT INTO {sql_name} ({col_str}) VALUES ({placeholders})',
                            vals,
                        )
                continue

            # Normal tables
            if internal_name not in session['tables']:
                continue

            table_data = session['tables'][internal_name]
            mapping = table_data['mapping']
            target_fields = set(mapping.values())

            # Build field → SQL column map
            field_map = {}
            for field in target_fields:
                sql_col = _field_to_sql_col(field, sql_col_names)
                if sql_col:
                    field_map[field] = sql_col

            for row in table_data['rows']:
                if not row['is_clean']:
                    continue
                if clinic_name and row.get('clinic') != clinic_name:
                    continue

                mapped_cols = []
                vals = []
                for field, sql_col in field_map.items():
                    v = row['normalized'].get(field)
                    if v is not None and str(v).strip():
                        mapped_cols.append(sql_col)
                        vals.append(str(v))
                if mapped_cols:
                    placeholders = ', '.join(['?'] * len(vals))
                    col_str = ', '.join(mapped_cols)
                    cursor.execute(
                        f'INSERT INTO {sql_name} ({col_str}) VALUES ({placeholders})',
                        vals,
                    )

        conn.commit()
        conn.close()

        with open(tmp.name, 'rb') as f:
            db_bytes = f.read()

        suffix = f'_{clinic_name.lower().replace(" ", "_")}' if clinic_name else ''
        return db_bytes, f'epacc_export{suffix}.sqlite3'

    finally:
        os.unlink(tmp.name)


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


# ---------------------------------------------------------------------------
# Save session to database
# ---------------------------------------------------------------------------

def save_session_to_db(session_id, clean_only=True):
    """Persist normalized session data into Django model tables.

    Args:
        session_id: the session UUID
        clean_only: if True, only save rows with is_clean=True

    Returns dict with per-table insert counts and totals, or error dict.
    """
    from api.models import (
        CaseClinicMap, CaseData,
        ImportAcData, ImportLabsData, ImportIcd10Data,
        ImportDeviceMotionData, ImportDevice1HzMotionData,
        ImportMedicationInpatientData, ImportNursingDailyReportsData,
    )

    MODEL_MAP = {
        'import_ac_data': ImportAcData,
        'import_labs_data': ImportLabsData,
        'import_icd10_data': ImportIcd10Data,
        'import_device_motion_data': ImportDeviceMotionData,
        'import_device_1hz_motion_data': ImportDevice1HzMotionData,
        'import_medication_inpatient_data': ImportMedicationInpatientData,
        'import_nursing_daily_reports_data': ImportNursingDailyReportsData,
    }

    session = _sessions.get(session_id)
    if not session:
        return {'error': 'Session not found'}

    results = {}
    total_inserted = 0
    total_failed = 0
    tables_affected = []
    clinic_breakdown = {}

    for table_name, table_data in session['tables'].items():
        Model = MODEL_MAP.get(table_name)
        if not Model:
            logger.warning('No model for table %s, skipping', table_name)
            continue

        # Get valid model field names
        model_fields = {
            f.name for f in Model._meta.get_fields()
            if hasattr(f, 'column') and f.name != 'id'
        }

        rows = table_data['rows']
        if clean_only:
            rows = [r for r in rows if r['is_clean']]

        objects = []
        failed = 0
        for row in rows:
            kwargs = {}
            for field, value in row['normalized'].items():
                if field not in model_fields:
                    continue
                if value is None or (isinstance(value, str) and not value.strip()):
                    # Skip empty values — model defaults handle them
                    continue
                kwargs[field] = value

            clinic = row.get('clinic')
            try:
                objects.append(Model(**kwargs))
            except Exception as e:
                logger.warning('Failed to create %s object: %s', table_name, e)
                failed += 1

            # Track clinic breakdown
            if clinic:
                if clinic not in clinic_breakdown:
                    clinic_breakdown[clinic] = {'inserted': 0, 'failed': 0, 'tables': set()}
                clinic_breakdown[clinic]['tables'].add(table_name)

        # Bulk create
        try:
            created = Model.objects.bulk_create(objects)
            inserted = len(created)
        except Exception as e:
            logger.error('bulk_create failed for %s: %s', table_name, e)
            # Fall back to one-by-one
            inserted = 0
            for obj in objects:
                try:
                    obj.save()
                    inserted += 1
                except Exception:
                    failed += 1

        total_inserted += inserted
        total_failed += failed
        tables_affected.append(table_name)

        # Update clinic breakdown counts + build CaseClinicMap entries
        model_field_names = {f.name for f in Model._meta.get_fields()}
        has_case_id = 'case_id' in model_field_names
        clinic_map_entries = []
        for row in rows[:inserted]:
            clinic = row.get('clinic')
            if clinic and clinic in clinic_breakdown:
                clinic_breakdown[clinic]['inserted'] += 1
            if clinic and has_case_id:
                cid = row['normalized'].get('case_id')
                pid = row['normalized'].get('patient_id')
                if cid is not None:
                    try:
                        clinic_map_entries.append(CaseClinicMap(
                            case_id=int(cid),
                            patient_id=int(pid) if pid is not None else None,
                            clinic_name=clinic,
                        ))
                    except (ValueError, TypeError):
                        pass
        if clinic_map_entries:
            try:
                CaseClinicMap.objects.bulk_create(clinic_map_entries, ignore_conflicts=True)
            except Exception as e:
                logger.warning('CaseClinicMap bulk_create failed: %s', e)

        results[table_name] = {
            'inserted': inserted,
            'failed': failed,
            'total_rows': len(table_data['rows']),
            'clean_rows': sum(1 for r in table_data['rows'] if r['is_clean']),
        }

    # Serialize clinic_breakdown sets to lists
    for c in clinic_breakdown:
        clinic_breakdown[c]['tables'] = sorted(clinic_breakdown[c]['tables'])

    # Save derived case_data rows to CaseData model
    try:
        case_rows = _derive_case_data(session)
        # Map derived fields to CaseData model columns
        _CASE_FIELD_MAP = {
            'case_id': 'e2i222',
            'admission_date': 'e2i223',
            'discharge_date': 'e2i228',
            'primary_icd10_code': 'icd',
            'patient_id': 'patient_id',
            'lastname': 'lastname',
            'firstname': 'firstname',
            'gender': 'gender',
            'date_of_birth': 'date_of_birth',
            'age_years': 'age_years',
            'type_of_stay': 'type_of_stay',
            'drg_name': 'drg_name',
            'reclining_type': 'reclining_type',
            'state': 'state',
        }
        cd_objects = []
        for row in case_rows:
            kwargs = {}
            for src, dst in _CASE_FIELD_MAP.items():
                val = row.get(src)
                if val is not None and val != '':
                    kwargs[dst] = val
            if kwargs:
                cd_objects.append(CaseData(**kwargs))
        if cd_objects:
            CaseData.objects.bulk_create(cd_objects, ignore_conflicts=True)
            results['case_data'] = {'inserted': len(cd_objects), 'failed': 0,
                                    'total_rows': len(cd_objects), 'clean_rows': len(cd_objects)}
            total_inserted += len(cd_objects)
            tables_affected.append('case_data')
    except Exception as e:
        logger.warning('Failed to save case_data: %s', e)

    # Upsert Clinic registry entries
    try:
        from api.models import Clinic
        for clinic_name, info in clinic_breakdown.items():
            clinic_obj, created = Clinic.objects.get_or_create(name=clinic_name)
            if created or not clinic_obj.clinic_key:
                clinic_obj.clinic_key = f'CLN-{clinic_obj.pk:04d}'
                clinic_obj.save(update_fields=['clinic_key'])
            # Update aggregated stats
            clinic_obj.total_rows = (clinic_obj.total_rows or 0) + info['inserted']
            clinic_obj.clean_rows = (clinic_obj.clean_rows or 0) + info['inserted']
            clinic_obj.files_imported = (clinic_obj.files_imported or 0) + len(info['tables'])
            clinic_obj.save(update_fields=['total_rows', 'clean_rows', 'files_imported', 'last_seen'])
    except Exception as e:
        logger.warning('Failed to upsert Clinic entries: %s', e)

    # Save derived case_data
    try:
        from api.models import CaseData
        case_rows = _derive_case_data(session)
        case_fields = {
            f.name for f in CaseData._meta.get_fields()
            if hasattr(f, 'column') and f.name != 'id'
        }
        case_objects = []
        for row in case_rows:
            kwargs = {
                k: v for k, v in row.items()
                if k in case_fields and v is not None and str(v).strip()
            }
            try:
                case_objects.append(CaseData(**kwargs))
            except Exception as e:
                logger.warning('Failed to build CaseData object: %s', e)
        if case_objects:
            try:
                CaseData.objects.bulk_create(case_objects, ignore_conflicts=True)
                tables_affected.append('case_data')
                total_inserted += len(case_objects)
                results['case_data'] = {
                    'inserted': len(case_objects),
                    'failed': 0,
                    'total_rows': len(case_rows),
                    'clean_rows': len(case_rows),
                }
            except Exception as e:
                logger.error('bulk_create failed for case_data: %s', e)
    except Exception as e:
        logger.warning('Could not save case_data: %s', e)

    # Compute overall clean/corrupted counts
    total_rows_all = sum(
        len(table_data['rows']) for table_data in session['tables'].values()
    )
    total_clean_all = sum(
        sum(1 for r in table_data['rows'] if r['is_clean'])
        for table_data in session['tables'].values()
    )

    return {
        'tables': results,
        'total_inserted': total_inserted,
        'total_failed': total_failed,
        'total_rows': total_rows_all,
        'total_clean': total_clean_all,
        'total_corrupted': total_rows_all - total_clean_all,
        'tables_affected': tables_affected,
        'clinic_breakdown': clinic_breakdown,
        'files': [f for f in session.get('files', []) if f.get('status') == 'ok'],
    }


# ---------------------------------------------------------------------------
# SQLite export with target schema
# ---------------------------------------------------------------------------

# Mapping: session table name → target SQL table name
_SESSION_TO_SQL_TABLE = {
    'import_ac_data': 'tbImportAcData',
    'import_labs_data': 'tbImportLabsData',
    'import_icd10_data': 'tbImportIcd10Data',
    'import_device_motion_data': 'tbImportDeviceMotionData',
    'import_device_1hz_motion_data': 'tbImportDevice1HzMotionData',
    'import_medication_inpatient_data': 'tbImportMedicationInpatientData',
    'import_nursing_daily_reports_data': 'tbImportNursingDailyReportsData',
}


def _sql_col_to_field(col_name):
    """Convert SQL column name (e.g. coCaseId) to Django field (case_id).

    Handles epaAC codes like E0I001, E2I222 which must NOT get underscores.
    """
    name = col_name
    # Strip co/cp prefix (sometimes followed by lowercase in SQL typos)
    if len(name) > 2 and name[:2] in ('co', 'cp'):
        # Always strip if it's a known table prefix (co/cp + something)
        # Exception: don't strip if the whole word is just 'co' or 'cp'
        name = name[2:]

    # Check if it's an epaAC item code (E0I..., E2I..., E3I...)
    if re.match(r'^E\d+I\d+', name):
        return name.lower()

    # CamelCase → snake_case (only for non-epaAC fields)
    name = re.sub(r'([a-z0-9])([A-Z])', r'\1_\2', name)
    return name.lower()


def _parse_sql_schema(sql_text):
    """Parse SQL Server CREATE TABLE statements into table definitions.

    Returns {table_name: [(col_name, sqlite_type, is_pk), ...]}.
    """
    tables = {}
    current_table = None
    columns = []

    for line in sql_text.split('\n'):
        line = line.strip()

        # Table start
        m = re.match(r'create\s+table\s+(\w+)', line, re.I)
        if m:
            if current_table and columns:
                tables[current_table] = columns
            current_table = m.group(1)
            columns = []
            continue

        # Skip non-column lines
        if not current_table or line in ('(', ')') or not line:
            continue
        if line.lower().startswith('go'):
            if current_table and columns:
                tables[current_table] = columns
            current_table = None
            columns = []
            continue
        if line.lower().startswith('constraint') or line.lower().startswith('/*'):
            continue

        # Parse column definition
        parts = line.rstrip(',').split()
        if len(parts) < 2:
            continue
        col_name = parts[0]
        if col_name.lower() == 'constraint':
            continue

        col_type_raw = parts[1].lower()

        # Determine SQLite type
        if 'int' in col_type_raw:
            sqlite_type = 'INTEGER'
        elif 'numeric' in col_type_raw or 'decimal' in col_type_raw:
            sqlite_type = 'REAL'
        elif 'datetime' in col_type_raw:
            sqlite_type = 'TEXT'
        else:
            sqlite_type = 'TEXT'

        is_pk = 'identity' in ' '.join(parts[2:]).lower()
        columns.append((col_name, sqlite_type, is_pk))

    if current_table and columns:
        tables[current_table] = columns

    return tables


def export_session_sqlite(session_id):
    """Export session data as a SQLite3 file matching the target epaCC schema.

    Creates all 8 target tables with exact column names from
    CreateImportTables.sql, populates with clean rows.

    Returns (bytes, filename) or (None, error_message).
    """
    import sqlite3
    import tempfile

    session = _sessions.get(session_id)
    if not session:
        return None, 'Session not found'

    # Read the target SQL schema
    schema_path = os.path.join(
        os.path.dirname(__file__), '..', '..', '..',
        'source', 'DB', 'CreateImportTables.sql',
    )
    if not os.path.exists(schema_path):
        # Try alternate location
        schema_path = os.path.join(
            os.path.dirname(__file__), '..', '..', '..',
            'epaCC-START-Hack-2026', 'DB', 'CreateImportTables.sql',
        )
    if not os.path.exists(schema_path):
        return None, 'Target SQL schema file not found'

    with open(schema_path, 'r', encoding='utf-8-sig') as f:
        sql_text = f.read()

    schema = _parse_sql_schema(sql_text)
    if not schema:
        return None, 'Could not parse SQL schema'

    # Create temp SQLite database
    tmp = tempfile.NamedTemporaryFile(suffix='.sqlite3', delete=False)
    tmp.close()
    tmp_path = tmp.name

    try:
        conn = sqlite3.connect(tmp_path)
        cur = conn.cursor()

        # Create all target tables
        for tbl_name, columns in schema.items():
            col_defs = []
            for col_name, col_type, is_pk in columns:
                if is_pk:
                    col_defs.append(
                        f'"{col_name}" {col_type} PRIMARY KEY AUTOINCREMENT'
                    )
                else:
                    col_defs.append(f'"{col_name}" {col_type}')
            ddl = f'CREATE TABLE "{tbl_name}" ({", ".join(col_defs)})'
            cur.execute(ddl)

        # Build field→sql_column mapping per table
        # and insert data from session
        for session_tbl, sql_tbl in _SESSION_TO_SQL_TABLE.items():
            if session_tbl not in session['tables']:
                continue
            if sql_tbl not in schema:
                continue

            columns = schema[sql_tbl]
            # Build mapping: django_field → sql_col_name
            field_to_sql = {}
            for col_name, _, is_pk in columns:
                if is_pk:
                    continue  # auto-increment PK
                django_field = _sql_col_to_field(col_name)
                field_to_sql[django_field] = col_name

            table_data = session['tables'][session_tbl]
            rows = [r for r in table_data['rows'] if r['is_clean']]

            if not rows:
                continue

            # Determine which SQL columns we can populate
            sql_cols = []
            field_keys = []
            for django_field, sql_col in field_to_sql.items():
                sql_cols.append(f'"{sql_col}"')
                field_keys.append(django_field)

            placeholders = ', '.join('?' for _ in sql_cols)
            insert_sql = (
                f'INSERT INTO "{sql_tbl}" ({", ".join(sql_cols)}) '
                f'VALUES ({placeholders})'
            )

            batch = []
            for row in rows:
                values = []
                for fk in field_keys:
                    v = row['normalized'].get(fk)
                    if v is None or (isinstance(v, str) and not v.strip()):
                        values.append(None)
                    else:
                        values.append(str(v))
                batch.append(values)

            cur.executemany(insert_sql, batch)

        # Also populate tbCaseData from derived case data
        if 'tbCaseData' in schema:
            case_rows = _derive_case_data(session)
            if case_rows:
                columns = schema['tbCaseData']
                field_to_sql = {}
                for col_name, _, is_pk in columns:
                    if is_pk:
                        continue
                    field_to_sql[_sql_col_to_field(col_name)] = col_name

                sql_cols = []
                field_keys = []
                for df, sc in field_to_sql.items():
                    sql_cols.append(f'"{sc}"')
                    field_keys.append(df)

                placeholders = ', '.join('?' for _ in sql_cols)
                insert_sql = (
                    f'INSERT INTO "tbCaseData" ({", ".join(sql_cols)}) '
                    f'VALUES ({placeholders})'
                )

                batch = []
                for case in case_rows:
                    values = []
                    for fk in field_keys:
                        v = case.get(fk)
                        if v is None or (isinstance(v, str) and not v.strip()):
                            values.append(None)
                        else:
                            values.append(str(v))
                    batch.append(values)

                cur.executemany(insert_sql, batch)

        conn.commit()
        conn.close()

        with open(tmp_path, 'rb') as f:
            data = f.read()

        return data, 'epacc_export.sqlite3'

    except Exception as e:
        logger.error('SQLite export failed: %s', e)
        return None, f'Export failed: {e}'
    finally:
        try:
            os.unlink(tmp_path)
        except OSError:
            pass
