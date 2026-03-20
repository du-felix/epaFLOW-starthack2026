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
_cached_model = None


def get_installed_models():
    """Return list of installed Ollama model names."""
    try:
        resp = requests.get(f'{OLLAMA_URL}/api/tags', timeout=3)
        if resp.status_code == 200:
            return [m['name'] for m in resp.json().get('models', [])]
    except Exception:
        pass
    return []


def _get_model():
    """Detect which model is available on the local Ollama instance."""
    global _cached_model
    if _cached_model:
        return _cached_model
    models = get_installed_models()
    if models:
        _cached_model = models[0]
        logger.info(f'LLM: using {_cached_model}')
        return _cached_model
    return None


def chat_with_model(messages, model=None, timeout=60):
    """Send a list of chat messages to Ollama and return the reply text.

    Args:
        messages: list of {"role": "user"|"assistant"|"system", "content": str}
        model: model name to use; falls back to first installed model if None or not found
        timeout: request timeout in seconds

    Returns:
        reply string, or None if Ollama unavailable
    """
    installed = get_installed_models()
    if not installed:
        return None
    if model is None or model not in installed:
        model = installed[0]
        logger.info(f'Requested model not installed, using {model}')
    try:
        resp = requests.post(
            f'{OLLAMA_URL}/api/chat',
            json={'model': model, 'messages': messages, 'stream': False,
                  'options': {'temperature': 0.3, 'num_predict': 512}},
            timeout=timeout,
        )
        if resp.status_code == 200:
            return resp.json().get('message', {}).get('content', '')
    except Exception as e:
        logger.debug(f'Chat failed: {e}')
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
