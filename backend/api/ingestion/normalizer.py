"""Value normalization: dates, IDs, gender, nulls, special chars, flags."""
import re

import pandas as pd

NULL_STRINGS = frozenset({
    '', 'nan', 'none', 'null', 'missing', 'unknown', 'unknow',
    'n/a', 'na', '-', '--', '?', ' ',
})

GENDER_MAP = {
    'm': 'M', 'male': 'M', 'männlich': 'M', 'maennlich': 'M',
    'f': 'F', 'female': 'F', 'weiblich': 'F',
    'd': 'D', 'diverse': 'D', 'divers': 'D',
}

FLAG_NORMALIZE = {'HH': 'H', 'LL': 'L'}
VALID_FLAGS = {'H', 'L', 'N', 'A', ''}

MONTH_MAP = {
    'jan': '01', 'feb': '02', 'mar': '03', 'apr': '04',
    'may': '05', 'jun': '06', 'jul': '07', 'aug': '08',
    'sep': '09', 'oct': '10', 'nov': '11', 'dec': '12',
}

SPECIAL_CHARS_RE = re.compile(r'[$^@#ß%&*üöä]+$')


def is_null(v):
    """Check if a value should be treated as NULL."""
    if v is None or (isinstance(v, float) and pd.isna(v)):
        return True
    return str(v).strip().lower() in NULL_STRINGS


def strip_special(v):
    """Remove trailing special characters from a value string."""
    if is_null(v):
        return None
    s = str(v).strip()
    s = SPECIAL_CHARS_RE.sub('', s).strip()
    if s.lower() in NULL_STRINGS:
        return None
    return s


def parse_id(v):
    """Parse a case_id or patient_id to integer.

    Handles: CASE-0135, CASE-0135-01, PAT-0056, patientnr0095, PID-27, 0135, 135
    Returns int or None.
    """
    if is_null(v):
        return None
    s = strip_special(str(v))
    if s is None:
        return None
    # Strip common prefixes (iteratively for compound prefixes like PATCASE)
    prev = None
    while prev != s:
        prev = s
        s = re.sub(r'^(?:patcase|case|pat(?:ient)?(?:nr|_id)?|pid|enc|id|pa|c)[-_]?',
                   '', s, count=1, flags=re.IGNORECASE).strip()
    # Take only the first number group (strips -01 suffix)
    m = re.match(r'^0*(\d+)', s)
    if m:
        try:
            return int(m.group(1))
        except (ValueError, TypeError):
            return None
    return None


def normalize_date(v):
    """Normalize a date/datetime string to ISO format (YYYY-MM-DD HH:MM:SS).

    Handles: DD.MM.YYYY, DD-Mon-YYYY, YYYY-Mon-DD, Mon DD YYYY, YYYYMMDD,
    DD_MM_YYYY, YYYY/MM/DD, DD/MM/YYYY, ISO, and many more.
    Returns normalized string or None.
    """
    if is_null(v):
        return None
    s = strip_special(str(v))
    if s is None:
        return None

    # Already ISO (YYYY-MM-DD or YYYY-MM-DDTHH:MM:SS)
    m = re.match(r'^(\d{4})-(\d{1,2})-(\d{1,2})(?:[T ](\d{1,2}:\d{2}(?::\d{2})?))?$', s)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if _valid_date(y, mo, d):
            time_part = m.group(4) or '00:00:00'
            if len(time_part) == 5:
                time_part += ':00'
            return f'{y:04d}-{mo:02d}-{d:02d} {time_part}'

    # DD.MM.YYYY [HH:MM[:SS]]
    m = re.match(r'^(\d{1,2})\.(\d{1,2})\.(\d{4})(?:\s+(\d{1,2}:\d{2}(?::\d{2})?))?$', s)
    if m:
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if _valid_date(y, mo, d):
            time_part = m.group(4) or '00:00:00'
            if len(time_part) == 5:
                time_part += ':00'
            return f'{y:04d}-{mo:02d}-{d:02d} {time_part}'

    # DD-Mon-YYYY or DD-Mon-YY (e.g., 08-Jul-2025)
    m = re.match(r'^(\d{1,2})-([A-Za-z]{3})-(\d{2,4})$', s)
    if m:
        d, mon_str, y_str = int(m.group(1)), m.group(2).lower()[:3], m.group(3)
        mo = MONTH_MAP.get(mon_str)
        if mo:
            y = int(y_str)
            if y < 100:
                y += 2000
            mo = int(mo)
            if _valid_date(y, mo, d):
                return f'{y:04d}-{mo:02d}-{d:02d} 00:00:00'

    # Mon DD YYYY (e.g., Oct 20 2025, Nov 21 2025)
    m = re.match(r'^([A-Za-z]{3})\s+(\d{1,2})\s+(\d{4})$', s)
    if m:
        mon_str, d, y = m.group(1).lower()[:3], int(m.group(2)), int(m.group(3))
        mo = MONTH_MAP.get(mon_str)
        if mo:
            mo = int(mo)
            if _valid_date(y, mo, d):
                return f'{y:04d}-{mo:02d}-{d:02d} 00:00:00'

    # YYYY-Mon-DD (e.g., 2026-Feb-02, 2026-Jan-31)
    m = re.match(r'^(\d{4})-([A-Za-z]{3})-(\d{1,2})$', s)
    if m:
        y, mon_str, d = int(m.group(1)), m.group(2).lower()[:3], int(m.group(3))
        mo = MONTH_MAP.get(mon_str)
        if mo:
            mo = int(mo)
            if _valid_date(y, mo, d):
                return f'{y:04d}-{mo:02d}-{d:02d} 00:00:00'

    # YYYYMMDD
    m = re.match(r'^(\d{4})(\d{2})(\d{2})$', s)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if _valid_date(y, mo, d):
            return f'{y:04d}-{mo:02d}-{d:02d} 00:00:00'

    # DD_MM_YYYY or DD/MM/YYYY
    m = re.match(r'^(\d{1,2})[/_](\d{1,2})[/_](\d{4})$', s)
    if m:
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if _valid_date(y, mo, d):
            return f'{y:04d}-{mo:02d}-{d:02d} 00:00:00'

    # YYYY/MM/DD
    m = re.match(r'^(\d{4})/(\d{1,2})/(\d{1,2})$', s)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if _valid_date(y, mo, d):
            return f'{y:04d}-{mo:02d}-{d:02d} 00:00:00'

    # MM/DD/YYYY (ambiguous but try if month ≤ 12)
    m = re.match(r'^(\d{2})/(\d{2})/(\d{4})$', s)
    if m:
        a, b, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if a <= 12 and _valid_date(y, a, b):
            return f'{y:04d}-{a:02d}-{b:02d} 00:00:00'

    # YYYY.MM.DD
    m = re.match(r'^(\d{4})\.(\d{1,2})\.(\d{1,2})$', s)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if _valid_date(y, mo, d):
            return f'{y:04d}-{mo:02d}-{d:02d} 00:00:00'

    # Dec-2025, 03-Dec-2025 style with time
    m = re.match(r'^(\d{1,2})-([A-Za-z]{3})-(\d{4})\s+(\d{1,2}:\d{2}(?::\d{2})?)$', s)
    if m:
        d, mon_str, y = int(m.group(1)), m.group(2).lower()[:3], int(m.group(3))
        mo = MONTH_MAP.get(mon_str)
        if mo:
            mo = int(mo)
            time_part = m.group(4)
            if len(time_part) == 5:
                time_part += ':00'
            if _valid_date(y, mo, d):
                return f'{y:04d}-{mo:02d}-{d:02d} {time_part}'

    return None  # Unparseable → corrupt


def normalize_gender(v):
    """Normalize gender to M/F/D or None."""
    if is_null(v):
        return None
    s = strip_special(str(v))
    if s is None:
        return None
    return GENDER_MAP.get(s.lower())


def normalize_flag(v):
    """Normalize lab flags: HH→H, LL→L, unknown→''."""
    if is_null(v):
        return ''
    s = strip_special(str(v))
    if s is None:
        return ''
    s = s.upper()
    if s in FLAG_NORMALIZE:
        s = FLAG_NORMALIZE[s]
    if s in VALID_FLAGS:
        return s
    return ''  # Invalid flag → empty


def normalize_numeric(v):
    """Clean a numeric value: strip special chars, fix decimal separators.

    Returns cleaned string or None if corrupt.
    """
    if is_null(v):
        return None
    s = strip_special(str(v))
    if s is None:
        return None
    # Remove non-numeric chars except . and -
    cleaned = re.sub(r'[^\d.\-]', '', s)
    if not cleaned:
        return None
    try:
        float(cleaned)
        return cleaned
    except ValueError:
        return None


def _valid_date(y, m, d):
    """Check if year/month/day is valid."""
    if y < 1900 or y > 2100:
        return False
    if m < 1 or m > 12:
        return False
    if d < 1 or d > 31:
        return False
    return True


def normalize_row(row, mapping, table_config):
    """Normalize a single row's values based on field types.

    Args:
        row: dict of {source_col: raw_value}
        mapping: {source_col: model_field}
        table_config: table config from TABLES

    Returns:
        (normalized_dict, is_valid, issues)
        normalized_dict: {model_field: normalized_value}
        is_valid: True if mandatory fields are present and valid
        issues: list of strings describing problems
    """
    result = {}
    issues = []
    key_field = table_config['key']

    for src_col, model_field in mapping.items():
        raw = row.get(src_col)

        if model_field in ('case_id',):
            val = parse_id(raw)
            result[model_field] = val
        elif model_field == 'patient_id':
            val = parse_id(raw)
            if val is not None:
                result[model_field] = str(val)
            else:
                result[model_field] = strip_special(raw) if raw else None
        elif model_field in ('timestamp', 'specimen_datetime', 'admission_date',
                             'discharge_date', 'admission_datetime',
                             'discharge_datetime', 'order_start_datetime',
                             'order_stop_datetime', 'administration_datetime',
                             'report_date'):
            result[model_field] = normalize_date(raw)
        elif model_field.endswith('_flag'):
            result[model_field] = normalize_flag(raw)
        elif model_field == 'gender':
            result[model_field] = normalize_gender(raw)
        else:
            # General: strip special chars, normalize nulls
            val = strip_special(raw) if raw is not None else None
            result[model_field] = val

    # Derive case_id from encounter_id if not directly mapped
    # ENC-0080 → 80, ORD-ENC-0080-01 → 80
    if 'case_id' not in result or result['case_id'] is None:
        enc = result.get('encounter_id') or result.get('order_id', '')
        if enc:
            m = re.search(r'ENC[-_]?(\d+)', str(enc), re.IGNORECASE)
            if m:
                try:
                    result['case_id'] = int(m.group(1).lstrip('0') or '0')
                except (ValueError, TypeError):
                    pass

    # Check mandatory key
    key_val = result.get(key_field)
    if key_val is None or (isinstance(key_val, str) and key_val.strip() == ''):
        is_valid = False
        issues.append(f'missing {key_field}')
    else:
        is_valid = True

    return result, is_valid, issues
