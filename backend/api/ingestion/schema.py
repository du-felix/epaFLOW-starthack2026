"""Schema definitions: column aliases, table detection, key fields.

Each table config maps source column names (from clean + error files) to
Django model field names. Aliases are case-insensitive.
"""

# For each table: aliases (source → model field), key, multi_row flag
TABLES = {
    'import_labs_data': {
        'model': 'ImportLabsData',
        'key': 'case_id',
        'multi_row': False,
        'aliases': {
            # Clean file columns (lowercase match)
            'case_id': 'case_id',
            'specimen_datetime': 'specimen_datetime',
            'sodium_mmol_l': 'sodium_mmol_l',
            'sodium_flag': 'sodium_flag',
            'sodium_ref_low': 'sodium_ref_low',
            'sodium_ref_high': 'sodium_ref_high',
            'potassium_mmol_l': 'potassium_mmol_l',
            'potassium_flag': 'potassium_flag',
            'potassium_ref_low': 'potassium_ref_low',
            'potassium_ref_high': 'potassium_ref_high',
            'creatinine_mg_dl': 'creatinine_mg_dl',
            'creatinine_flag': 'creatinine_flag',
            'creatinine_ref_low': 'creatinine_ref_low',
            'creatinine_ref_high': 'creatinine_ref_high',
            'egfr_ml_min_1_73m2': 'egfr_ml_min_1_73m2',
            'egfr_flag': 'egfr_flag',
            'egfr_ref_low': 'egfr_ref_low',
            'egfr_ref_high': 'egfr_ref_high',
            'glucose_mg_dl': 'glucose_mg_dl',
            'glucose_flag': 'glucose_flag',
            'glucose_ref_low': 'glucose_ref_low',
            'glucose_ref_high': 'glucose_ref_high',
            'hemoglobin_g_dl': 'hemoglobin_g_dl',
            'hb_flag': 'hb_flag',
            'hb_ref_low': 'hb_ref_low',
            'hb_ref_high': 'hb_ref_high',
            'wbc_10e9_l': 'wbc_10e9_l',
            'wbc_flag': 'wbc_flag',
            'wbc_ref_low': 'wbc_ref_low',
            'wbc_ref_high': 'wbc_ref_high',
            'platelets_10e9_l': 'platelets_10e9_l',
            'platelets_flag': 'platelets_flag',
            'plt_ref_low': 'plt_ref_low',
            'plt_ref_high': 'plt_ref_high',
            'crp_mg_l': 'crp_mg_l',
            'crp_flag': 'crp_flag',
            'crp_ref_low': 'crp_ref_low',
            'crp_ref_high': 'crp_ref_high',
            'alt_u_l': 'alt_u_l',
            'alt_flag': 'alt_flag',
            'alt_ref_low': 'alt_ref_low',
            'alt_ref_high': 'alt_ref_high',
            'ast_u_l': 'ast_u_l',
            'ast_flag': 'ast_flag',
            'ast_ref_low': 'ast_ref_low',
            'ast_ref_high': 'ast_ref_high',
            'bilirubin_mg_dl': 'bilirubin_mg_dl',
            'bilirubin_flag': 'bilirubin_flag',
            'bili_ref_low': 'bili_ref_low',
            'bili_ref_high': 'bili_ref_high',
            'albumin_g_dl': 'albumin_g_dl',
            'albumin_flag': 'albumin_flag',
            'albumin_ref_low': 'albumin_ref_low',
            'albumin_ref_high': 'albumin_ref_high',
            'inr': 'inr',
            'inr_flag': 'inr_flag',
            'inr_ref_low': 'inr_ref_low',
            'inr_ref_high': 'inr_ref_high',
            'lactate_mmol_l': 'lactate_mmol_l',
            'lactate_flag': 'lactate_flag',
            'lactate_ref_low': 'lactate_ref_low',
            'lactate_ref_high': 'lactate_ref_high',
            # Error file extra columns (not in model, used for KB disambiguation)
            'pid': 'patient_id',
            'gender': 'gender',
            'age': 'age',
            # Error file abbreviations
            'caseid': 'case_id',
            'specdt': 'specimen_datetime',
            'na': 'sodium_mmol_l',
            'na_flag': 'sodium_flag',
            'na_low': 'sodium_ref_low',
            'na_high': 'sodium_ref_high',
            'k': 'potassium_mmol_l',
            'k_flag': 'potassium_flag',
            'k_low': 'potassium_ref_low',
            'k_high': 'potassium_ref_high',
            'creat': 'creatinine_mg_dl',
            'creat_flag': 'creatinine_flag',
            'creat_low': 'creatinine_ref_low',
            'creat_high': 'creatinine_ref_high',
            'egfr': 'egfr_ml_min_1_73m2',
            'egfr_flag': 'egfr_flag',
            'egfr_low': 'egfr_ref_low',
            'egfr_high': 'egfr_ref_high',
            'gluc': 'glucose_mg_dl',
            'gluc_flag': 'glucose_flag',
            'gluc_low': 'glucose_ref_low',
            'gluc_high': 'glucose_ref_high',
            'hb': 'hemoglobin_g_dl',
            'hb_flag': 'hb_flag',
            'hb_low': 'hb_ref_low',
            'hb_high': 'hb_ref_high',
            'wbc': 'wbc_10e9_l',
            'wbc_flag': 'wbc_flag',
            'wbc_low': 'wbc_ref_low',
            'wbc_high': 'wbc_ref_high',
            'plt': 'platelets_10e9_l',
            'plt_flag': 'platelets_flag',
            'plt_low': 'plt_ref_low',
            'plt_high': 'plt_ref_high',
            'crp': 'crp_mg_l',
            'crp_flag': 'crp_flag',
            'crp_low': 'crp_ref_low',
            'crp_high': 'crp_ref_high',
            'alt': 'alt_u_l',
            'alt_flag': 'alt_flag',
            'alt_low': 'alt_ref_low',
            'alt_high': 'alt_ref_high',
            'ast': 'ast_u_l',
            'ast_flag': 'ast_flag',
            'ast_low': 'ast_ref_low',
            'ast_high': 'ast_ref_high',
            'bili': 'bilirubin_mg_dl',
            'bili_flag': 'bilirubin_flag',
            'bili_low': 'bili_ref_low',
            'bili_high': 'bili_ref_high',
            'alb': 'albumin_g_dl',
            'alb_flag': 'albumin_flag',
            'alb_low': 'albumin_ref_low',
            'alb_high': 'albumin_ref_high',
            'inr': 'inr',
            'inr_flag': 'inr_flag',
            'inr_low': 'inr_ref_low',
            'inr_high': 'inr_ref_high',
            'lact': 'lactate_mmol_l',
            'lact_flag': 'lactate_flag',
            'lact_low': 'lactate_ref_low',
            'lact_high': 'lactate_ref_high',
            # Clinic-variant short aliases
            'dat': 'specimen_datetime',
            'cas': 'case_id',
            'pat': 'patient_id',
            'sex': 'gender',
        },
        # Fingerprint: columns that identify this as a labs file
        'fingerprint': {'na', 'sodium_mmol_l', 'potassium_mmol_l', 'crp', 'hb'},
    },
    'import_icd10_data': {
        'model': 'ImportIcd10Data',
        'key': 'case_id',
        'multi_row': False,
        'aliases': {
            'case_id': 'case_id',
            'caseid': 'case_id',
            # Error file extra (for KB disambiguation)
            'patientid': 'patient_id',
            'ward': 'ward',
            'admission_date': 'admission_date',
            'discharge_date': 'discharge_date',
            'length_of_stay_days': 'length_of_stay_days',
            'primary_icd10_code': 'primary_icd10_code',
            'primary_icd10_description_en': 'primary_icd10_description_en',
            'secondary_icd10_codes': 'secondary_icd10_codes',
            'secondary_icd10_descriptions_en': 'secondary_icd10_descriptions_en',
            'ops_codes': 'ops_codes',
            'ops_descriptions_en': 'ops_descriptions_en',
            # German aliases (error files)
            'station': 'ward',
            'aufnahmedatum': 'admission_date',
            'entlassungsdatum': 'discharge_date',
            'verweildauer_tage': 'length_of_stay_days',
            'icd10_haupt': 'primary_icd10_code',
            'icd10_haupt_bezeichnung': 'primary_icd10_description_en',
            'icd10_neben': 'secondary_icd10_codes',
            'icd10_neben_bezeichnung': 'secondary_icd10_descriptions_en',
            'ops_code': 'ops_codes',
            'ops_bezeichnung': 'ops_descriptions_en',
            # Clinic-variant short aliases
            'date_ad': 'admission_date',
            'date_dis': 'discharge_date',
            'id_pat': 'patient_id',
            'id_cas': 'case_id',
            'd_m': 'primary_icd10_code',
            'd_m_str': 'primary_icd10_description_en',
            'd_s': 'secondary_icd10_codes',
            'd_s_str': 'secondary_icd10_descriptions_en',
            'proc': 'ops_codes',
            'proc_str': 'ops_descriptions_en',
            'los': 'length_of_stay_days',
        },
        'fingerprint': {'primary_icd10_code', 'icd10_haupt', 'ops_codes', 'ops_code'},
    },
    'import_device_motion_data': {
        'model': 'ImportDeviceMotionData',
        'key': 'patient_id',
        'multi_row': True,
        'aliases': {
            'patient_id': 'patient_id',
            'timestamp': 'timestamp',
            'movement_index_0_100': 'movement_index_0_100',
            'micro_movements_count': 'micro_movements_count',
            'bed_exit_detected_0_1': 'bed_exit_detected_0_1',
            'fall_event_0_1': 'fall_event_0_1',
            'impact_magnitude_g': 'impact_magnitude_g',
            'post_fall_immobility_minutes': 'post_fall_immobility_minutes',
            # Clinic-variant short aliases
            'date': 'timestamp',
            'id': 'patient_id',
            'idx_mov': 'movement_index_0_100',
            'num_mov': 'micro_movements_count',
            'num_ex': 'bed_exit_detected_0_1',
            'mag_impact': 'impact_magnitude_g',
            'min_immob': 'post_fall_immobility_minutes',
        },
        'fingerprint': {'movement_index_0_100', 'micro_movements_count', 'bed_exit_detected_0_1'},
    },
    'import_device_1hz_motion_data': {
        'model': 'ImportDevice1HzMotionData',
        'key': 'patient_id',
        'multi_row': True,
        'aliases': {
            'patient_id': 'patient_id',
            'patientid': 'patient_id',
            'device_id': 'device_id',
            'deviceid': 'device_id',
            'timestamp': 'timestamp',
            'bed_occupied_0_1': 'bed_occupied_0_1',
            'bedoccupied': 'bed_occupied_0_1',
            'movement_score_0_100': 'movement_score_0_100',
            'movementscore': 'movement_score_0_100',
            'accel_x_m_s2': 'accel_x_m_s2',
            'accelx': 'accel_x_m_s2',
            'accel_y_m_s2': 'accel_y_m_s2',
            'accely': 'accel_y_m_s2',
            'accel_z_m_s2': 'accel_z_m_s2',
            'accelz': 'accel_z_m_s2',
            'accel_magnitude_g': 'accel_magnitude_g',
            'accelmag': 'accel_magnitude_g',
            'pressure_zone1_0_100': 'pressure_zone1_0_100',
            'pressz1': 'pressure_zone1_0_100',
            'pressure_zone2_0_100': 'pressure_zone2_0_100',
            'pressz2': 'pressure_zone2_0_100',
            'pressure_zone3_0_100': 'pressure_zone3_0_100',
            'pressz3': 'pressure_zone3_0_100',
            'pressure_zone4_0_100': 'pressure_zone4_0_100',
            'pressz4': 'pressure_zone4_0_100',
            'bed_exit_event_0_1': 'bed_exit_event_0_1',
            'bedexit': 'bed_exit_event_0_1',
            'bed_return_event_0_1': 'bed_return_event_0_1',
            'bedreturn': 'bed_return_event_0_1',
            'fall_event_0_1': 'fall_event_0_1',
            'fallevent': 'fall_event_0_1',
            'impact_magnitude_g': 'impact_magnitude_g',
            'impactmag': 'impact_magnitude_g',
            'event_id': 'event_id',
            'eventid': 'event_id',
            # Clinic-variant short aliases
            'id_pat': 'patient_id',
            'id_dev': 'device_id',
            'date': 'timestamp',
            'accx': 'accel_x_m_s2',
            'accy': 'accel_y_m_s2',
            'accz': 'accel_z_m_s2',
            'acc_mag': 'accel_magnitude_g',
            'exit': 'bed_exit_event_0_1',
            'return': 'bed_return_event_0_1',
            'zone1_pa': 'pressure_zone1_0_100',
            'zone2_pa': 'pressure_zone2_0_100',
            'zone3_pa': 'pressure_zone3_0_100',
            'zone4_pa': 'pressure_zone4_0_100',
            'fall': 'fall_event_0_1',
            'imp_mag': 'impact_magnitude_g',
            'occ': 'bed_occupied_0_1',
            'mov': 'movement_score_0_100',
        },
        'fingerprint': {'accel_x_m_s2', 'accelx', 'pressure_zone1_0_100', 'pressz1', 'device_id', 'deviceid'},
    },
    'import_medication_inpatient_data': {
        'model': 'ImportMedicationInpatientData',
        'key': 'patient_id',
        'multi_row': True,
        'aliases': {
            'patient_id': 'patient_id',
            'record_type': 'record_type',
            'encounter_id': 'encounter_id',
            'ward': 'ward',
            'admission_datetime': 'admission_datetime',
            'discharge_datetime': 'discharge_datetime',
            'order_id': 'order_id',
            'order_uuid': 'order_uuid',
            'medication_code_atc': 'medication_code_atc',
            'medication_name': 'medication_name',
            'route': 'route',
            'dose': 'dose',
            'dose_unit': 'dose_unit',
            'frequency': 'frequency',
            'order_start_datetime': 'order_start_datetime',
            'order_stop_datetime': 'order_stop_datetime',
            'is_prn_0_1': 'is_prn_0_1',
            'indication': 'indication',
            'prescriber_role': 'prescriber_role',
            'order_status': 'order_status',
            'administration_datetime': 'administration_datetime',
            'administered_dose': 'administered_dose',
            'administered_unit': 'administered_unit',
            'administration_status': 'administration_status',
            'note': 'note',
            # German aliases (error files)
            'rec_type': 'record_type',
            'pat_id': 'patient_id',
            'enc_id': 'encounter_id',
            'station': 'ward',
            'aufnahme_dt': 'admission_datetime',
            'entlassung_dt': 'discharge_datetime',
            'uuid': 'order_uuid',
            'atc_code': 'medication_code_atc',
            'medikament': 'medication_name',
            'applikation': 'route',
            'dosis': 'dose',
            'einheit': 'dose_unit',
            'haeufigkeit': 'frequency',
            'start_dt': 'order_start_datetime',
            'stop_dt': 'order_stop_datetime',
            'bei_bedarf': 'is_prn_0_1',
            'indikation': 'indication',
            'verschreiber': 'prescriber_role',
            'bestellung_status': 'order_status',
            'gabe_dt': 'administration_datetime',
            'gegebene_dosis': 'administered_dose',
            'gabe_einheit': 'administered_unit',
            'gabe_status': 'administration_status',
            'notiz': 'note',
            # Clinic-variant short aliases
            'type': 'record_type',
            'id_1': 'patient_id',
            'id_2': 'encounter_id',
            'id_order1': 'order_id',
            'id_order2': 'order_uuid',
            'atc': 'medication_code_atc',
            'name': 'medication_name',
            'via': 'route',
            'amount': 'dose',
            'unit': 'dose_unit',
            'freq': 'frequency',
            'date_ad': 'admission_datetime',
            'date_dis': 'discharge_datetime',
            'date_order1': 'order_start_datetime',
            'date_order2': 'order_stop_datetime',
            'prn': 'is_prn_0_1',
            'indic': 'indication',
            'role': 'prescriber_role',
            'notes': 'note',
        },
        'fingerprint': {'medication_name', 'medikament', 'order_uuid', 'uuid', 'order_id'},
    },
    'import_nursing_daily_reports_data': {
        'model': 'ImportNursingDailyReportsData',
        'key': 'case_id',
        'multi_row': True,
        'aliases': {
            'case_id': 'case_id',
            'caseid': 'case_id',
            'patient_id': 'patient_id',
            'patientid': 'patient_id',
            'ward': 'ward',
            'report_date': 'report_date',
            'reportdate': 'report_date',
            'shift': 'shift',
            'nursing_note_free_text': 'nursing_note_free_text',
            'nursingnote': 'nursing_note_free_text',
            'report_text': 'nursing_note_free_text',
            'date': 'report_date',
            'dat': 'report_date',
            'txt': 'nursing_note_free_text',
            'cas': 'case_id',
            'pat': 'patient_id',
            'war': 'ward',
            'shf': 'shift',
        },
        'fingerprint': {'nursing_note_free_text', 'nursingnote', 'shift', 'report_text'},
    },
}


def map_columns(source_columns, table_name):
    """Map source column names to model field names using aliases.

    Returns {source_col: model_field} for matched columns.
    Conservative: only maps columns we're sure about.
    """
    config = TABLES[table_name]
    aliases = config['aliases']

    # Build case-insensitive lookup
    alias_lower = {k.lower(): v for k, v in aliases.items()}

    mapping = {}
    for col in source_columns:
        key = col.strip().lower()
        if key in alias_lower:
            mapping[col] = alias_lower[key]

    return mapping


def detect_table(source_columns, df=None):
    """Detect which table a file belongs to based on column fingerprints.

    Falls back to content-based heuristics when column names are generic
    (col1, col2, ...) or missing (integer indices).

    Returns table_name or None.
    """
    cols_lower = {str(c).strip().lower() for c in source_columns}

    best_table = None
    best_score = 0

    for table_name, config in TABLES.items():
        fingerprint = config.get('fingerprint', set())
        score = len(fingerprint & cols_lower)
        if score > best_score:
            best_score = score
            best_table = table_name

    if best_score > 0:
        return best_table

    # Fallback: content-based detection when headers are generic/missing
    if df is not None and len(df) > 0:
        return _detect_table_from_content(df)

    return None


def _detect_table_from_content(df):
    """Detect table type by analyzing cell values in the DataFrame."""
    import re
    sample = df.head(20)
    ncols = len(sample.columns)

    # Collect column-level signals
    has_icd = False
    has_ops = False
    has_atc = False
    has_uuid = False
    has_nursing_text = False
    has_lab_refs = False
    has_flags = False
    has_accel = False
    has_pressure_zones = False
    has_shift = False
    has_record_type = False
    flag_cols = 0
    datetime_cols = 0
    ref_pair_cols = 0

    for col in sample.columns:
        vals = sample[col].dropna().astype(str).tolist()
        if not vals:
            continue

        # ICD-10 codes
        icd_matches = sum(1 for v in vals if re.match(r'^[A-Z]\d{2}(\.\d{1,2})?$', v.strip()))
        if icd_matches > len(vals) * 0.3:
            has_icd = True

        # OPS codes
        ops_matches = sum(1 for v in vals if re.match(r'^\d-\d{2,3}', v.strip()))
        if ops_matches > len(vals) * 0.3:
            has_ops = True

        # ATC codes
        atc_matches = sum(1 for v in vals if re.match(r'^[A-Z]\d{2}[A-Z]{2}\d{2}$', v.strip()))
        if atc_matches > len(vals) * 0.3:
            has_atc = True

        # UUID
        uuid_matches = sum(1 for v in vals if re.match(
            r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$',
            v.strip(), re.IGNORECASE))
        if uuid_matches > len(vals) * 0.3:
            has_uuid = True

        # Nursing text (long strings with keywords)
        long_text = sum(1 for v in vals if len(v) > 100 and any(
            kw in v for kw in ['Interventions:', 'Evaluation:', 'Spätdienst:',
                                'Frühdienst:', 'Nachtdienst:', 'Mobiliz']))
        if long_text > len(vals) * 0.3:
            has_nursing_text = True

        # Shift values
        shift_vals = {'early shift', 'late shift', 'night shift'}
        shift_matches = sum(1 for v in vals if v.strip().lower() in shift_vals)
        if shift_matches > len(vals) * 0.5:
            has_shift = True

        # Record type ORDER/ADMIN
        rt_vals = {'order', 'admin'}
        rt_matches = sum(1 for v in vals if v.strip().lower() in rt_vals)
        if rt_matches > len(vals) * 0.5:
            has_record_type = True

        # Lab flags (H/L/empty)
        flag_matches = sum(1 for v in vals if v.strip().upper() in ('H', 'L', ''))
        if flag_matches == len(vals) and len(vals) >= 3:
            flag_cols += 1

        # Reference range detection: constant numeric column
        try:
            nums = [float(v.strip()) for v in vals if v.strip()]
            if len(nums) >= 3 and len(set(round(n, 2) for n in nums)) == 1:
                ref_pair_cols += 1
        except (ValueError, TypeError):
            pass

        # Datetime columns
        from .normalizer import normalize_date
        date_matches = sum(1 for v in vals[:5] if normalize_date(v.strip()))
        if date_matches >= 3:
            datetime_cols += 1

        # Accelerometer values (small floats around -2 to 12)
        try:
            nums = [float(v.strip()) for v in vals if v.strip()]
            if len(nums) >= 3:
                if all(-3 < n < 12 for n in nums) and any(n < 0 for n in nums):
                    has_accel = True
        except (ValueError, TypeError):
            pass

        # Pressure zones (floats 0-100, 4+ such columns)
        try:
            nums = [float(v.strip()) for v in vals if v.strip()]
            if len(nums) >= 3 and all(0 <= n <= 100 for n in nums):
                has_pressure_zones = True
        except (ValueError, TypeError):
            pass

    # Decision tree
    if has_nursing_text or (has_shift and ncols <= 8):
        return 'import_nursing_daily_reports_data'
    if has_icd or has_ops:
        return 'import_icd10_data'
    if has_atc or has_uuid or has_record_type:
        return 'import_medication_inpatient_data'
    if ref_pair_cols >= 4 or (flag_cols >= 4 and ref_pair_cols >= 2):
        return 'import_labs_data'
    if has_accel and has_pressure_zones and ncols > 10:
        return 'import_device_1hz_motion_data'
    if ncols <= 10 and datetime_cols >= 1 and not has_atc:
        # Small column count with timestamps - likely device motion
        return 'import_device_motion_data'

    return None


# ---------------------------------------------------------------------------
# Content-based column inference
# ---------------------------------------------------------------------------

# Lab analyte reference range signatures: (ref_low, ref_high) -> field prefix
LAB_REF_SIGNATURES = {
    (135.0, 145.0): 'sodium',
    (3.5, 5.1): 'potassium',
    (0.6, 1.3): 'creatinine',
    (90.0, 140.0): 'egfr',
    (70.0, 140.0): 'glucose',
    (12.0, 16.5): 'hemoglobin',
    (4.0, 11.0): 'wbc',
    (150.0, 450.0): 'platelets',
    (0.0, 5.0): 'crp',
    (0.0, 45.0): 'alt',
    (0.0, 40.0): 'ast',
    (0.1, 1.2): 'bilirubin',
    (3.5, 5.0): 'albumin',
    (0.9, 1.2): 'inr',
    (0.5, 2.2): 'lactate',
}

# Map lab prefix -> model field names (value, flag, ref_low, ref_high)
LAB_FIELD_MAP = {
    'sodium':     ('sodium_mmol_l',      'sodium_flag',      'sodium_ref_low',      'sodium_ref_high'),
    'potassium':  ('potassium_mmol_l',   'potassium_flag',   'potassium_ref_low',   'potassium_ref_high'),
    'creatinine': ('creatinine_mg_dl',   'creatinine_flag',  'creatinine_ref_low',  'creatinine_ref_high'),
    'egfr':       ('egfr_ml_min_1_73m2', 'egfr_flag',        'egfr_ref_low',        'egfr_ref_high'),
    'glucose':    ('glucose_mg_dl',      'glucose_flag',     'glucose_ref_low',     'glucose_ref_high'),
    'hemoglobin': ('hemoglobin_g_dl',    'hb_flag',          'hb_ref_low',          'hb_ref_high'),
    'wbc':        ('wbc_10e9_l',         'wbc_flag',         'wbc_ref_low',         'wbc_ref_high'),
    'platelets':  ('platelets_10e9_l',   'platelets_flag',   'plt_ref_low',         'plt_ref_high'),
    'crp':        ('crp_mg_l',           'crp_flag',         'crp_ref_low',         'crp_ref_high'),
    'alt':        ('alt_u_l',            'alt_flag',         'alt_ref_low',         'alt_ref_high'),
    'ast':        ('ast_u_l',            'ast_flag',         'ast_ref_low',         'ast_ref_high'),
    'bilirubin':  ('bilirubin_mg_dl',    'bilirubin_flag',   'bili_ref_low',        'bili_ref_high'),
    'albumin':    ('albumin_g_dl',       'albumin_flag',     'albumin_ref_low',     'albumin_ref_high'),
    'inr':        ('inr',                'inr_flag',         'inr_ref_low',         'inr_ref_high'),
    'lactate':    ('lactate_mmol_l',     'lactate_flag',     'lactate_ref_low',     'lactate_ref_high'),
}

# Ward names (known set)
KNOWN_WARDS = {
    'pneumologie', 'geriatrie', 'chirurgie', 'innere medizin',
    'pulmonology', 'geriatrics', 'surgery', 'internal medicine',
}


def infer_columns(df, table_name=None):
    """Infer column-to-model-field mapping from cell VALUES.

    Works with integer column names (no headers), generic col1/col2 names,
    or abbreviated headers. Completely content-driven.

    Args:
        df: pandas DataFrame (first ~20 rows recommended)
        table_name: optional table name hint (from detect_table)

    Returns:
        (mapping, confidences)
        mapping: {column_name_or_index: model_field_name}
        confidences: {column_name_or_index: float 0-1}
    """
    import re
    from .normalizer import normalize_date

    sample = df.head(20)
    mapping = {}
    confidences = {}

    if table_name is None:
        table_name = detect_table(list(df.columns), df=df)
    if table_name is None:
        return mapping, confidences

    # Build column profiles
    col_profiles = {}
    for col in sample.columns:
        vals = sample[col].dropna().astype(str).tolist()
        clean_vals = [v.strip() for v in vals if v.strip()]
        col_profiles[col] = _profile_column(clean_vals)

    if table_name == 'import_labs_data':
        mapping, confidences = _infer_labs_columns(sample, col_profiles)
    elif table_name == 'import_icd10_data':
        mapping, confidences = _infer_icd_columns(sample, col_profiles)
    elif table_name == 'import_medication_inpatient_data':
        mapping, confidences = _infer_medication_columns(sample, col_profiles)
    elif table_name == 'import_nursing_daily_reports_data':
        mapping, confidences = _infer_nursing_columns(sample, col_profiles)
    elif table_name == 'import_device_motion_data':
        mapping, confidences = _infer_device_columns(sample, col_profiles)
    elif table_name == 'import_device_1hz_motion_data':
        mapping, confidences = _infer_device_1hz_columns(sample, col_profiles)

    return mapping, confidences


def _profile_column(vals):
    """Build a profile dict for a list of string values."""
    import re
    from .normalizer import normalize_date

    profile = {
        'count': len(vals),
        'is_icd': False,
        'is_ops': False,
        'is_atc': False,
        'is_uuid': False,
        'is_date': False,
        'is_flag': False,
        'is_gender': False,
        'is_age': False,
        'is_patient_id': False,
        'is_case_id': False,
        'is_ward': False,
        'is_shift': False,
        'is_record_type': False,
        'is_nursing_text': False,
        'is_numeric': False,
        'is_constant_num': False,
        'constant_value': None,
        'is_integer': False,
        'is_binary': False,
        'num_range': None,
        'mean_len': 0,
        'is_order_id': False,
        'is_encounter_id': False,
        'is_device_id': False,
        'is_medication_name': False,
        'is_route': False,
        'is_dose_unit': False,
        'is_frequency': False,
        'is_order_status': False,
        'is_admin_status': False,
        'is_prescriber_role': False,
        'is_prn': False,
    }

    if not vals:
        return profile

    profile['mean_len'] = sum(len(v) for v in vals) / len(vals)

    # ICD-10
    icd_matches = sum(1 for v in vals if re.match(r'^[A-Z]\d{2}(\.\d{1,2})?$', v))
    if icd_matches > len(vals) * 0.3 and len(vals) >= 1:
        profile['is_icd'] = True

    # Multi-ICD (secondary codes with semicolons)
    multi_icd = sum(1 for v in vals if ';' in v and re.search(r'[A-Z]\d{2}', v))

    # OPS codes
    ops_matches = sum(1 for v in vals if re.match(r'^\d-\d{2,3}', v))
    if ops_matches > len(vals) * 0.3 and len(vals) >= 1:
        profile['is_ops'] = True

    # Multi-OPS
    multi_ops = sum(1 for v in vals if ';' in v and re.search(r'\d-\d{2,3}', v))

    # ATC codes
    atc_matches = sum(1 for v in vals if re.match(r'^[A-Z]\d{2}[A-Z]{2}\d{2}$', v))
    if atc_matches > len(vals) * 0.3:
        profile['is_atc'] = True

    # UUID
    uuid_matches = sum(1 for v in vals if re.match(
        r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$', v, re.I))
    if uuid_matches > len(vals) * 0.3:
        profile['is_uuid'] = True

    # Date/datetime
    date_matches = sum(1 for v in vals if normalize_date(v))
    if date_matches > len(vals) * 0.5:
        profile['is_date'] = True

    # Lab flags (H/L/empty - but in non-null vals it's H or L)
    flag_vals = {v.upper() for v in vals}
    if flag_vals and flag_vals <= {'H', 'L', ''}:
        profile['is_flag'] = True

    # Gender
    gender_vals = {v.upper() for v in vals}
    if gender_vals and gender_vals <= {'M', 'F', 'D'}:
        profile['is_gender'] = True

    # Patient ID patterns
    pid_matches = sum(1 for v in vals if re.match(
        r'^(PAT[-_]?\d+|PA[-_]?\d+|ID[-_]?\d+|pt[-_]\d+|\d{4,})$', v, re.I))
    if pid_matches > len(vals) * 0.5:
        profile['is_patient_id'] = True

    # Case ID patterns
    cid_matches = sum(1 for v in vals if re.match(
        r'^(CASE[-_]?\d+|C[-_]\d+|ENC[-_]\d+|PATCASE\d+)$', v, re.I))
    if cid_matches > len(vals) * 0.5:
        profile['is_case_id'] = True

    # Ward names
    ward_matches = sum(1 for v in vals if v.lower() in KNOWN_WARDS)
    if ward_matches > len(vals) * 0.3:
        profile['is_ward'] = True

    # Shift
    shift_vals_set = {'early shift', 'late shift', 'night shift'}
    shift_matches = sum(1 for v in vals if v.lower() in shift_vals_set)
    if shift_matches > len(vals) * 0.5:
        profile['is_shift'] = True

    # Record type
    rt_vals = {'order', 'admin'}
    rt_matches = sum(1 for v in vals if v.lower() in rt_vals)
    if rt_matches > len(vals) * 0.5:
        profile['is_record_type'] = True

    # Nursing text
    nursing_kw = ['Interventions:', 'Evaluation:', 'Spätdienst:', 'Frühdienst:',
                   'Nachtdienst:', 'Mobiliz', 'Pain score', 'Vital signs']
    long_text = sum(1 for v in vals if len(v) > 80 and any(kw in v for kw in nursing_kw))
    if long_text > len(vals) * 0.3:
        profile['is_nursing_text'] = True

    # Numeric analysis
    try:
        nums = [float(v) for v in vals if v.replace('.', '', 1).replace('-', '', 1).isdigit() or
                (v.replace('.', '', 1).lstrip('-').isdigit())]
        if len(nums) > len(vals) * 0.5:
            profile['is_numeric'] = True
            profile['num_range'] = (min(nums), max(nums))
            if len(set(round(n, 2) for n in nums)) == 1 and len(nums) >= 3:
                profile['is_constant_num'] = True
                profile['constant_value'] = round(nums[0], 2)
            if all(n == int(n) for n in nums):
                profile['is_integer'] = True
            if set(int(n) for n in nums) <= {0, 1}:
                profile['is_binary'] = True
    except (ValueError, TypeError):
        pass

    # Age (integers 0-120)
    if profile['is_integer'] and profile['num_range']:
        lo, hi = profile['num_range']
        if 0 <= lo and hi <= 120 and hi > 10:
            profile['is_age'] = True

    # Order ID (ORD-ENC-XXXX-XX pattern)
    oid_matches = sum(1 for v in vals if re.match(r'^ORD-', v, re.I))
    if oid_matches > len(vals) * 0.3:
        profile['is_order_id'] = True

    # Encounter ID (ENC-XXXX)
    enc_matches = sum(1 for v in vals if re.match(r'^ENC-\d+$', v, re.I))
    if enc_matches > len(vals) * 0.3:
        profile['is_encounter_id'] = True

    # Device ID (MAT-XXXX)
    dev_matches = sum(1 for v in vals if re.match(r'^MAT-\d+$', v, re.I))
    if dev_matches > len(vals) * 0.3:
        profile['is_device_id'] = True

    # Route (PO, SC, IV, IM, etc.)
    route_vals = {'po', 'sc', 'iv', 'im', 'inhaled', 'topical', 'rectal', 'sl'}
    route_matches = sum(1 for v in vals if v.lower() in route_vals)
    if route_matches > len(vals) * 0.3:
        profile['is_route'] = True

    # Dose unit (mg, IE, ml, etc.)
    unit_vals = {'mg', 'ie', 'ml', 'g', 'mcg', 'µg', 'units', 'puffs', 'drops'}
    unit_matches = sum(1 for v in vals if v.lower() in unit_vals)
    if unit_matches > len(vals) * 0.3:
        profile['is_dose_unit'] = True

    # Frequency patterns
    freq_matches = sum(1 for v in vals if re.search(r'\d+x\s*täglich|bei\s*bedarf|PRN', v, re.I))
    if freq_matches > len(vals) * 0.3:
        profile['is_frequency'] = True

    # Order status
    status_vals = {'active', 'stopped', 'completed', 'cancelled', 'suspended'}
    status_matches = sum(1 for v in vals if v.lower() in status_vals)
    if status_matches > len(vals) * 0.3:
        profile['is_order_status'] = True

    # Admin status
    admin_status_vals = {'given', 'missed', 'refused', 'held', 'self-administered'}
    admin_matches = sum(1 for v in vals if v.lower() in admin_status_vals)
    if admin_matches > len(vals) * 0.3:
        profile['is_admin_status'] = True

    # Prescriber role
    role_vals = {'oberarzt', 'facharzt', 'assistenzarzt', 'attending', 'resident'}
    role_matches = sum(1 for v in vals if v.lower() in role_vals)
    if role_matches > len(vals) * 0.3:
        profile['is_prescriber_role'] = True

    # PRN (0/1 with context)
    if profile['is_binary']:
        profile['is_prn'] = True  # Candidate, needs context

    # Medication name (mixed text, not too long, no keywords from nursing)
    if profile['mean_len'] > 3 and profile['mean_len'] < 40 and not profile['is_nursing_text']:
        name_like = sum(1 for v in vals if re.match(r'^[A-Za-zäöü]', v) and not v.isdigit())
        if name_like > len(vals) * 0.7 and not profile['is_ward'] and not profile['is_shift']:
            profile['is_medication_name'] = True

    return profile


def _infer_labs_columns(sample, col_profiles):
    """Infer column mapping for labs data using reference ranges as anchors."""
    mapping = {}
    confidences = {}
    cols = list(sample.columns)

    # Step 1: Find constant-value numeric columns (reference ranges)
    # Build map: column_index -> constant_value
    const_cols = {}
    for i, col in enumerate(cols):
        p = col_profiles[col]
        if p['is_constant_num'] and p['constant_value'] is not None:
            const_cols[i] = p['constant_value']

    # Step 2: Pair ref_low/ref_high by finding adjacent constant columns
    # that match known lab signatures.
    # Strategy: prefer strictly adjacent pairs first, then widen.
    used_cols = set()
    lab_groups = {}  # analyte -> {'ref_low_idx': i, 'ref_high_idx': j}
    used_const = set()  # track constant column indices already paired

    const_indices = sorted(const_cols.keys())

    # Pass 1: strictly adjacent constant column pairs (idx, idx+1 in const list)
    for ii in range(len(const_indices) - 1):
        idx_a = const_indices[ii]
        idx_b = const_indices[ii + 1]
        if idx_a in used_const or idx_b in used_const:
            continue
        # Only pair if they're actually adjacent in the DataFrame (gap <= 2)
        if idx_b - idx_a > 2:
            continue
        val_a, val_b = const_cols[idx_a], const_cols[idx_b]
        pair = (min(val_a, val_b), max(val_a, val_b))
        if pair in LAB_REF_SIGNATURES:
            analyte = LAB_REF_SIGNATURES[pair]
            if analyte not in lab_groups:
                if val_a <= val_b:
                    lab_groups[analyte] = {'ref_low_idx': idx_a, 'ref_high_idx': idx_b}
                else:
                    lab_groups[analyte] = {'ref_low_idx': idx_b, 'ref_high_idx': idx_a}
                used_const.add(idx_a)
                used_const.add(idx_b)

    # Pass 2: wider gaps for any remaining unmatched constant columns
    for ii in range(len(const_indices)):
        if const_indices[ii] in used_const:
            continue
        for jj in range(ii + 1, len(const_indices)):
            if const_indices[jj] in used_const:
                continue
            idx_a, idx_b = const_indices[ii], const_indices[jj]
            if idx_b - idx_a > 4:
                break
            val_a, val_b = const_cols[idx_a], const_cols[idx_b]
            pair = (min(val_a, val_b), max(val_a, val_b))
            if pair in LAB_REF_SIGNATURES:
                analyte = LAB_REF_SIGNATURES[pair]
                if analyte not in lab_groups:
                    if val_a <= val_b:
                        lab_groups[analyte] = {'ref_low_idx': idx_a, 'ref_high_idx': idx_b}
                    else:
                        lab_groups[analyte] = {'ref_low_idx': idx_b, 'ref_high_idx': idx_a}
                    used_const.add(idx_a)
                    used_const.add(idx_b)
                    break

    # Step 3: For each found lab analyte, identify value and flag columns
    for analyte, group in lab_groups.items():
        ref_low_idx = group['ref_low_idx']
        ref_high_idx = group['ref_high_idx']
        fields = LAB_FIELD_MAP[analyte]
        val_field, flag_field, ref_low_field, ref_high_field = fields

        # Map ref columns
        mapping[cols[ref_low_idx]] = ref_low_field
        confidences[cols[ref_low_idx]] = 0.9
        mapping[cols[ref_high_idx]] = ref_high_field
        confidences[cols[ref_high_idx]] = 0.9
        used_cols.add(ref_low_idx)
        used_cols.add(ref_high_idx)

        # Look for flag and value in the 2 columns before ref_low
        # Pattern is typically: value, flag, ref_low, ref_high
        candidates = []
        for offset in range(1, 4):
            check_idx = ref_low_idx - offset
            if check_idx >= 0 and check_idx not in used_cols:
                candidates.append(check_idx)

        flag_idx = None
        val_idx = None

        for cidx in candidates:
            p = col_profiles[cols[cidx]]
            if p['is_flag']:
                flag_idx = cidx
            elif p['is_numeric'] and not p['is_constant_num']:
                if val_idx is None:
                    val_idx = cidx

        if flag_idx is not None:
            mapping[cols[flag_idx]] = flag_field
            confidences[cols[flag_idx]] = 0.9
            used_cols.add(flag_idx)
        if val_idx is not None:
            mapping[cols[val_idx]] = val_field
            confidences[cols[val_idx]] = 0.9
            used_cols.add(val_idx)

    # Step 4: Map remaining non-lab columns (case_id, patient_id, datetime, gender, age)
    for i, col in enumerate(cols):
        if i in used_cols:
            continue
        p = col_profiles[col]
        if p['is_case_id'] and 'case_id' not in mapping.values():
            mapping[col] = 'case_id'
            confidences[col] = 0.9
            used_cols.add(i)
        elif p['is_patient_id'] and 'patient_id' not in mapping.values():
            mapping[col] = 'patient_id'
            confidences[col] = 0.9
            used_cols.add(i)
        elif p['is_date'] and 'specimen_datetime' not in mapping.values():
            mapping[col] = 'specimen_datetime'
            confidences[col] = 0.9
            used_cols.add(i)
        elif p['is_gender'] and 'gender' not in mapping.values():
            mapping[col] = 'gender'
            confidences[col] = 0.9
            used_cols.add(i)
        elif p['is_age'] and 'age' not in mapping.values():
            mapping[col] = 'age'
            confidences[col] = 0.7
            used_cols.add(i)

    return mapping, confidences


def _infer_icd_columns(sample, col_profiles):
    """Infer column mapping for ICD/OPS data."""
    mapping = {}
    confidences = {}
    cols = list(sample.columns)
    used = set()

    # Prioritized matching
    for i, col in enumerate(cols):
        p = col_profiles[col]

        if p['is_icd'] and 'primary_icd10_code' not in mapping.values():
            mapping[col] = 'primary_icd10_code'
            confidences[col] = 0.9
            used.add(i)
        elif p['is_ops'] and 'ops_codes' not in mapping.values():
            mapping[col] = 'ops_codes'
            confidences[col] = 0.9
            used.add(i)

    # Second pass for other fields
    # Find ICD descriptions (text after ICD column), OPS descriptions, etc.
    icd_idx = None
    ops_idx = None
    for i, col in enumerate(cols):
        if mapping.get(col) == 'primary_icd10_code':
            icd_idx = i
        elif mapping.get(col) == 'ops_codes':
            ops_idx = i

    for i, col in enumerate(cols):
        if i in used:
            continue
        p = col_profiles[col]

        if p['is_case_id'] and 'case_id' not in mapping.values():
            mapping[col] = 'case_id'
            confidences[col] = 0.9
            used.add(i)
        elif p['is_patient_id'] and 'patient_id' not in mapping.values():
            mapping[col] = 'patient_id'
            confidences[col] = 0.9
            used.add(i)
        elif p['is_ward'] and 'ward' not in mapping.values():
            mapping[col] = 'ward'
            confidences[col] = 0.9
            used.add(i)
        elif p['is_date'] and 'admission_date' not in mapping.values():
            mapping[col] = 'admission_date'
            confidences[col] = 0.7
            used.add(i)
        elif p['is_date'] and 'discharge_date' not in mapping.values():
            mapping[col] = 'discharge_date'
            confidences[col] = 0.7
            used.add(i)
        elif p['is_integer'] and p['num_range'] and 'length_of_stay_days' not in mapping.values():
            lo, hi = p['num_range']
            if 0 <= lo and hi <= 365:
                mapping[col] = 'length_of_stay_days'
                confidences[col] = 0.7
                used.add(i)

    # Description columns: text that follows ICD or OPS columns
    for i, col in enumerate(cols):
        if i in used:
            continue
        p = col_profiles[col]
        vals = sample[col].dropna().astype(str).tolist()
        if not vals:
            continue

        # ICD-like multi-code columns (secondary codes with semicolons)
        import re
        multi_icd = sum(1 for v in vals if ';' in v and re.search(r'[A-Z]\d{2}', v))
        if multi_icd > len(vals) * 0.2 and 'secondary_icd10_codes' not in mapping.values():
            mapping[col] = 'secondary_icd10_codes'
            confidences[col] = 0.8
            used.add(i)
            continue

        multi_ops = sum(1 for v in vals if ';' in v and re.search(r'\d-\d{2,3}', v))
        if multi_ops > len(vals) * 0.2 and 'ops_codes' not in mapping.values():
            mapping[col] = 'ops_codes'
            confidences[col] = 0.8
            used.add(i)
            continue

        # Text descriptions next to ICD/OPS columns
        if p['mean_len'] > 10 and not p['is_numeric'] and not p['is_date']:
            if icd_idx is not None and i == icd_idx + 1 and 'primary_icd10_description_en' not in mapping.values():
                mapping[col] = 'primary_icd10_description_en'
                confidences[col] = 0.7
                used.add(i)
            elif ops_idx is not None and i == ops_idx + 1 and 'ops_descriptions_en' not in mapping.values():
                mapping[col] = 'ops_descriptions_en'
                confidences[col] = 0.7
                used.add(i)
            elif 'secondary_icd10_descriptions_en' not in mapping.values():
                # Check if it has semicolons (multi-description)
                semi = sum(1 for v in vals if ';' in v)
                if semi > len(vals) * 0.1:
                    mapping[col] = 'secondary_icd10_descriptions_en'
                    confidences[col] = 0.6
                    used.add(i)
                elif 'primary_icd10_description_en' not in mapping.values():
                    mapping[col] = 'primary_icd10_description_en'
                    confidences[col] = 0.5
                    used.add(i)

    return mapping, confidences


def _infer_medication_columns(sample, col_profiles):
    """Infer column mapping for medication data."""
    mapping = {}
    confidences = {}
    cols = list(sample.columns)
    used = set()

    # First pass: high-confidence unique patterns
    for i, col in enumerate(cols):
        p = col_profiles[col]

        if p['is_record_type'] and 'record_type' not in mapping.values():
            mapping[col] = 'record_type'
            confidences[col] = 0.9
            used.add(i)
        elif p['is_atc'] and 'medication_code_atc' not in mapping.values():
            mapping[col] = 'medication_code_atc'
            confidences[col] = 0.9
            used.add(i)
        elif p['is_uuid'] and 'order_uuid' not in mapping.values():
            mapping[col] = 'order_uuid'
            confidences[col] = 0.9
            used.add(i)
        elif p['is_order_id'] and 'order_id' not in mapping.values():
            mapping[col] = 'order_id'
            confidences[col] = 0.9
            used.add(i)
        elif p['is_patient_id'] and 'patient_id' not in mapping.values():
            mapping[col] = 'patient_id'
            confidences[col] = 0.9
            used.add(i)
        elif p['is_encounter_id'] and 'encounter_id' not in mapping.values():
            mapping[col] = 'encounter_id'
            confidences[col] = 0.9
            used.add(i)
        elif p['is_ward'] and 'ward' not in mapping.values():
            mapping[col] = 'ward'
            confidences[col] = 0.9
            used.add(i)
        elif p['is_route'] and 'route' not in mapping.values():
            mapping[col] = 'route'
            confidences[col] = 0.9
            used.add(i)
        elif p['is_dose_unit'] and 'dose_unit' not in mapping.values():
            mapping[col] = 'dose_unit'
            confidences[col] = 0.9
            used.add(i)
        elif p['is_frequency'] and 'frequency' not in mapping.values():
            mapping[col] = 'frequency'
            confidences[col] = 0.9
            used.add(i)
        elif p['is_order_status'] and 'order_status' not in mapping.values():
            mapping[col] = 'order_status'
            confidences[col] = 0.9
            used.add(i)
        elif p['is_prescriber_role'] and 'prescriber_role' not in mapping.values():
            mapping[col] = 'prescriber_role'
            confidences[col] = 0.9
            used.add(i)

    # Second pass: medication name (text column right after ATC code)
    atc_idx = None
    for i, col in enumerate(cols):
        if mapping.get(col) == 'medication_code_atc':
            atc_idx = i
            break

    for i, col in enumerate(cols):
        if i in used:
            continue
        p = col_profiles[col]

        if atc_idx is not None and i == atc_idx + 1 and 'medication_name' not in mapping.values():
            if p['is_medication_name'] or (p['mean_len'] > 3 and not p['is_numeric']):
                mapping[col] = 'medication_name'
                confidences[col] = 0.8
                used.add(i)
                continue

    # Third pass: datetime columns, dose, binary fields
    date_fields = ['order_start_datetime', 'order_stop_datetime',
                   'admission_datetime', 'discharge_datetime',
                   'administration_datetime']
    date_assigned = 0

    for i, col in enumerate(cols):
        if i in used:
            continue
        p = col_profiles[col]

        if p['is_date']:
            # Try to assign datetime fields in order found
            remaining_dates = [f for f in date_fields if f not in mapping.values()]
            if remaining_dates:
                mapping[col] = remaining_dates[0]
                confidences[col] = 0.6
                used.add(i)
                date_assigned += 1
        elif p['is_admin_status'] and 'administration_status' not in mapping.values():
            mapping[col] = 'administration_status'
            confidences[col] = 0.8
            used.add(i)
        elif p['is_numeric'] and not p['is_constant_num'] and not p['is_binary']:
            if 'dose' not in mapping.values():
                mapping[col] = 'dose'
                confidences[col] = 0.6
                used.add(i)
            elif 'administered_dose' not in mapping.values():
                mapping[col] = 'administered_dose'
                confidences[col] = 0.5
                used.add(i)
        elif p['is_binary'] and 'is_prn_0_1' not in mapping.values():
            mapping[col] = 'is_prn_0_1'
            confidences[col] = 0.6
            used.add(i)

    # Remaining text columns: indication, note, etc.
    for i, col in enumerate(cols):
        if i in used:
            continue
        p = col_profiles[col]
        if p['mean_len'] > 5 and not p['is_numeric'] and not p['is_date']:
            vals = sample[col].dropna().astype(str).tolist()
            if 'indication' not in mapping.values():
                mapping[col] = 'indication'
                confidences[col] = 0.5
                used.add(i)
            elif 'note' not in mapping.values():
                mapping[col] = 'note'
                confidences[col] = 0.5
                used.add(i)

    return mapping, confidences


def _infer_nursing_columns(sample, col_profiles):
    """Infer column mapping for nursing daily reports."""
    mapping = {}
    confidences = {}
    cols = list(sample.columns)
    used = set()

    for i, col in enumerate(cols):
        p = col_profiles[col]

        if p['is_nursing_text'] and 'nursing_note_free_text' not in mapping.values():
            mapping[col] = 'nursing_note_free_text'
            confidences[col] = 0.9
            used.add(i)
        elif p['is_shift'] and 'shift' not in mapping.values():
            mapping[col] = 'shift'
            confidences[col] = 0.9
            used.add(i)
        elif p['is_ward'] and 'ward' not in mapping.values():
            mapping[col] = 'ward'
            confidences[col] = 0.9
            used.add(i)
        elif p['is_case_id'] and 'case_id' not in mapping.values():
            mapping[col] = 'case_id'
            confidences[col] = 0.9
            used.add(i)
        elif p['is_patient_id'] and 'patient_id' not in mapping.values():
            mapping[col] = 'patient_id'
            confidences[col] = 0.9
            used.add(i)
        elif p['is_date'] and 'report_date' not in mapping.values():
            mapping[col] = 'report_date'
            confidences[col] = 0.9
            used.add(i)

    return mapping, confidences


def _infer_device_columns(sample, col_profiles):
    """Infer column mapping for hourly device motion data."""
    mapping = {}
    confidences = {}
    cols = list(sample.columns)
    used = set()

    for i, col in enumerate(cols):
        p = col_profiles[col]

        if p['is_patient_id'] and 'patient_id' not in mapping.values():
            mapping[col] = 'patient_id'
            confidences[col] = 0.9
            used.add(i)
        elif p['is_date'] and 'timestamp' not in mapping.values():
            mapping[col] = 'timestamp'
            confidences[col] = 0.9
            used.add(i)

    # Now map numeric columns by their value ranges
    # movement_index: 0-100 float, micro_movements: small int count,
    # bed_exit/fall: binary, impact_magnitude: 0-10ish, post_fall_immobility: 0-60+
    numeric_cols = [(i, col) for i, col in enumerate(cols)
                    if i not in used and col_profiles[col]['is_numeric']]

    for i, col in numeric_cols:
        p = col_profiles[col]
        if p['is_binary']:
            if 'bed_exit_detected_0_1' not in mapping.values():
                # First binary -> bed_exit, second -> fall
                mapping[col] = 'bed_exit_detected_0_1'
                confidences[col] = 0.6
                used.add(i)
            elif 'fall_event_0_1' not in mapping.values():
                mapping[col] = 'fall_event_0_1'
                confidences[col] = 0.6
                used.add(i)
        elif p['num_range']:
            lo, hi = p['num_range']
            if hi <= 100 and lo >= 0 and not p['is_integer'] and 'movement_index_0_100' not in mapping.values():
                mapping[col] = 'movement_index_0_100'
                confidences[col] = 0.7
                used.add(i)
            elif p['is_integer'] and hi < 100 and 'micro_movements_count' not in mapping.values():
                mapping[col] = 'micro_movements_count'
                confidences[col] = 0.7
                used.add(i)
            elif not p['is_binary'] and 'impact_magnitude_g' not in mapping.values():
                mapping[col] = 'impact_magnitude_g'
                confidences[col] = 0.5
                used.add(i)
            elif 'post_fall_immobility_minutes' not in mapping.values():
                mapping[col] = 'post_fall_immobility_minutes'
                confidences[col] = 0.5
                used.add(i)

    return mapping, confidences


def _infer_device_1hz_columns(sample, col_profiles):
    """Infer column mapping for raw 1Hz device data."""
    mapping = {}
    confidences = {}
    cols = list(sample.columns)
    used = set()

    # First pass: unique identifiers
    for i, col in enumerate(cols):
        p = col_profiles[col]

        if p['is_patient_id'] and 'patient_id' not in mapping.values():
            mapping[col] = 'patient_id'
            confidences[col] = 0.9
            used.add(i)
        elif p['is_device_id'] and 'device_id' not in mapping.values():
            mapping[col] = 'device_id'
            confidences[col] = 0.9
            used.add(i)
        elif p['is_date'] and 'timestamp' not in mapping.values():
            mapping[col] = 'timestamp'
            confidences[col] = 0.9
            used.add(i)
        elif p['is_uuid'] and 'event_id' not in mapping.values():
            mapping[col] = 'event_id'
            confidences[col] = 0.9
            used.add(i)

    # Second pass: numeric columns by value characteristics
    # Accel values: small floats (-2 to 12), magnitude ~1.0
    # Pressure zones: 0-100 floats, 4 of them
    # Movement score: 0-100 float
    # Binary: bed_occupied, bed_exit, bed_return, fall
    numeric_cols = [(i, col) for i, col in enumerate(cols)
                    if i not in used and col_profiles[col]['is_numeric']]

    accel_candidates = []
    pressure_candidates = []
    binary_candidates = []
    score_candidates = []

    for i, col in numeric_cols:
        p = col_profiles[col]
        if p['is_binary']:
            binary_candidates.append((i, col))
        elif p['num_range']:
            lo, hi = p['num_range']
            if lo < 0 or (0 <= lo < 1 and hi < 12):
                accel_candidates.append((i, col))
            elif 0 <= lo <= 100 and 0 <= hi <= 100 and not p['is_integer']:
                if hi > 1.5:  # not accel magnitude
                    pressure_candidates.append((i, col))
                else:
                    accel_candidates.append((i, col))
            elif not p['is_integer']:
                score_candidates.append((i, col))

    # Assign accel fields
    accel_fields = ['accel_x_m_s2', 'accel_y_m_s2', 'accel_z_m_s2', 'accel_magnitude_g']
    for idx, (i, col) in enumerate(accel_candidates[:len(accel_fields)]):
        mapping[col] = accel_fields[idx]
        confidences[col] = 0.7
        used.add(i)

    # Assign pressure zones
    pz_fields = ['pressure_zone1_0_100', 'pressure_zone2_0_100',
                 'pressure_zone3_0_100', 'pressure_zone4_0_100']
    for idx, (i, col) in enumerate(pressure_candidates[:len(pz_fields)]):
        mapping[col] = pz_fields[idx]
        confidences[col] = 0.7
        used.add(i)

    # Assign binary fields
    binary_fields = ['bed_occupied_0_1', 'bed_exit_event_0_1',
                     'bed_return_event_0_1', 'fall_event_0_1']
    for idx, (i, col) in enumerate(binary_candidates[:len(binary_fields)]):
        mapping[col] = binary_fields[idx]
        confidences[col] = 0.6
        used.add(i)

    # Movement score
    if score_candidates and 'movement_score_0_100' not in mapping.values():
        i, col = score_candidates[0]
        mapping[col] = 'movement_score_0_100'
        confidences[col] = 0.7
        used.add(i)

    # Impact magnitude (remaining numeric that isn't assigned)
    for i, col in numeric_cols:
        if i not in used and 'impact_magnitude_g' not in mapping.values():
            mapping[col] = 'impact_magnitude_g'
            confidences[col] = 0.5
            used.add(i)
            break

    return mapping, confidences


def has_real_headers(df):
    """Check if a DataFrame's column names are real headers vs data values.

    Returns True if headers look like field names, False if they look like data
    (numbers, dates, ICD codes, etc.).
    """
    import re
    from .normalizer import normalize_date

    cols = [str(c) for c in df.columns]

    # If all columns are integers (0, 1, 2...), no real headers
    if all(str(c).isdigit() for c in cols):
        return False

    # If columns are col1, col2, ... -> generic headers (technically headers but useless)
    if all(re.match(r'^col\d+$', c, re.I) for c in cols):
        return True  # Has headers, just generic ones

    # Check if any column name looks like data
    data_like = 0
    for c in cols:
        if re.match(r'^\d{4}-\d{2}-\d{2}', c):  # Date
            data_like += 1
        elif re.match(r'^[A-Z]\d{2}\.\d', c):  # ICD code
            data_like += 1
        elif re.match(r'^\d-\d{2,3}', c):  # OPS code
            data_like += 1
        elif re.match(r'^(CASE|PAT|ENC|ORD)-', c, re.I):  # IDs
            data_like += 1
        elif re.match(r'^\d+\.\d+$', c):  # Floating point
            data_like += 1
        elif re.match(r'^\d{4,}$', c):  # Long number
            data_like += 1

    return data_like < len(cols) * 0.3
