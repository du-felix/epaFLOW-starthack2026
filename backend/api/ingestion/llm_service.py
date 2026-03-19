"""Local LLM integration via Ollama for semantic column mapping,
nursing text extraction, and medical anomaly detection.

Designed for DeepSeek R1 7B/14B. Falls back gracefully if Ollama is unavailable.
"""
import json
import logging
import re

import requests

logger = logging.getLogger(__name__)

OLLAMA_URL = 'http://localhost:11434'
# Try models in order — first available wins
MODEL_PREFERENCES = ['deepseek-r1:14b', 'deepseek-r1:7b']
_cached_model = None


def _get_model():
    """Detect which model is available on the local Ollama instance."""
    global _cached_model
    if _cached_model:
        return _cached_model
    try:
        resp = requests.get(f'{OLLAMA_URL}/api/tags', timeout=3)
        if resp.status_code == 200:
            available = {m['name'] for m in resp.json().get('models', [])}
            for pref in MODEL_PREFERENCES:
                if pref in available:
                    _cached_model = pref
                    logger.info(f'LLM: using {pref}')
                    return pref
            # Use whatever is available
            if available:
                _cached_model = next(iter(available))
                logger.info(f'LLM: using {_cached_model} (fallback)')
                return _cached_model
    except Exception:
        pass
    return None


def _query(prompt, temperature=0.1, timeout=60):
    """Send a prompt to Ollama and return the response text.

    Returns None if Ollama is unavailable or errors.
    """
    model = _get_model()
    if not model:
        return None
    try:
        resp = requests.post(
            f'{OLLAMA_URL}/api/generate',
            json={
                'model': model,
                'prompt': prompt,
                'stream': False,
                'options': {
                    'temperature': temperature,
                    'num_predict': 1024,
                },
            },
            timeout=timeout,
        )
        if resp.status_code == 200:
            text = resp.json().get('response', '')
            # DeepSeek R1 wraps thinking in <think>...</think> — strip it
            text = re.sub(r'<think>.*?</think>', '', text, flags=re.DOTALL).strip()
            return text
    except Exception as e:
        logger.debug(f'LLM query failed: {e}')
    return None


def _extract_json(text):
    """Extract JSON object or array from LLM response text."""
    if not text:
        return None
    # Try to find JSON block in markdown code fence
    m = re.search(r'```(?:json)?\s*(\{.*?\}|\[.*?\])\s*```', text, re.DOTALL)
    if m:
        try:
            return json.loads(m.group(1))
        except json.JSONDecodeError:
            pass
    # Try parsing the whole text as JSON directly
    stripped = text.strip()
    if stripped.startswith(('{', '[')):
        try:
            return json.loads(stripped)
        except json.JSONDecodeError:
            pass
    # Find first { and last } or first [ and last ]
    for open_c, close_c in [('{', '}'), ('[', ']')]:
        start = text.find(open_c)
        end = text.rfind(close_c)
        if start != -1 and end > start:
            try:
                return json.loads(text[start:end + 1])
            except json.JSONDecodeError:
                continue
    return None


def is_available():
    """Check if Ollama LLM is reachable."""
    return _get_model() is not None


# ── 1. Semantic Column Mapping ─────────────────────────────────────────


def map_epac_columns(unmapped_columns, valid_model_fields, batch_size=25):
    """Use LLM + IID-SID-ITEM descriptions to map unknown epaAC column headers.

    Handles encrypted headers (Format 5), verbose German headers that don't
    exactly match descriptions, and any other ambiguous column names.

    Args:
        unmapped_columns: list of (source_col, sample_values_list) tuples
        valid_model_fields: set/list of valid Django model field names (e.g. {'e2i089', ...})
        batch_size: columns per LLM call

    Returns:
        dict of {source_col: (model_field, confidence)} for matched columns
    """
    if not unmapped_columns or not valid_model_fields:
        return {}

    from .item_lookup import get_field_descriptions

    field_list = sorted(valid_model_fields)
    descriptions = get_field_descriptions(field_list)

    # Build candidate context: field -> "field (EN: ..., DE: ...)"
    field_context_lines = []
    for f in field_list:
        de, en = descriptions.get(f, ('', ''))
        parts = []
        if en:
            parts.append(f'EN: {en}')
        if de and de != en:
            parts.append(f'DE: {de}')
        desc = ', '.join(parts) if parts else 'no description'
        field_context_lines.append(f'  {f}: {desc}')

    field_context = '\n'.join(field_context_lines)

    results = {}
    for i in range(0, len(unmapped_columns), batch_size):
        batch = unmapped_columns[i:i + batch_size]
        col_lines = []
        for col, samples in batch:
            sample_str = ', '.join(str(s) for s in samples[:5] if s is not None and str(s).strip())
            col_lines.append(f'  "{col}": sample values = [{sample_str}]')
        cols_text = '\n'.join(col_lines)

        prompt = f"""You are a clinical data mapping expert for the epaCC (elderly patient assessment) system.

Map each source CSV column to the correct epaAC model field. The column headers may be:
- Encrypted/obfuscated base64 strings (use sample values to infer meaning)
- German clinical terms that don't exactly match field descriptions
- Abbreviations or alternative names

Source columns to map:
{cols_text}

Available epaAC model fields with clinical descriptions:
{field_context}

Rules:
- Use sample values to infer meaning when headers are encrypted
- Small integers 0-4 are typically ordinal scores; 0-10 are risk scores
- Match "null" if you're not confident (confidence < 0.5)
- Each column must map to at most one field

Return ONLY a JSON object where keys are the source column names and values are objects with:
- "field": model field name from the list above, or null if no confident match
- "confidence": float 0.0-1.0

JSON:"""

        result = _query(prompt, temperature=0.1, timeout=60)
        parsed = _extract_json(result)
        if not parsed or not isinstance(parsed, dict):
            continue

        valid_set = set(valid_model_fields)
        for col, info in parsed.items():
            if not isinstance(info, dict):
                continue
            field = info.get('field')
            conf = info.get('confidence', 0.0)
            if field and field in valid_set and isinstance(conf, (int, float)):
                results[col] = (field, min(max(float(conf), 0.0), 1.0))

    return results


def semantic_column_match(source_columns, target_fields, table_context=''):
    """Use LLM to match ambiguous source column names to target schema fields.

    Args:
        source_columns: list of source column name strings
        target_fields: list of target model field name strings
        table_context: hint about the table type (e.g. 'labs', 'medication')

    Returns:
        dict of {source_col: (target_field, confidence)} or empty dict if LLM unavailable
    """
    if not source_columns or not target_fields:
        return {}

    prompt = f"""You are a healthcare data mapping expert. Match source column names to target database fields.

Source columns: {json.dumps(source_columns[:30])}
Target fields: {json.dumps(target_fields[:40])}
Table type: {table_context or 'unknown'}

For each source column, determine which target field it maps to.
Consider: German medical terms (Alter=age, Geschlecht=gender, Aufnahmedatum=admission_date, Entlassdatum=discharge_date, Fallnummer=case_id, Patientennummer=patient_id), abbreviations, and domain-specific naming.

Return ONLY a JSON object where keys are source column names and values are objects with "target" (field name or null if no match) and "confidence" (0.0-1.0).
Example: {{"Alter_Jahre": {{"target": "age_years", "confidence": 0.95}}, "unknown_col": {{"target": null, "confidence": 0.0}}}}

JSON:"""

    result = _query(prompt, temperature=0.1, timeout=30)
    parsed = _extract_json(result)
    if not parsed or not isinstance(parsed, dict):
        return {}

    mappings = {}
    target_set = set(target_fields)
    for src, info in parsed.items():
        if not isinstance(info, dict):
            continue
        target = info.get('target')
        conf = info.get('confidence', 0.0)
        if target and target in target_set and isinstance(conf, (int, float)):
            mappings[src] = (target, min(max(float(conf), 0.0), 1.0))

    return mappings


# ── 2. Nursing Free-Text Extraction ───────────────────────────────────


def extract_nursing_structured(note_text):
    """Extract structured clinical data from a nursing free-text note.

    Args:
        note_text: raw nursing note string

    Returns:
        dict with extracted fields, or empty dict if LLM unavailable.
        Keys: pain_score, mobility_status, vital_signs, interventions,
              nutrition_status, wound_status, consciousness, fall_risk
    """
    if not note_text or len(note_text.strip()) < 20:
        return {}

    # Truncate very long notes to stay within context
    truncated = note_text[:2000]

    prompt = f"""Extract structured clinical data from this nursing shift note. Return ONLY a JSON object.

Note: "{truncated}"

Extract these fields (use null if not mentioned):
- pain_score: numeric pain score (0-10) if mentioned
- mobility_status: one of "independent", "assisted", "bedbound", "wheelchair", or null
- vital_signs: object with systolic, diastolic, heart_rate, temperature, spo2 (numeric or null each)
- interventions: list of intervention strings performed
- nutrition_status: one of "normal", "reduced", "nil_by_mouth", "parenteral", or null
- wound_status: brief description if mentioned, else null
- consciousness: one of "alert", "drowsy", "confused", "unconscious", or null
- fall_risk: one of "low", "medium", "high", or null

JSON:"""

    result = _query(prompt, temperature=0.1, timeout=30)
    parsed = _extract_json(result)
    if not parsed or not isinstance(parsed, dict):
        return {}

    # Validate and clean
    clean = {}
    if 'pain_score' in parsed and parsed['pain_score'] is not None:
        try:
            ps = float(parsed['pain_score'])
            if 0 <= ps <= 10:
                clean['pain_score'] = ps
        except (ValueError, TypeError):
            pass

    valid_mobility = {'independent', 'assisted', 'bedbound', 'wheelchair'}
    if parsed.get('mobility_status') in valid_mobility:
        clean['mobility_status'] = parsed['mobility_status']

    if isinstance(parsed.get('vital_signs'), dict):
        vs = {}
        for k in ('systolic', 'diastolic', 'heart_rate', 'temperature', 'spo2'):
            v = parsed['vital_signs'].get(k)
            if v is not None:
                try:
                    vs[k] = float(v)
                except (ValueError, TypeError):
                    pass
        if vs:
            clean['vital_signs'] = vs

    if isinstance(parsed.get('interventions'), list):
        clean['interventions'] = [str(i) for i in parsed['interventions'] if i]

    valid_nutrition = {'normal', 'reduced', 'nil_by_mouth', 'parenteral'}
    if parsed.get('nutrition_status') in valid_nutrition:
        clean['nutrition_status'] = parsed['nutrition_status']

    if parsed.get('wound_status') and isinstance(parsed['wound_status'], str):
        clean['wound_status'] = parsed['wound_status']

    valid_consciousness = {'alert', 'drowsy', 'confused', 'unconscious'}
    if parsed.get('consciousness') in valid_consciousness:
        clean['consciousness'] = parsed['consciousness']

    valid_fall = {'low', 'medium', 'high'}
    if parsed.get('fall_risk') in valid_fall:
        clean['fall_risk'] = parsed['fall_risk']

    return clean


def batch_extract_nursing(notes, batch_size=5):
    """Extract structured data from multiple nursing notes.

    Args:
        notes: list of (record_id, note_text) tuples
        batch_size: how many to process at once

    Returns:
        dict of {record_id: extracted_dict}
    """
    results = {}
    for record_id, text in notes:
        extracted = extract_nursing_structured(text)
        if extracted:
            results[record_id] = extracted
    return results


# ── 3. Medical Anomaly Detection ──────────────────────────────────────


def detect_medical_anomalies(patient_context):
    """Use LLM to detect contextual medical anomalies in a patient's data.

    Args:
        patient_context: dict with keys like age, gender, diagnoses, lab_values
            lab_values: dict of {analyte: value}

    Returns:
        list of anomaly dicts: [{"field": str, "value": any, "severity": str, "reason": str}]
    """
    if not patient_context:
        return []

    prompt = f"""You are a clinical data quality reviewer. Analyze this patient's data for anomalies — values that are medically implausible given the patient's context.

Patient data:
{json.dumps(patient_context, indent=2, default=str)}

Look for:
1. Lab values implausible for the patient's age/gender
2. Contradictory diagnoses + lab combinations
3. Values that are technically in range but clinically suspicious in context
4. Impossible combinations (e.g., male patient with pregnancy diagnosis)

Return ONLY a JSON array of anomalies. Each anomaly: {{"field": "field_name", "value": "current_value", "severity": "low|medium|high|critical", "reason": "explanation"}}
Return empty array [] if no anomalies found.

JSON:"""

    result = _query(prompt, temperature=0.1, timeout=30)
    parsed = _extract_json(result)
    if not parsed or not isinstance(parsed, list):
        return []

    valid_severity = {'low', 'medium', 'high', 'critical'}
    anomalies = []
    for item in parsed:
        if not isinstance(item, dict):
            continue
        if 'field' in item and 'reason' in item:
            anomaly = {
                'field': str(item['field']),
                'value': item.get('value'),
                'severity': item.get('severity', 'medium') if item.get('severity') in valid_severity else 'medium',
                'reason': str(item['reason']),
            }
            anomalies.append(anomaly)

    return anomalies


def batch_detect_anomalies(patients):
    """Run anomaly detection on multiple patients.

    Args:
        patients: list of patient_context dicts

    Returns:
        list of (patient_id, anomalies_list) tuples
    """
    results = []
    for ctx in patients:
        pid = ctx.get('patient_id') or ctx.get('case_id', 'unknown')
        anomalies = detect_medical_anomalies(ctx)
        if anomalies:
            results.append((pid, anomalies))
    return results
