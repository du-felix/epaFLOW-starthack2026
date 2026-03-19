"""Pipeline orchestrator: normalize → insert unambiguous → cross-table disambiguate → repeat.

Workflow:
1. Clear all tables
2. Normalize all error files into pending rows per table
3. Iterative processing:
   a. Build knowledge base (case_id ↔ patient_id mappings) from current DB state
   b. For each table:
      - Single-row tables: insert rows with unique primary key + consistent KB;
        hold duplicates for later disambiguation
      - Multi-row tables: insert rows where secondary key is internally consistent
        within the group and matches KB; hold conflicting groups
   c. Convergence: two consecutive iterations with zero new inserts → stop
4. All remaining pending rows = corrupted/unresolvable
"""
import functools
import os
import re
from concurrent.futures import ThreadPoolExecutor, as_completed

from django.apps import apps
from django.conf import settings

from .normalizer import normalize_dataframe, is_null, parse_id
from .reader import read_file
from .schema import TABLES, map_columns, detect_table


# ---------------------------------------------------------------------------
# Cached model metadata
# ---------------------------------------------------------------------------

@functools.lru_cache(maxsize=32)
def _cached_model_fields(model_label):
    Model = apps.get_model(*model_label.split('.'))
    return tuple(f.name for f in Model._meta.get_fields()
                 if f.name != 'id' and hasattr(f, 'column'))


@functools.lru_cache(maxsize=32)
def _cached_nullable_fields(model_label):
    Model = apps.get_model(*model_label.split('.'))
    return frozenset(f.name for f in Model._meta.get_fields()
                     if hasattr(f, 'null') and f.null)


@functools.lru_cache(maxsize=32)
def _cached_field_types(model_label):
    from django.db import models as djm
    Model = apps.get_model(*model_label.split('.'))
    out = {}
    for f in Model._meta.get_fields():
        if f.name == 'id' or not hasattr(f, 'column'):
            continue
        if isinstance(f, djm.DateTimeField):
            out[f.name] = 'datetime'
        elif isinstance(f, (djm.BigIntegerField, djm.IntegerField, djm.SmallIntegerField)):
            out[f.name] = 'int'
        else:
            out[f.name] = 'str'
    return out


def _mlabel(Model):
    return f'{Model._meta.app_label}.{Model._meta.model_name}'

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


# ---------------------------------------------------------------------------
# Main pipeline
# ---------------------------------------------------------------------------

def run_pipeline():
    """Execute the full pipeline on error files only."""
    results = {'tables': {}, 'iterations': 0, 'status': 'running'}

    # 1. Clear all tables
    for table_name, config in TABLES.items():
        Model = apps.get_model('api', config['model'])
        Model.objects.all().delete()

    # 2. Normalize all error files in parallel
    tasks = [
        (filename, table_name, os.path.join(ERROR_DIR, filename))
        for filename, table_name in ERROR_FILES.items()
        if os.path.exists(os.path.join(ERROR_DIR, filename))
    ]
    pending = {}
    with ThreadPoolExecutor(max_workers=min(len(tasks), 8)) as pool:
        future_map = {
            pool.submit(_normalize_file, path, table_name): (filename, table_name)
            for filename, table_name, path in tasks
        }
        for future in as_completed(future_map):
            filename, table_name = future_map[future]
            _init_table_result(results, table_name)
            pending.setdefault(table_name, []).extend(future.result())

    # Record total error rows (after all files for the table are loaded)
    for table_name in pending:
        results['tables'][table_name]['error_rows_total'] = len(pending[table_name])

    # 3. Iterative processing
    corrupted = {}
    consecutive_empty = 0
    max_iterations = 10

    for iteration in range(max_iterations):
        kb = _build_knowledge_base()
        total_new = 0

        for table_name in list(pending.keys()):
            rows = pending.get(table_name, [])
            if not rows:
                continue

            config = TABLES[table_name]
            inserted, still_pending, newly_corrupted = _process_table(
                rows, table_name, config, kb
            )

            pending[table_name] = still_pending
            corrupted.setdefault(table_name, []).extend(newly_corrupted)
            total_new += inserted

            _init_table_result(results, table_name)
            results['tables'][table_name]['inserted'] = (
                results['tables'][table_name].get('inserted', 0) + inserted
            )

        results['iterations'] = iteration + 1

        if total_new == 0:
            consecutive_empty += 1
            if consecutive_empty >= 2:
                break
        else:
            consecutive_empty = 0

    # 4. All remaining pending rows → corrupted
    for table_name, rows in pending.items():
        corrupted.setdefault(table_name, []).extend(rows)

    # 5. Final stats
    for table_name, config in TABLES.items():
        _init_table_result(results, table_name)
        Model = apps.get_model('api', config['model'])
        results['tables'][table_name]['total_in_db'] = Model.objects.count()
        remaining = corrupted.get(table_name, [])
        results['tables'][table_name]['corrupted_remaining'] = len(remaining)
        results['tables'][table_name]['corrupted_sample'] = [
            r[0] for r in remaining[:50]
        ]

    results['status'] = 'completed'
    return results


def _init_table_result(results, table_name):
    if table_name not in results['tables']:
        results['tables'][table_name] = {
            'error_rows_total': 0,
            'inserted': 0,
            'corrupted_remaining': 0,
            'total_in_db': 0,
            'corrupted_sample': [],
        }


# ---------------------------------------------------------------------------
# Knowledge base: cross-table case_id ↔ patient_id mappings
# ---------------------------------------------------------------------------

def _query_kb_model(model_name):
    Model = apps.get_model('api', model_name)
    return list(Model.objects.values('case_id', 'patient_id').distinct())


def _build_knowledge_base():
    """Scan all DB tables to build case_id ↔ patient_id mappings (parallel)."""
    kb = {
        'case_to_patient': {},
        'patient_to_cases': {},
    }
    tables_with_both = [
        'ImportDeviceMotionData', 'ImportDevice1HzMotionData',
        'ImportMedicationInpatientData', 'ImportNursingDailyReportsData',
    ]
    with ThreadPoolExecutor(max_workers=4) as pool:
        futures = {pool.submit(_query_kb_model, n): n for n in tables_with_both}
        for fut in as_completed(futures):
            for row in fut.result():
                cid = row.get('case_id')
                pid = row.get('patient_id')
                if cid and pid and str(pid).strip():
                    pid_str = str(pid).strip()
                    kb['case_to_patient'][cid] = pid_str
                    kb['patient_to_cases'].setdefault(pid_str, set()).add(cid)
    return kb


def _update_kb(kb, row):
    """Update KB inline after inserting a row (for immediate cross-table use)."""
    cid = row.get('case_id')
    pid = row.get('patient_id')
    if cid and pid and str(pid).strip():
        pid_str = str(pid).strip()
        kb['case_to_patient'][cid] = pid_str
        kb['patient_to_cases'].setdefault(pid_str, set()).add(cid)


# ---------------------------------------------------------------------------
# Table processing: dispatch to single-row or multi-row logic
# ---------------------------------------------------------------------------

def _process_table(rows, table_name, config, kb):
    """Process pending rows for one table.

    Returns (inserted_count, still_pending, newly_corrupted).
    """
    Model = apps.get_model('api', config['model'])
    key_field = config['key']
    multi_row = config['multi_row']

    # Determine secondary key: the OTHER id field.
    # Check both model fields AND normalized data (some tables have patient_id
    # in the data for KB disambiguation but not in the Django model).
    secondary_key = None
    if key_field == 'case_id':
        secondary_key = 'patient_id'
    elif key_field == 'patient_id':
        secondary_key = 'case_id'

    # Verify that secondary key data actually exists in the normalized rows
    has_secondary_data = False
    if secondary_key:
        for normalized, _ in rows:
            sv = normalized.get(secondary_key)
            if sv is not None and str(sv).strip():
                has_secondary_data = True
                break
    if not has_secondary_data:
        secondary_key = None

    # Separate valid rows (have primary key) from invalid (no key → corrupted)
    valid_rows = []
    no_key = []
    for normalized, issues in rows:
        if normalized.get(key_field) is not None:
            valid_rows.append((normalized, issues))
        else:
            no_key.append((normalized, issues))

    # Group by primary key
    groups = {}
    for normalized, issues in valid_rows:
        kv = normalized[key_field]
        groups.setdefault(kv, []).append((normalized, issues))

    existing_keys = _get_existing_keys(Model, key_field)

    if multi_row:
        inserted, still_pending, newly_corrupted = _process_multirow(
            groups, Model, key_field, secondary_key, kb, existing_keys
        )
    else:
        inserted, still_pending, newly_corrupted = _process_singlerow(
            groups, Model, key_field, secondary_key, kb, existing_keys
        )

    newly_corrupted.extend(no_key)
    return inserted, still_pending, newly_corrupted


# ---------------------------------------------------------------------------
# Single-row table logic (labs, ICD10)
# ---------------------------------------------------------------------------

def _process_singlerow(groups, Model, key_field, secondary_key, kb, existing_keys):
    """Process groups for single-row tables.

    Rules:
    - Key already in DB → rows are duplicates of existing data → hold for
      disambiguation (maybe we can use them to fill info, but not via majority vote)
    - Unique key (1 row in group) + KB-consistent → insert
    - Unique key but KB-inconsistent → hold
    - Duplicate key (N rows) → try to disambiguate with KB, else hold all
    """
    inserted = 0
    pending = []
    corrupted = []
    to_insert = []  # Deferred DB objects; KB/existing_keys updated inline

    for key_val, group in groups.items():
        if key_val in existing_keys:
            # Key already in DB. Try to use these rows to disambiguate / enrich,
            # but ONLY if they're consistent with KB. For now, we attempt to
            # fill empty fields on the existing record using rows that fully
            # match the DB on non-empty fields.
            filled = _try_fill_from_consistent(group, key_val, Model, key_field, secondary_key, kb)
            if filled:
                inserted += filled
            # These rows are consumed — they either helped or they're corrupted
            corrupted.extend(group)
            continue

        if len(group) == 1:
            row, issues = group[0]
            if _is_kb_consistent(row, key_field, secondary_key, kb):
                kwargs = _build_kwargs(row, Model)
                if kwargs:
                    to_insert.append(Model(**kwargs))
                    inserted += 1
                    existing_keys.add(key_val)
                    _update_kb(kb, row)
                else:
                    corrupted.append((row, issues))
            else:
                # KB says this row's key pair is wrong → hold for later
                pending.append((row, issues))
        else:
            # Multiple rows with same key → try disambiguation
            winner = _disambiguate(group, key_field, secondary_key, kb)
            if winner is not None:
                kwargs = _build_kwargs(winner, Model)
                if kwargs:
                    to_insert.append(Model(**kwargs))
                    inserted += 1
                    existing_keys.add(key_val)
                    _update_kb(kb, winner)
                # Flag the losers as corrupted
                for row, issues in group:
                    if row is not winner:
                        corrupted.append((row, issues))
            else:
                # Can't decide → hold all for next iteration
                pending.extend(group)

    if to_insert:
        Model.objects.bulk_create(to_insert, batch_size=1000)
    return inserted, pending, corrupted


def _try_fill_from_consistent(group, key_val, Model, key_field, secondary_key, kb):
    """For rows whose key already exists in DB: try to fill empty DB fields.

    Strict rule: only fill a cell if we can narrow the candidate rows down to
    EXACTLY ONE through cross-table evidence (KB join) + field-level consistency.
    That single row is the only source of truth for filling empty cells.

    Steps:
    1. Filter to rows that pass KB consistency (cross-table join check)
    2. Filter to rows that don't contradict any non-empty DB field
    3. If EXACTLY ONE row survives both filters → use it to fill empty DB fields
    4. If multiple survive → do NOT fill anything (can't prove which row is correct)

    Returns count of fields updated (0 or 1 if anything changed).
    """
    try:
        db_obj = Model.objects.filter(**{key_field: key_val}).first()
    except Exception:
        return 0
    if db_obj is None:
        return 0

    model_fields = _get_model_fields(Model)
    # Collect current DB values
    db_vals = {}
    for f in model_fields:
        v = getattr(db_obj, f, None)
        db_vals[f] = v

    # Step 1+2: Filter by KB consistency AND field-level consistency with DB
    consistent_rows = []
    for normalized, issues in group:
        # KB check: cross-table join confirms this row's key pair
        if not _is_kb_consistent(normalized, key_field, secondary_key, kb):
            continue
        # Field-level check: no contradictions with existing non-empty DB fields
        contradicts = False
        for f in model_fields:
            db_v = db_vals.get(f)
            row_v = normalized.get(f)
            if db_v is None or str(db_v).strip() == '':
                continue  # DB empty → no contradiction possible
            if row_v is None or str(row_v).strip() == '':
                continue  # Row empty → no contradiction
            if str(db_v).strip() != str(row_v).strip():
                contradicts = True
                break
        if not contradicts:
            consistent_rows.append(normalized)

    # Step 3: Only proceed if EXACTLY ONE row survived both filters.
    # Multiple survivors = ambiguous, can't prove which is the real row.
    if len(consistent_rows) != 1:
        return 0

    # Single surviving row — confirmed via cross-table KB join and field
    # consistency. Safe to fill empty DB fields from this row.
    winner = consistent_rows[0]
    updated = False
    for f in model_fields:
        if f == key_field:
            continue
        db_v = db_vals.get(f)
        if db_v is not None and str(db_v).strip() != '':
            continue  # Already has data

        v = winner.get(f)
        if v is not None and str(v).strip() != '':
            setattr(db_obj, f, v)
            updated = True

    if updated:
        db_obj.save()
        return 1
    return 0


# ---------------------------------------------------------------------------
# Multi-row table logic (device motion, 1Hz, medication, nursing)
# ---------------------------------------------------------------------------

def _process_multirow(groups, Model, key_field, secondary_key, kb, existing_keys):
    """Process groups for multi-row tables.

    Rules:
    - If table has no secondary key data → insert all valid rows (bulk)
    - If table has secondary key:
      - Within each primary key group, secondary key must be internally consistent
      - Consistent group + KB-consistent → insert all
      - Inconsistent secondary keys → use KB to pick correct value, flag rest
      - Unknown in KB and internally conflicting → hold all
    """
    inserted = 0
    pending = []
    corrupted = []

    if not secondary_key:
        # No secondary key → insert all valid rows via bulk_create
        objects = []
        for key_val, group in groups.items():
            for normalized, issues in group:
                kwargs = _build_kwargs(normalized, Model)
                if kwargs:
                    objects.append(Model(**kwargs))
                else:
                    corrupted.append((normalized, issues))
        if objects:
            Model.objects.bulk_create(objects, batch_size=500)
            inserted = len(objects)
        return inserted, pending, corrupted

    # Has secondary key → check consistency within each group
    to_insert = []  # Deferred DB objects; KB updated inline
    for key_val, group in groups.items():
        # Collect secondary key values in this group
        sec_vals = set()
        for normalized, _ in group:
            sv = normalized.get(secondary_key)
            if sv is not None and str(sv).strip():
                sec_vals.add(str(sv).strip())

        if len(sec_vals) <= 1:
            # All rows agree on secondary key (or none have it) → check KB
            sec_val = sec_vals.pop() if sec_vals else None
            if sec_val and not _check_key_pair(key_val, sec_val, key_field, secondary_key, kb):
                # KB conflict → hold
                pending.extend(group)
                continue

            # KB consistent or unknown → collect for bulk insert, update KB
            for normalized, issues in group:
                kwargs = _build_kwargs(normalized, Model)
                if kwargs:
                    to_insert.append(Model(**kwargs))
                    inserted += 1
                    _update_kb(kb, normalized)
                else:
                    corrupted.append((normalized, issues))
        else:
            # Conflicting secondary keys within group → try KB disambiguation
            known_sec = _get_known_secondary(key_val, key_field, secondary_key, kb)
            if known_sec:
                # KB tells us the correct secondary key value
                for normalized, issues in group:
                    sv = str(normalized.get(secondary_key, '')).strip()
                    if sv == known_sec or not sv:
                        kwargs = _build_kwargs(normalized, Model)
                        if kwargs:
                            to_insert.append(Model(**kwargs))
                            inserted += 1
                            _update_kb(kb, normalized)
                        else:
                            corrupted.append((normalized, issues))
                    else:
                        corrupted.append((normalized, issues))
            else:
                # No KB info → hold all for later
                pending.extend(group)

    if to_insert:
        Model.objects.bulk_create(to_insert, batch_size=1000)
    return inserted, pending, corrupted


# ---------------------------------------------------------------------------
# KB consistency checks
# ---------------------------------------------------------------------------

def _is_kb_consistent(row, key_field, secondary_key, kb):
    """Check if a row's key pair doesn't conflict with KB. True = no conflict."""
    if not secondary_key:
        return True

    kv = row.get(key_field)
    sv = row.get(secondary_key)
    if sv is None or str(sv).strip() == '':
        return True  # No secondary key to check → no conflict

    return _check_key_pair(kv, str(sv).strip(), key_field, secondary_key, kb)


def _check_key_pair(primary_val, secondary_val, key_field, secondary_key, kb):
    """Check if a primary↔secondary key pair is consistent with KB.

    Returns True if no conflict (including if KB has no info).
    """
    if key_field == 'case_id' and secondary_key == 'patient_id':
        known_pid = kb['case_to_patient'].get(primary_val)
        if known_pid and known_pid != secondary_val:
            return False
    elif key_field == 'patient_id' and secondary_key == 'case_id':
        # Check reverse: does this case_id map to a different patient_id?
        try:
            cid = int(float(str(secondary_val)))
        except (ValueError, TypeError):
            return True
        known_pid = kb['case_to_patient'].get(cid)
        if known_pid and known_pid != str(primary_val):
            return False
    return True


def _get_known_secondary(primary_val, key_field, secondary_key, kb):
    """Get the known secondary key value for a primary key from KB, or None."""
    if key_field == 'case_id' and secondary_key == 'patient_id':
        return kb['case_to_patient'].get(primary_val)
    elif key_field == 'patient_id' and secondary_key == 'case_id':
        cases = kb['patient_to_cases'].get(str(primary_val), set())
        if len(cases) == 1:
            return str(next(iter(cases)))
    return None


def _disambiguate(group, key_field, secondary_key, kb):
    """Try to pick the single correct row from a duplicate group.

    Strategy (in order):
    1. KB consistency filter → if exactly 1 row survives → winner
    2. KB known secondary key → filter by correct patient_id
    3. Consensus scoring → pick the real row closest to group consensus

    Returns the winning row dict, or None if can't decide.
    """
    candidates = list(group)  # [(row, issues), ...]

    # Step 1: Filter by KB consistency (if secondary key exists)
    if secondary_key:
        consistent = [(r, i) for r, i in candidates
                      if _is_kb_consistent(r, key_field, secondary_key, kb)]
        if len(consistent) == 1:
            return consistent[0][0]
        if consistent:
            candidates = consistent

        # Step 2: Filter by known secondary key
        kv = group[0][0][key_field]
        known_sec = _get_known_secondary(kv, key_field, secondary_key, kb)
        if known_sec:
            matching = [(r, i) for r, i in candidates
                        if str(r.get(secondary_key, '')).strip() == known_sec
                        or not str(r.get(secondary_key, '')).strip()]
            if len(matching) == 1:
                return matching[0][0]
            if matching:
                candidates = matching

    # Step 3: Consensus scoring — pick the real row that best represents
    # the group. For each field, compute the most common non-null value.
    # Score each row by how many of its fields match the consensus.
    # This picks a REAL row, not a synthetic merge.
    if len(candidates) < 2:
        return candidates[0][0] if candidates else None

    return _pick_best_row(candidates, key_field)


def _pick_best_row(candidates, key_field):
    """Pick the row that best matches group consensus.

    For each field, find the most common value. Score each row by how many
    fields match. Return the highest-scoring REAL row.
    """
    from collections import Counter

    rows = [r for r, _ in candidates]

    # Collect all fields
    all_fields = set()
    for row in rows:
        all_fields.update(row.keys())
    all_fields.discard(key_field)

    # Compute consensus per field
    consensus = {}
    for field in all_fields:
        values = []
        for row in rows:
            v = row.get(field)
            if v is not None and str(v).strip():
                values.append(str(v).strip())
        if values:
            counts = Counter(values)
            consensus[field] = counts.most_common(1)[0][0]

    # Score each row
    best_row = None
    best_score = -1
    best_nulls = float('inf')

    for row in rows:
        score = 0
        nulls = 0
        for field in all_fields:
            v = row.get(field)
            if v is None or str(v).strip() == '':
                nulls += 1
                continue
            if field in consensus and str(v).strip() == consensus[field]:
                score += 1

        # Prefer: highest consensus match, then fewest nulls
        if score > best_score or (score == best_score and nulls < best_nulls):
            best_score = score
            best_nulls = nulls
            best_row = row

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

    return normalize_dataframe(df, mapping, config)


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
    """Cached list of model field names (excluding id)."""
    return list(_cached_model_fields(_mlabel(Model)))


def _build_kwargs(normalized, Model):
    """Build Django model kwargs — cached metadata, no per-call introspection."""
    from django.utils import timezone
    from django.utils.dateparse import parse_datetime

    label = _mlabel(Model)
    model_fields = set(_cached_model_fields(label))
    nullable = _cached_nullable_fields(label)
    ftypes = _cached_field_types(label)

    kwargs = {}
    for field_name, value in normalized.items():
        if field_name not in model_fields:
            continue
        if value is None:
            kwargs[field_name] = None if field_name in nullable else ''
            continue
        ftype = ftypes.get(field_name, 'str')
        if ftype == 'datetime':
            try:
                dt = parse_datetime(str(value).replace(' ', 'T', 1))
                if dt and dt.tzinfo is None:
                    dt = timezone.make_aware(dt)
                kwargs[field_name] = dt
            except Exception:
                kwargs[field_name] = None
        elif ftype == 'int':
            try:
                kwargs[field_name] = int(float(str(value)))
            except (ValueError, TypeError):
                kwargs[field_name] = None
        else:
            kwargs[field_name] = value

    return kwargs


def _field_is_nullable(Model, field_name):
    """Cached nullable check."""
    return field_name in _cached_nullable_fields(_mlabel(Model))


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

    rows = normalize_dataframe(df, mapping, config)
    objects = []
    for normalized, issues in rows:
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
    for normalized, issues in normalize_dataframe(df, mapping, config):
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
        for normalized, issues in normalize_dataframe(df, mapping, config):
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
    2. Run full error pipeline (iterative insert + disambiguation)
    3. Load clean files as ground truth
    4. Compare every DB cell against ground truth, per table and per field

    Returns detailed per-table, per-field accuracy with mismatch samples.
    """
    # ── Step 1: Run the error pipeline ──
    pipeline_result = run_pipeline()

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
        for normalized, issues in normalize_dataframe(df, mapping, config):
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
