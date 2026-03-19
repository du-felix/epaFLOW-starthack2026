"""IID-SID-ITEM lookup for epaCC care assessment fields.

Loads the IID-SID-ITEM.csv master reference and provides:
- IID code → model field name normalization
- German/English description → model field reverse lookup
- Model field → clinical descriptions (for LLM context)
"""

import csv
import functools
import logging
import pathlib
import re

logger = logging.getLogger(__name__)

_SOURCE_PATH = pathlib.Path(__file__).parents[3] / 'source' / 'IID-SID-ITEM.csv'


def _normalize_iid(iid: str) -> str:
    """Normalize an IID code to a Django model field name.

    E0_I_001  -> e0i001
    E0_I_0001 -> e0i0001
    E2I089    -> e2i089
    E3_I_0822 -> e3i0822
    """
    return re.sub(r'[_]', '', iid).lower()


def _clean_de_name(name: str) -> str:
    """Strip trailing type/option annotations from German column headers.

    E.g. "Fremdsprachigkeit (STRING)" -> "Fremdsprachigkeit"
         "Hilfsmittel (4: Keine)"     -> "Hilfsmittel (4: Keine)"  (kept if it's an option code)
    """
    # Remove trailing " (STRING)" or " (TEXT)" markers
    name = re.sub(r'\s*\(STRING\)\s*$', '', name, flags=re.IGNORECASE).strip()
    name = re.sub(r'\s*\(TEXT\)\s*$', '', name, flags=re.IGNORECASE).strip()
    return name


@functools.lru_cache(maxsize=1)
def _load() -> dict:
    """Load and index IID-SID-ITEM.csv.  Cached after first call."""
    iid_to_field: dict[str, str] = {}
    # Maps description -> list of candidate fields (we pick model-matching one later)
    de_candidates: dict[str, list[str]] = {}
    en_candidates: dict[str, list[str]] = {}
    field_to_desc: dict[str, tuple[str, str]] = {}

    if not _SOURCE_PATH.exists():
        logger.warning(f'IID-SID-ITEM.csv not found at {_SOURCE_PATH}')
        return {
            'iid_to_field': iid_to_field,
            'de_to_field': {},
            'en_to_field': {},
            'field_to_desc': field_to_desc,
        }

    try:
        with open(_SOURCE_PATH, encoding='utf-8-sig', newline='') as f:
            reader = csv.DictReader(f, delimiter=';')
            for row in reader:
                iid = row.get('ItmIID', '').strip()
                de_name = row.get('ItmName255_DE', '').strip()
                en_name = row.get('ItmName255_EN', '').strip()
                if not iid:
                    continue

                field = _normalize_iid(iid)
                iid_to_field[iid] = field
                iid_to_field[field] = field  # accept already-normalized form

                if de_name:
                    de_candidates.setdefault(de_name.lower(), []).append(field)
                if en_name:
                    en_candidates.setdefault(en_name.lower(), []).append(field)

                if field not in field_to_desc:
                    field_to_desc[field] = (de_name, en_name)

        # Build description → field maps, preferring shorter/3-digit field codes
        # (e.g. e0i015 over e0i0313 for the same description)
        def _best_field(candidates):
            if len(candidates) == 1:
                return candidates[0]
            # Prefer shorter field names (more canonical codes)
            return sorted(candidates, key=len)[0]

        de_to_field = {k: _best_field(v) for k, v in de_candidates.items()}
        en_to_field = {k: _best_field(v) for k, v in en_candidates.items()}

        logger.info(f'Loaded {len(iid_to_field)} IID entries, {len(field_to_desc)} unique fields')
    except Exception as exc:
        logger.error(f'Failed to load IID-SID-ITEM.csv: {exc}')
        de_to_field: dict[str, str] = {}
        en_to_field: dict[str, str] = {}

    return {
        'iid_to_field': iid_to_field,
        'de_to_field': de_to_field,
        'en_to_field': en_to_field,
        'field_to_desc': field_to_desc,
    }


def lookup_by_iid(iid: str) -> str | None:
    """Return model field name for a given IID code (e.g. 'E2I089' -> 'e2i089').

    Also accepts already-normalized forms like 'e2i089'.
    Returns None if not found.
    """
    data = _load()
    # Try exact IID
    result = data['iid_to_field'].get(iid)
    if result:
        return result
    # Try normalizing first
    norm = _normalize_iid(iid)
    return data['iid_to_field'].get(norm)


def lookup_by_column_name(name: str) -> str | None:
    """Match a CSV column header to an epaAC model field.

    Tries in order:
    1. Direct IID code match (e.g. column named 'E2I089')
    2. German description match (exact, case-insensitive)
    3. German description match after stripping type annotations
    4. English description match
    Returns None if no match found.
    """
    if not name or not name.strip():
        return None

    data = _load()
    stripped = name.strip()

    # 1. Looks like an IID code: E0_I_001, E2I089, E0_I_0001, etc.
    if re.match(r'^E[0-9](_I_|I)[0-9]', stripped, re.IGNORECASE):
        result = lookup_by_iid(stripped)
        if result:
            return result

    # 2. German exact
    key = stripped.lower()
    result = data['de_to_field'].get(key)
    if result:
        return result

    # 3. German after stripping annotation
    cleaned = _clean_de_name(stripped).lower()
    if cleaned != key:
        result = data['de_to_field'].get(cleaned)
        if result:
            return result

    # 4. English exact
    result = data['en_to_field'].get(key)
    if result:
        return result
    if cleaned != key:
        result = data['en_to_field'].get(cleaned)
        if result:
            return result

    return None


def get_field_descriptions(fields: list[str]) -> dict[str, tuple[str, str]]:
    """Return {field: (de_name, en_name)} for a list of model field names."""
    data = _load()
    return {f: data['field_to_desc'].get(f, ('', '')) for f in fields}


def get_all_descriptions() -> dict[str, tuple[str, str]]:
    """Return all {field: (de_name, en_name)} from the lookup."""
    return dict(_load()['field_to_desc'])
