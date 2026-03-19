"""Value normalization: dates, IDs, gender, nulls, special chars, flags."""
import re

import pandas as pd

NULL_STRINGS = frozenset({
    '', 'nan', 'none', 'null', 'missing', 'unknown', 'unknow',
    'n/a', 'na', 'n.a.', '#n/a', '#na', '-', '--', '---', '?', ' ',
    'not available', 'not applicable', 'not recorded', 'not known',
    'no data', 'no value', 'void', 'undefined', 'nil',
    'unbekannt', 'fehlend', 'keine angabe',
    '.', 'k.a.', 'k.a',
})

GENDER_MAP = {
    'm': 'M', 'male': 'M', 'männlich': 'M', 'maennlich': 'M',
    'man': 'M', 'herr': 'M', 'm.': 'M', 'männl': 'M', 'maennl': 'M',
    'f': 'F', 'female': 'F', 'weiblich': 'F', 'w': 'F',
    'woman': 'F', 'frau': 'F', 'f.': 'F', 'weibl': 'F',
    'd': 'D', 'diverse': 'D', 'divers': 'D', 'x': 'D',
}

FLAG_NORMALIZE = {
    'HH': 'H', 'LL': 'L',
    'HIGH': 'H', 'LOW': 'L', 'NORMAL': 'N', 'ABNORMAL': 'A',
    'ABN': 'A', 'CRITICAL': 'H', 'KRIT': 'H',
    'HOCH': 'H', 'NIEDRIG': 'L', 'NORMAL': 'N',
}
VALID_FLAGS = {'H', 'L', 'N', 'A', ''}

MONTH_MAP = {
    'jan': '01', 'feb': '02', 'mar': '03', 'apr': '04',
    'may': '05', 'jun': '06', 'jul': '07', 'aug': '08',
    'sep': '09', 'oct': '10', 'nov': '11', 'dec': '12',
    'mär': '03', 'mae': '03', 'okt': '10', 'dez': '12',
}

GERMAN_MONTH_FULL = {
    'januar': '01', 'februar': '02', 'märz': '03', 'maerz': '03',
    'april': '04', 'mai': '05', 'juni': '06', 'juli': '07',
    'august': '08', 'september': '09', 'oktober': '10',
    'november': '11', 'dezember': '12',
    # English full names
    'january': '01', 'february': '02', 'march': '03',
    'june': '06', 'july': '07', 'october': '10', 'december': '12',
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


_ID_PREFIX_RE = re.compile(
    r'^(?:patcase|case|pat(?:ient)?(?:nr|_id)?|pid|enc|id|pa|c)[-_]?',
    re.IGNORECASE,
)


def _parse_id_strict(s):
    """Try to parse an ID using known prefix patterns only.

    Args:
        s: pre-cleaned string (strip_special already applied).
    Returns int or None.
    """
    prev = None
    t = s
    while prev != t:
        prev = t
        t = _ID_PREFIX_RE.sub('', t, count=1).strip()
    # If stripping didn't remove anything and string starts with letters,
    # strict matching failed (unknown prefix like "patienrn", "pta")
    if t == s and re.match(r'[a-zA-Z]', s):
        return None
    # Take the first number group (handles CASE-0135-01 → 135)
    m = re.match(r'^0*(\d+)', t)
    if m:
        try:
            val = int(m.group(1))
            # Guard: if we matched just "0" but there are more digits after
            # a separator (e.g. "0-068"), this is a malformed ID — return None
            # so the fuzzy path handles it properly
            if val == 0 and re.search(r'\d', t[m.end():]):
                return None
            return val
        except (ValueError, TypeError):
            return None
    return None


def parse_id(v):
    """Parse a case_id or patient_id to integer.

    Two-phase approach:
      1. Strict — strip known prefixes (CASE-, PAT-, patientnr, PID-, etc.)
      2. Fuzzy fallback — strip ALL leading non-digit characters and extract
         the first number.  Safe because this function is only called for fields
         that are explicitly mapped to case_id / patient_id.

    Handles: CASE-0135, CASE-0135-01, PAT-0056, patientnr0095, PID-27,
    patienrn034 (typo), pta-00046 (typo), PAT0-068 (misplaced separator),
    0135, 135, etc.

    Returns int or None.
    """
    if is_null(v):
        return None
    s = strip_special(str(v))
    if s is None:
        return None

    # Phase 1: strict prefix stripping
    result = _parse_id_strict(s)
    if result is not None:
        return result

    # Phase 2: fuzzy — strip ALL leading non-digit chars, take first number
    stripped = re.sub(r'^[^0-9]+', '', s)
    if stripped:
        m = re.match(r'^0*(\d+)', stripped)
        if m:
            try:
                val = int(m.group(1))
                # Same guard: don't return 0 if more digits exist after separator
                if val == 0 and re.search(r'\d', stripped[m.end():]):
                    pass  # fall through to Phase 3
                else:
                    return val
            except (ValueError, TypeError):
                pass

    # Phase 3: last resort — collect ALL digits from the string
    # (handles cases like PAT0-068 → "0068" → 68)
    all_digits = re.sub(r'\D', '', s)
    if all_digits:
        try:
            return int(all_digits.lstrip('0') or '0')
        except (ValueError, TypeError):
            pass

    return None


def id_was_fuzzy(v):
    """Check if a value required fuzzy resolution to parse as an ID.

    Returns True when strict prefix matching fails but the fuzzy fallback
    in parse_id() succeeds.  Used to generate INFO-level flags so the
    user can review automatically resolved IDs.
    """
    if is_null(v):
        return False
    s = strip_special(str(v))
    if s is None:
        return False
    # If strict succeeds, not fuzzy
    if _parse_id_strict(s) is not None:
        return False
    # If parse_id succeeds where strict didn't, it was fuzzy
    return parse_id(v) is not None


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

    # Strip ISO 8601 timezone suffix (Z, +01:00, -05:30, etc.) before parsing
    s = re.sub(r'[Zz]$', '', s)
    s = re.sub(r'[+-]\d{2}:\d{2}$', '', s).strip()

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

    # DD.MM.YY (two-digit year)
    m = re.match(r'^(\d{1,2})\.(\d{1,2})\.(\d{2})$', s)
    if m:
        d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
        y += 2000 if y <= 30 else 1900
        if _valid_date(y, mo, d):
            return f'{y:04d}-{mo:02d}-{d:02d} 00:00:00'

    # DD. Month YYYY (German long-form: "15. März 2026", "1. Januar 2025")
    m = re.match(r'^(\d{1,2})\.\s*([A-Za-zäöüÄÖÜ]+)\s+(\d{4})$', s)
    if m:
        d, month_word, y = int(m.group(1)), m.group(2).lower(), int(m.group(3))
        mo_str = GERMAN_MONTH_FULL.get(month_word) or MONTH_MAP.get(month_word[:3])
        if mo_str:
            mo = int(mo_str)
            if _valid_date(y, mo, d):
                return f'{y:04d}-{mo:02d}-{d:02d} 00:00:00'

    # Month YYYY (e.g. "März 2026") → use 1st of month
    m = re.match(r'^([A-Za-zäöüÄÖÜ]+)\s+(\d{4})$', s)
    if m:
        month_word, y = m.group(1).lower(), int(m.group(2))
        mo_str = GERMAN_MONTH_FULL.get(month_word) or MONTH_MAP.get(month_word[:3])
        if mo_str:
            mo = int(mo_str)
            if _valid_date(y, mo, 1):
                return f'{y:04d}-{mo:02d}-01 00:00:00'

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

    Handles:
    - Comma decimal separator: "1,5" → "1.5"
    - Unit suffixes: "135 mmol/L" → "135"
    - Comparison operators: "<5" → "5", ">=10.2" → "10.2"
    - Percentage: "75%" → "75"

    Returns cleaned string or None if corrupt.
    """
    if is_null(v):
        return None
    s = strip_special(str(v))
    if s is None:
        return None

    # Strip leading comparison operators and whitespace
    s = re.sub(r'^[<>≤≥~±=]+\s*', '', s).strip()
    if not s:
        return None

    # Comma as decimal separator: "1,5" or "1,50" → replace only if single comma
    # and digits after comma are 1-2 (to avoid thousand separators "1,500")
    if ',' in s and '.' not in s:
        comma_idx = s.rfind(',')
        after_comma = s[comma_idx + 1:]
        # Strip any unit suffix after digits
        digit_after = re.match(r'^\d{1,2}$', after_comma.strip())
        if digit_after:
            s = s[:comma_idx] + '.' + after_comma

    # Strip unit suffix: everything after the numeric part (digits, ., -)
    unit_stripped = re.match(r'^(-?\d+(?:\.\d+)?)\s*[a-zA-Z/%].{0,20}$', s)
    if unit_stripped:
        s = unit_stripped.group(1)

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
