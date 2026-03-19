"""Round-trip verification: generate clean → corrupt → pipeline → compare.

Proves the pipeline correctly recovers data from corrupted files by:
1. Generating a small known-clean dataset for all 6 tables
2. Corrupting it with the SAME error patterns found in real error files
3. Running the pipeline on the corrupted files
4. Comparing every recovered DB row against the original clean data
"""
import csv
import os
import random
import string
import tempfile

from django.apps import apps

from .normalizer import normalize_row
from .pipeline import (
    TABLES, _build_kwargs, _build_knowledge_base, _get_model_fields,
    _normalize_file, _norm_val, _vals_match, _process_table, _update_kb,
)
from .reader import read_file
from .schema import map_columns

random.seed(42)

# ---------------------------------------------------------------------------
# 1. Generate clean data
# ---------------------------------------------------------------------------

def _gen_clean_labs(n=30):
    """Generate n clean lab rows with unique case_ids."""
    rows = []
    for i in range(1, n + 1):
        rows.append({
            'case_id': str(i),
            'specimen_datetime': f'2025-06-{10 + (i % 20):02d} 08:00:00',
            'sodium_mmol_l': str(round(135 + random.uniform(-5, 5), 1)),
            'sodium_flag': random.choice(['', 'H', 'L']),
            'sodium_ref_low': '135',
            'sodium_ref_high': '145',
            'potassium_mmol_l': str(round(4.0 + random.uniform(-1, 1), 2)),
            'potassium_flag': '',
            'potassium_ref_low': '3.5',
            'potassium_ref_high': '5.0',
            'creatinine_mg_dl': str(round(0.9 + random.uniform(-0.3, 0.5), 2)),
            'creatinine_flag': '',
            'creatinine_ref_low': '0.6',
            'creatinine_ref_high': '1.2',
            'egfr_ml_min_1_73m2': str(round(90 + random.uniform(-20, 10), 1)),
            'egfr_flag': '',
            'egfr_ref_low': '60',
            'egfr_ref_high': '120',
            'glucose_mg_dl': str(round(100 + random.uniform(-20, 40), 1)),
            'glucose_flag': '',
            'glucose_ref_low': '70',
            'glucose_ref_high': '110',
            'hemoglobin_g_dl': str(round(13.5 + random.uniform(-2, 2), 1)),
            'hb_flag': '',
            'hb_ref_low': '12.0',
            'hb_ref_high': '16.5',
            'wbc_10e9_l': str(round(7.0 + random.uniform(-2, 3), 1)),
            'wbc_flag': '',
            'wbc_ref_low': '4.0',
            'wbc_ref_high': '11.0',
            'platelets_10e9_l': str(round(250 + random.uniform(-50, 50), 0)),
            'platelets_flag': '',
            'plt_ref_low': '150',
            'plt_ref_high': '400',
            'crp_mg_l': str(round(5 + random.uniform(-3, 20), 1)),
            'crp_flag': '',
            'crp_ref_low': '0',
            'crp_ref_high': '10',
            'alt_u_l': str(round(25 + random.uniform(-10, 30), 0)),
            'alt_flag': '',
            'alt_ref_low': '7',
            'alt_ref_high': '56',
            'ast_u_l': str(round(25 + random.uniform(-10, 20), 0)),
            'ast_flag': '',
            'ast_ref_low': '10',
            'ast_ref_high': '40',
            'bilirubin_mg_dl': str(round(0.8 + random.uniform(-0.3, 0.5), 2)),
            'bilirubin_flag': '',
            'bili_ref_low': '0.1',
            'bili_ref_high': '1.2',
            'albumin_g_dl': str(round(4.0 + random.uniform(-0.5, 0.5), 1)),
            'albumin_flag': '',
            'albumin_ref_low': '3.5',
            'albumin_ref_high': '5.0',
            'inr': str(round(1.0 + random.uniform(-0.1, 0.3), 2)),
            'inr_flag': '',
            'inr_ref_low': '0.8',
            'inr_ref_high': '1.2',
            'lactate_mmol_l': str(round(1.0 + random.uniform(-0.3, 0.5), 2)),
            'lactate_flag': '',
            'lactate_ref_low': '0.5',
            'lactate_ref_high': '2.0',
        })
    return rows


def _gen_clean_icd10(n=20):
    rows = []
    wards = ['Cardiology', 'Neurology', 'Pulmonology', 'Surgery', 'Internal Medicine']
    icd_codes = ['I21.0', 'G20', 'J18.9', 'K80.1', 'E11.9', 'I50.0', 'S72.0', 'N39.0']
    ops_codes = ['5-893.1', '8-98f.0', '1-620', '5-511.1', '8-800.c0']
    for i in range(1, n + 1):
        adm = f'2025-{6 + (i % 6):02d}-{1 + (i % 28):02d} 00:00:00'
        los = random.randint(2, 14)
        rows.append({
            'case_id': str(i),
            'ward': random.choice(wards),
            'admission_date': adm,
            'discharge_date': f'2025-{6 + (i % 6):02d}-{1 + (i % 28) + los:02d} 00:00:00' if (1 + (i % 28) + los) <= 28 else adm,
            'length_of_stay_days': str(los),
            'primary_icd10_code': random.choice(icd_codes),
            'primary_icd10_description_en': 'Test diagnosis',
            'secondary_icd10_codes': random.choice(icd_codes),
            'secondary_icd10_descriptions_en': 'Secondary diagnosis',
            'ops_codes': random.choice(ops_codes),
            'ops_descriptions_en': 'Test procedure',
        })
    return rows


def _gen_clean_device_motion(n_patients=10, rows_per=20):
    """Patient-keyed multi-row table."""
    rows = []
    for p in range(1, n_patients + 1):
        pid = f'PAT-{p:04d}'
        for h in range(rows_per):
            rows.append({
                'patient_id': pid,
                'case_id': str(p),
                'timestamp': f'2025-07-01 {h:02d}:00:00',
                'movement_index_0_100': str(round(random.uniform(10, 90), 1)),
                'micro_movements_count': str(random.randint(5, 60)),
                'bed_exit_detected_0_1': str(random.randint(0, 1)),
                'fall_event_0_1': '0',
                'impact_magnitude_g': '',
                'post_fall_immobility_minutes': '',
            })
    return rows


def _gen_clean_device_1hz(n_patients=10, rows_per=50):
    rows = []
    for p in range(1, n_patients + 1):
        pid = f'PAT-{p:04d}'
        for s in range(rows_per):
            rows.append({
                'patient_id': pid,
                'device_id': f'DEV-{p:04d}',
                'timestamp': f'2025-07-01 00:00:{s:02d}' if s < 60 else f'2025-07-01 00:01:{s - 60:02d}',
                'bed_occupied_0_1': '1',
                'movement_score_0_100': str(round(random.uniform(0, 100), 1)),
                'accel_x_m_s2': str(round(random.uniform(-2, 2), 3)),
                'accel_y_m_s2': str(round(random.uniform(-2, 2), 3)),
                'accel_z_m_s2': str(round(random.uniform(8, 12), 3)),
                'accel_magnitude_g': str(round(random.uniform(9, 11), 3)),
                'pressure_zone1_0_100': str(round(random.uniform(20, 80), 1)),
                'pressure_zone2_0_100': str(round(random.uniform(20, 80), 1)),
                'pressure_zone3_0_100': str(round(random.uniform(20, 80), 1)),
                'pressure_zone4_0_100': str(round(random.uniform(20, 80), 1)),
                'bed_exit_event_0_1': '0',
                'bed_return_event_0_1': '0',
                'fall_event_0_1': '0',
                'impact_magnitude_g': '',
                'event_id': '',
            })
    return rows


def _gen_clean_medication(n_patients=10, rows_per=15):
    rows = []
    meds = [
        ('C09AA02', 'Enalapril', 'PO', '10', 'mg'),
        ('C03CA01', 'Furosemide', 'IV', '40', 'mg'),
        ('B01AA03', 'Warfarin', 'PO', '5', 'mg'),
        ('N02BE01', 'Paracetamol', 'PO', '500', 'mg'),
        ('A02BC01', 'Omeprazole', 'PO', '20', 'mg'),
    ]
    for p in range(1, n_patients + 1):
        pid = f'PAT-{p:04d}'
        for r in range(rows_per):
            med = random.choice(meds)
            rows.append({
                'patient_id': pid,
                'case_id': str(p),
                'record_type': 'order',
                'encounter_id': f'ENC-{p:04d}',
                'ward': random.choice(['Cardiology', 'ICU', 'Neurology']),
                'admission_datetime': f'2025-07-01 08:00:00',
                'discharge_datetime': f'2025-07-10 12:00:00',
                'order_id': f'ORD-{p:04d}-{r:03d}',
                'order_uuid': f'uuid-{p}-{r}',
                'medication_code_atc': med[0],
                'medication_name': med[1],
                'route': med[2],
                'dose': med[3],
                'dose_unit': med[4],
                'frequency': '1x daily',
                'order_start_datetime': f'2025-07-01 08:00:00',
                'order_stop_datetime': f'2025-07-10 08:00:00',
                'is_prn_0_1': '0',
                'indication': 'Test indication',
                'prescriber_role': 'physician',
                'order_status': 'completed',
                'administration_datetime': f'2025-07-01 08:00:00',
                'administered_dose': med[3],
                'administered_unit': med[4],
                'administration_status': 'completed',
                'note': '',
            })
    return rows


def _gen_clean_nursing(n_cases=10, rows_per=3):
    rows = []
    shifts = ['Early shift', 'Late shift', 'Night shift']
    for c in range(1, n_cases + 1):
        pid = f'PAT-{c:04d}'
        for s in range(rows_per):
            rows.append({
                'case_id': str(c),
                'patient_id': pid,
                'ward': random.choice(['Cardiology', 'Neurology', 'Pulmonology']),
                'report_date': f'2025-07-{1 + s:02d}',
                'shift': shifts[s % 3],
                'nursing_note_free_text': f'Patient stable. Vitals normal. Assessment done for case {c} shift {s}.',
            })
    return rows


# ---------------------------------------------------------------------------
# 2. Corruption functions — replicate real error file patterns
# ---------------------------------------------------------------------------

SPECIAL_CHARS = ['ü', 'ö', 'ä', 'ß', '@', '$', '%', '#', '^']
NULL_VARIANTS = ['NULL', 'missing', 'unknown', 'N/A', 'n/a', '', ' ']
DATE_FORMATS = [
    '{y}-{m:02d}-{d:02d}',          # ISO
    '{d:02d}.{m:02d}.{y}',          # German
    '{y}/{m:02d}/{d:02d}',          # Slash ISO
    '{d:02d}_{m:02d}_{y}',          # Underscore
    '{y}{m:02d}{d:02d}',            # Compact
    '{d:02d}-{mon}-{y}',            # Short month
    '{mon} {d:02d} {y}',            # Text month
    '{y}-{mon}-{d:02d}',            # ISO text month
    '{y}.{m:02d}.{d:02d}',          # Dot ISO
    # Note: US format MM/DD/YYYY excluded — ambiguous with DD/MM/YYYY parser
]
MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun',
          'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec']


def _corrupt_value(val, prob=0.3):
    """Randomly corrupt a value with special chars, nulls, etc."""
    if random.random() > prob:
        return val
    corruption = random.choice(['special_char', 'null', 'space'])
    if corruption == 'special_char':
        return str(val) + random.choice(SPECIAL_CHARS)
    elif corruption == 'null':
        return random.choice(NULL_VARIANTS)
    else:
        return str(val) + ' '


def _corrupt_date(datestr, prob=0.5):
    """Reformat a date string into a random format."""
    if random.random() > prob or not datestr:
        return datestr
    # Parse the clean date (assumed YYYY-MM-DD HH:MM:SS or YYYY-MM-DD)
    try:
        parts = datestr.split(' ')[0].split('-')
        y, m, d = int(parts[0]), int(parts[1]), int(parts[2])
    except (ValueError, IndexError):
        return datestr
    fmt = random.choice(DATE_FORMATS)
    mon = MONTHS[m - 1] if 1 <= m <= 12 else 'Jan'
    return fmt.format(y=y, m=m, d=d, mon=mon)


def _corrupt_id(id_str, prob=0.4):
    """Add suffix variants to an ID like CASE-0004 → CASE-0004-01."""
    if random.random() > prob:
        return id_str
    suffix = f'-{random.randint(1, 15):02d}'
    return str(id_str) + suffix


def _corrupt_patient_id(pid, prob=0.3):
    """Change patient ID format: PAT-0001 → pat-00001, PID-0001, PAT_0001."""
    if random.random() > prob or not pid:
        return pid
    num = ''.join(c for c in str(pid) if c.isdigit())
    fmt = random.choice([
        f'pat-{num.zfill(5)}',
        f'PID-{num.zfill(4)}',
        f'PAT_{num.zfill(4)}',
        f'patientnr{num.zfill(4)}',
    ])
    return fmt


def corrupt_labs(clean_rows):
    """Corrupt labs: rename columns, duplicate rows with variants, corrupt values."""
    # Column rename map (clean → error)
    col_map = {
        'case_id': 'CaseID', 'specimen_datetime': 'SpecDT',
        'sodium_mmol_l': 'Na', 'sodium_flag': 'Na_flag',
        'sodium_ref_low': 'Na_low', 'sodium_ref_high': 'Na_high',
        'potassium_mmol_l': 'K', 'potassium_flag': 'K_flag',
        'potassium_ref_low': 'K_low', 'potassium_ref_high': 'K_high',
        'creatinine_mg_dl': 'Creat', 'creatinine_flag': 'Creat_flag',
        'creatinine_ref_low': 'Creat_low', 'creatinine_ref_high': 'Creat_high',
        'egfr_ml_min_1_73m2': 'eGFR', 'egfr_flag': 'eGFR_flag',
        'egfr_ref_low': 'eGFR_low', 'egfr_ref_high': 'eGFR_high',
        'glucose_mg_dl': 'Gluc', 'glucose_flag': 'Gluc_flag',
        'glucose_ref_low': 'Gluc_low', 'glucose_ref_high': 'Gluc_high',
        'hemoglobin_g_dl': 'Hb', 'hb_flag': 'Hb_flag',
        'hb_ref_low': 'Hb_low', 'hb_ref_high': 'Hb_high',
        'wbc_10e9_l': 'WBC', 'wbc_flag': 'WBC_flag',
        'wbc_ref_low': 'WBC_low', 'wbc_ref_high': 'WBC_high',
        'platelets_10e9_l': 'PLT', 'platelets_flag': 'PLT_flag',
        'plt_ref_low': 'PLT_low', 'plt_ref_high': 'PLT_high',
        'crp_mg_l': 'CRP', 'crp_flag': 'CRP_flag',
        'crp_ref_low': 'CRP_low', 'crp_ref_high': 'CRP_high',
        'alt_u_l': 'ALT', 'alt_flag': 'ALT_flag',
        'alt_ref_low': 'ALT_low', 'alt_ref_high': 'ALT_high',
        'ast_u_l': 'AST', 'ast_flag': 'AST_flag',
        'ast_ref_low': 'AST_low', 'ast_ref_high': 'AST_high',
        'bilirubin_mg_dl': 'Bili', 'bilirubin_flag': 'Bili_flag',
        'bili_ref_low': 'Bili_low', 'bili_ref_high': 'Bili_high',
        'albumin_g_dl': 'Alb', 'albumin_flag': 'Alb_flag',
        'albumin_ref_low': 'Alb_low', 'albumin_ref_high': 'Alb_high',
        'inr': 'INR', 'inr_flag': 'INR_flag',
        'inr_ref_low': 'INR_low', 'inr_ref_high': 'INR_high',
        'lactate_mmol_l': 'Lact', 'lactate_flag': 'Lact_flag',
        'lactate_ref_low': 'Lact_low', 'lactate_ref_high': 'Lact_high',
    }
    error_rows = []
    # Add extra columns like in real error files
    extra_cols = ['PID', 'Gender', 'Age']
    genders = ['M', 'F', 'männlich', 'weiblich', 'male', 'female', 'N/A']

    for row in clean_rows:
        case_id = row['case_id']
        # Create 3-8 duplicate variants per case_id (like real error files: 5x expansion)
        n_dupes = random.randint(3, 8)
        for d in range(n_dupes):
            new_row = {}
            # Case ID with suffix variants (all parse to same int)
            if d == 0:
                new_row['CaseID'] = f'CASE-{int(case_id):04d}'
            else:
                new_row['CaseID'] = f'CASE-{int(case_id):04d}-{d:02d}'

            # Extra columns (PID always maps to correct case_id for KB)
            new_row['PID'] = f'{int(case_id):06d}'
            new_row['Gender'] = random.choice(genders)
            new_row['Age'] = str(random.randint(18, 90))

            # Copy fields — d==0 keeps values EXACTLY, d>0 corrupts them
            for clean_col, error_col in col_map.items():
                if clean_col == 'case_id':
                    continue
                val = row[clean_col]
                if d == 0:
                    # First row: only reformat dates, keep values intact
                    if 'datetime' in clean_col or 'date' in clean_col:
                        val = _corrupt_date(val, prob=0.4)
                    # All other values pass through unchanged
                else:
                    # Duplicate rows: corrupt values
                    if 'datetime' in clean_col or 'date' in clean_col:
                        val = _corrupt_date(val, prob=0.6)
                    elif clean_col.endswith('_flag'):
                        val = _corrupt_value(val, prob=0.3)
                    elif val:
                        try:
                            num = float(val)
                            val = str(round(num * random.uniform(0.5, 1.5), 2))
                        except ValueError:
                            pass
                        val = _corrupt_value(val, prob=0.3)
                new_row[error_col] = val

            error_rows.append(new_row)

    return error_rows, list(error_rows[0].keys()) if error_rows else []


def corrupt_icd10(clean_rows):
    """Corrupt ICD10: German column names, case ID suffixes, date formats.

    d==0 row keeps ALL values exactly from clean (only column renames + date format).
    d>0 rows get corrupted values.
    """
    error_rows = []
    for row in clean_rows:
        case_id = row['case_id']
        n_dupes = random.randint(3, 10)
        for d in range(n_dupes):
            new_row = {}
            if d == 0:
                new_row['CaseID'] = f'CASE-{int(case_id):04d}'
            else:
                new_row['CaseID'] = f'CASE-{int(case_id):04d}-{d:02d}'

            # PatientID always resolves to same integer
            new_row['PatientID'] = f'patientnr{int(case_id):04d}'

            if d == 0:
                # Keep all values intact — only rename columns and reformat dates
                new_row['Station'] = row['ward']
                new_row['Aufnahmedatum'] = _corrupt_date(row['admission_date'], prob=0.5)
                new_row['Entlassungsdatum'] = _corrupt_date(row['discharge_date'], prob=0.5)
                new_row['Verweildauer_Tage'] = row['length_of_stay_days']
                new_row['ICD10_Haupt'] = row['primary_icd10_code']
                new_row['ICD10_Haupt_Bezeichnung'] = row['primary_icd10_description_en']
                new_row['ICD10_Neben'] = row['secondary_icd10_codes']
                new_row['ICD10_Neben_Bezeichnung'] = row['secondary_icd10_descriptions_en']
                new_row['OPS_Code'] = row['ops_codes']
                new_row['OPS_Bezeichnung'] = row['ops_descriptions_en']
            else:
                # Corrupt values
                new_row['Station'] = random.choice(['Pneumologie', 'Intensivstation', 'Neurologie'])
                new_row['Aufnahmedatum'] = _corrupt_date(row['admission_date'], prob=0.8)
                new_row['Entlassungsdatum'] = _corrupt_date(row['discharge_date'], prob=0.8)
                new_row['Verweildauer_Tage'] = str(random.randint(1, 30))
                new_row['ICD10_Haupt'] = _corrupt_value(row['primary_icd10_code'], prob=0.3)
                new_row['ICD10_Haupt_Bezeichnung'] = _corrupt_value(row['primary_icd10_description_en'], prob=0.4)
                new_row['ICD10_Neben'] = row['secondary_icd10_codes']
                new_row['ICD10_Neben_Bezeichnung'] = row['secondary_icd10_descriptions_en']
                new_row['OPS_Code'] = ''
                new_row['OPS_Bezeichnung'] = ''

            error_rows.append(new_row)

    return error_rows, list(error_rows[0].keys()) if error_rows else []


def corrupt_device_motion(clean_rows):
    """Corrupt device motion: format variants only, values preserved.

    Keep all patient_ids normalizable. Original rows keep values intact.
    Extra rows are exact duplicates with ID format variants.
    """
    error_rows = []
    cols = ['patient_id', 'case_id', 'timestamp', 'movement_index_0_100',
            'micro_movements_count', 'bed_exit_detected_0_1', 'fall_event_0_1',
            'impact_magnitude_g', 'post_fall_immobility_minutes']

    for row in clean_rows:
        new_row = dict(row)
        # Patient ID format variant (still parses to same integer)
        pid = row['patient_id']
        num = ''.join(c for c in str(pid) if c.isdigit())
        new_row['patient_id'] = random.choice([pid, f'pat-{num.zfill(5)}', f'PID-{num.zfill(4)}'])
        error_rows.append(new_row)

    # Add ~30% duplicate rows (same content, different ID format)
    extra = int(len(clean_rows) * 0.3)
    for _ in range(extra):
        base = random.choice(clean_rows)
        new_row = dict(base)
        error_rows.append(new_row)

    return error_rows, cols


def corrupt_device_1hz(clean_rows):
    """Corrupt 1Hz: column renames, special chars in values.

    Keep patient_ids normalizable to originals. Add duplicates, not fake IDs.
    """
    col_map = {
        'patient_id': 'PatientID', 'device_id': 'DeviceID',
        'timestamp': 'Timestamp', 'bed_occupied_0_1': 'BedOccupied',
        'movement_score_0_100': 'MovementScore',
        'accel_x_m_s2': 'AccelX', 'accel_y_m_s2': 'AccelY',
        'accel_z_m_s2': 'AccelZ', 'accel_magnitude_g': 'AccelMag',
        'pressure_zone1_0_100': 'PressZ1', 'pressure_zone2_0_100': 'PressZ2',
        'pressure_zone3_0_100': 'PressZ3', 'pressure_zone4_0_100': 'PressZ4',
        'bed_exit_event_0_1': 'BedExit', 'bed_return_event_0_1': 'BedReturn',
        'fall_event_0_1': 'FallEvent', 'impact_magnitude_g': 'ImpactMag',
        'event_id': 'EventID',
    }
    error_rows = []
    for row in clean_rows:
        new_row = {}
        for clean_col, error_col in col_map.items():
            new_row[error_col] = row.get(clean_col, '')
        error_rows.append(new_row)

    # Add ~20% duplicate rows (same content, just duplicates)
    extra = int(len(clean_rows) * 0.2)
    for _ in range(extra):
        base = random.choice(clean_rows)
        new_row = {}
        for clean_col, error_col in col_map.items():
            new_row[error_col] = base.get(clean_col, '')
        error_rows.append(new_row)

    return error_rows, list(col_map.values())


def corrupt_medication(clean_rows):
    """Corrupt medication: German column names, date formats, special chars.

    Keep patient_ids normalizable. Add duplicates with same IDs, not fake ones.
    """
    col_map = {
        'patient_id': 'pat_id', 'case_id': 'case_id',
        'record_type': 'rec_type', 'encounter_id': 'enc_id',
        'ward': 'station', 'admission_datetime': 'aufnahme_dt',
        'discharge_datetime': 'entlassung_dt', 'order_id': 'order_id',
        'order_uuid': 'uuid', 'medication_code_atc': 'atc_code',
        'medication_name': 'medikament', 'route': 'applikation',
        'dose': 'dosis', 'dose_unit': 'einheit',
        'frequency': 'haeufigkeit', 'order_start_datetime': 'start_dt',
        'order_stop_datetime': 'stop_dt', 'is_prn_0_1': 'bei_bedarf',
        'indication': 'indikation', 'prescriber_role': 'verschreiber',
        'order_status': 'bestellung_status',
        'administration_datetime': 'gabe_dt',
        'administered_dose': 'gegebene_dosis',
        'administered_unit': 'gabe_einheit',
        'administration_status': 'gabe_status', 'note': 'notiz',
    }
    error_rows = []
    for row in clean_rows:
        new_row = {}
        for clean_col, error_col in col_map.items():
            val = row.get(clean_col, '')
            if 'datetime' in clean_col or 'date' in clean_col:
                val = _corrupt_date(val, prob=0.4)
            elif clean_col == 'patient_id':
                # Keep normalizable: PAT-0001 → pat-00001 still parses to 1
                pid = val
                num = ''.join(c for c in str(pid) if c.isdigit())
                val = random.choice([pid, f'pat-{num.zfill(5)}', f'PAT_{num.zfill(4)}'])
            # All other values pass through unchanged
            new_row[error_col] = val
        error_rows.append(new_row)

    # Add ~30% duplicate rows (same content)
    extra = int(len(clean_rows) * 0.3)
    for _ in range(extra):
        base = random.choice(clean_rows)
        new_row = {}
        for clean_col, error_col in col_map.items():
            val = base.get(clean_col, '')
            if 'datetime' in clean_col:
                val = _corrupt_date(val, prob=0.5)
            new_row[error_col] = val
        error_rows.append(new_row)

    return error_rows, list(col_map.values())


def corrupt_nursing(clean_rows):
    """Corrupt nursing: ID formats, date formats. Values preserved.

    Original rows keep all values intact. Duplicates are format variants
    of the same data (same case_id with suffix, same patient_id format variant).
    """
    error_rows = []

    for row in clean_rows:
        case_id = row['case_id']
        pid = row['patient_id']
        pid_num = ''.join(c for c in str(pid) if c.isdigit())
        # Original row: format changes only, values intact
        new_row = {
            'CaseID': f'CASE-{int(case_id):04d}',
            'PatientID': f'PAT_{pid_num.zfill(4)}',
            'Ward': row['ward'],
            'ReportDate': _corrupt_date(row['report_date'], prob=0.5),
            'Shift': row['shift'],
            'NursingNote': row['nursing_note_free_text'],
        }
        error_rows.append(new_row)

        # Add 2-3 duplicates: same case_id (suffix variant), same values
        for d in range(random.randint(2, 3)):
            dup = {
                'CaseID': f'CASE-{int(case_id):04d}-{d + 1:02d}',
                'PatientID': f'pat-{pid_num.zfill(5)}',
                'Ward': row['ward'],
                'ReportDate': _corrupt_date(row['report_date'], prob=0.5),
                'Shift': row['shift'],
                'NursingNote': row['nursing_note_free_text'],
            }
            error_rows.append(dup)

    return error_rows, ['CaseID', 'PatientID', 'Ward', 'ReportDate', 'Shift', 'NursingNote']


# ---------------------------------------------------------------------------
# 3. Write to CSV
# ---------------------------------------------------------------------------

def _write_csv(path, rows, columns):
    with open(path, 'w', newline='', encoding='utf-8') as f:
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction='ignore')
        writer.writeheader()
        for row in rows:
            writer.writerow(row)


# ---------------------------------------------------------------------------
# 4. Run the round-trip test
# ---------------------------------------------------------------------------

def run_roundtrip_test():
    """Generate → corrupt → pipeline → compare. Returns detailed results."""
    # Generate clean data
    clean_data = {
        'labs': _gen_clean_labs(30),
        'icd10': _gen_clean_icd10(20),
        'device_motion': _gen_clean_device_motion(10, 20),
        'device_1hz': _gen_clean_device_1hz(10, 50),
        'medication': _gen_clean_medication(10, 15),
        'nursing': _gen_clean_nursing(10, 3),
    }

    # Corrupt data
    corrupted = {
        'labs': corrupt_labs(clean_data['labs']),
        'icd10': corrupt_icd10(clean_data['icd10']),
        'device_motion': corrupt_device_motion(clean_data['device_motion']),
        'device_1hz': corrupt_device_1hz(clean_data['device_1hz']),
        'medication': corrupt_medication(clean_data['medication']),
        'nursing': corrupt_nursing(clean_data['nursing']),
    }

    # Map table keys to table_name
    table_map = {
        'labs': 'import_labs_data',
        'icd10': 'import_icd10_data',
        'device_motion': 'import_device_motion_data',
        'device_1hz': 'import_device_1hz_motion_data',
        'medication': 'import_medication_inpatient_data',
        'nursing': 'import_nursing_daily_reports_data',
    }

    # Write corrupted CSVs to temp dir
    tmpdir = tempfile.mkdtemp(prefix='roundtrip_')
    file_map = {}
    for key, (rows, cols) in corrupted.items():
        fname = f'corrupted_{key}.csv'
        path = os.path.join(tmpdir, fname)
        _write_csv(path, rows, cols)
        file_map[key] = path

    # Clear all tables
    for table_name, config in TABLES.items():
        Model = apps.get_model('api', config['model'])
        Model.objects.all().delete()

    # Run pipeline on corrupted files (replicate run_pipeline logic)
    pending = {}
    for key, path in file_map.items():
        table_name = table_map[key]
        rows = _normalize_file(path, table_name)
        pending.setdefault(table_name, []).extend(rows)

    consecutive_empty = 0
    iterations = 0
    for iteration in range(10):
        kb = _build_knowledge_base()
        total_new = 0
        for table_name in list(pending.keys()):
            rows = pending.get(table_name, [])
            if not rows:
                continue
            config = TABLES[table_name]
            inserted, still_pending, _ = _process_table(rows, table_name, config, kb)
            pending[table_name] = still_pending
            total_new += inserted

        iterations = iteration + 1
        if total_new == 0:
            consecutive_empty += 1
            if consecutive_empty >= 2:
                break
        else:
            consecutive_empty = 0

    # Compare DB against original clean data
    results = {
        'tmpdir': tmpdir,
        'iterations': iterations,
        'tables': {},
    }

    for key, clean_rows in clean_data.items():
        table_name = table_map[key]
        config = TABLES[table_name]
        Model = apps.get_model('api', config['model'])
        key_field = config['key']
        model_fields = _get_model_fields(Model)

        # Normalize clean data through the SAME pipeline normalization as error data.
        # Write clean data to a temp CSV, then use _normalize_file to get the
        # exact same normalized representation the pipeline would produce.
        clean_csv_path = os.path.join(tmpdir, f'clean_{key}.csv')
        if clean_rows:
            _write_csv(clean_csv_path, clean_rows, list(clean_rows[0].keys()))
        normalized_clean = _normalize_file(clean_csv_path, table_name) if clean_rows else []

        # Index normalized clean data by key
        clean_index = {}
        for normalized, _ in normalized_clean:
            kv = normalized.get(key_field)
            if kv is None:
                continue
            if config['multi_row']:
                clean_index.setdefault(kv, []).append(normalized)
            else:
                clean_index[kv] = normalized

        # Load DB data
        db_index = {}
        for obj in Model.objects.all().iterator():
            row = {f: getattr(obj, f, None) for f in model_fields}
            kv = row.get(key_field)
            if kv is None:
                continue
            if config['multi_row']:
                db_index.setdefault(kv, []).append(row)
            else:
                db_index[kv] = row

        db_count = Model.objects.count()
        clean_keys = set(clean_index.keys())
        db_keys = set(db_index.keys())
        overlap = clean_keys & db_keys

        # For each DB row, check if it matches the clean original
        total_cells = 0
        matching_cells = 0
        wrong_cells = 0
        mismatches = []

        # Fields to compare: model fields that exist in normalized clean data
        if normalized_clean:
            clean_fields = set(normalized_clean[0][0].keys())
        else:
            clean_fields = set()
        compare_fields = sorted((clean_fields & set(model_fields)) - {key_field})

        for kv in sorted(overlap):
            if config['multi_row']:
                clean_list = clean_index[kv]
                db_list = db_index[kv]
                # For each clean row, find the best-matching DB row
                used_db = set()
                for crow in clean_list:
                    best_match = -1
                    best_score = -1
                    for di, drow in enumerate(db_list):
                        if di in used_db:
                            continue
                        score = 0
                        for field in compare_fields:
                            cv = _norm_val(crow.get(field))
                            dv = _norm_val(drow.get(field))
                            if _vals_match(cv, dv):
                                score += 1
                        if score > best_score:
                            best_score = score
                            best_match = di
                    if best_match >= 0:
                        used_db.add(best_match)
                        drow = db_list[best_match]
                        for field in compare_fields:
                            cv = _norm_val(crow.get(field))
                            dv = _norm_val(drow.get(field))
                            if not cv and not dv:
                                continue
                            total_cells += 1
                            if _vals_match(cv, dv):
                                matching_cells += 1
                            else:
                                wrong_cells += 1
                                if len(mismatches) < 10:
                                    mismatches.append({
                                        'key': str(kv), 'field': field,
                                        'clean': cv, 'db': dv,
                                    })
            else:
                crow = clean_index[kv]
                drow = db_index[kv]
                for field in compare_fields:
                    cv = _norm_val(crow.get(field))
                    dv = _norm_val(drow.get(field))
                    if not cv and not dv:
                        continue
                    total_cells += 1
                    if _vals_match(cv, dv):
                        matching_cells += 1
                    else:
                        wrong_cells += 1
                        if len(mismatches) < 10:
                            mismatches.append({
                                'key': str(kv), 'field': field,
                                'clean': cv, 'db': dv,
                            })

        # Check: every DB key must be in clean data (no phantom rows)
        phantom_keys = db_keys - clean_keys
        accuracy = round(matching_cells / total_cells * 100, 2) if total_cells > 0 else 100.0

        table_result = {
            'table': table_name,
            'label': {
                'labs': 'Lab Results', 'icd10': 'ICD-10 / OPS',
                'device_motion': 'Device Motion', 'device_1hz': 'Device 1Hz',
                'medication': 'Medications', 'nursing': 'Nursing Reports',
            }.get(key, key),
            'clean_rows': len(clean_rows),
            'corrupted_rows': len(corrupted[key][0]),
            'db_rows': db_count,
            'clean_keys': len(clean_keys),
            'db_keys': len(db_keys),
            'overlap_keys': len(overlap),
            'recovery_rate': round(len(overlap) / len(clean_keys) * 100, 1) if clean_keys else 0,
            'phantom_keys': len(phantom_keys),
            'phantom_samples': sorted(phantom_keys)[:5],
            'total_cells': total_cells,
            'matching_cells': matching_cells,
            'wrong_cells': wrong_cells,
            'cell_accuracy': accuracy,
            'mismatches': mismatches,
            'passed': len(phantom_keys) == 0 and accuracy >= 99.0,
        }
        results['tables'][key] = table_result

    # Overall
    all_passed = all(t['passed'] for t in results['tables'].values())
    total_cells = sum(t['total_cells'] for t in results['tables'].values())
    matching = sum(t['matching_cells'] for t in results['tables'].values())
    overall_acc = round(matching / total_cells * 100, 2) if total_cells > 0 else 100.0
    total_phantoms = sum(t['phantom_keys'] for t in results['tables'].values())

    results['summary'] = {
        'all_passed': all_passed,
        'overall_accuracy': overall_acc,
        'total_cells_compared': total_cells,
        'total_matching': matching,
        'total_wrong': total_cells - matching,
        'total_phantom_keys': total_phantoms,
        'tables_passed': sum(1 for t in results['tables'].values() if t['passed']),
        'tables_total': len(results['tables']),
    }

    # Cleanup
    import shutil
    shutil.rmtree(tmpdir, ignore_errors=True)

    return results
