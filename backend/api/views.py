import csv
import io
import json
import secrets
import time

from django.http import HttpResponse, JsonResponse
from django.utils import timezone
from rest_framework.decorators import api_view, parser_classes
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response

from .models import (
    ApiKey, CaseClinicMap, Clinic,
    CaseData, ErrorLog, ImportAcData, ImportDevice1HzMotionData,
    ImportDeviceMotionData, ImportIcd10Data, ImportLabsData,
    ImportLog, ImportMedicationInpatientData, ImportNursingDailyReportsData,
)

TABLE_MODEL_MAP = {
    'case_data': CaseData,
    'import_ac_data': ImportAcData,
    'import_labs_data': ImportLabsData,
    'import_icd10_data': ImportIcd10Data,
    'import_device_motion_data': ImportDeviceMotionData,
    'import_device_1hz_motion_data': ImportDevice1HzMotionData,
    'import_medication_inpatient_data': ImportMedicationInpatientData,
    'import_nursing_daily_reports_data': ImportNursingDailyReportsData,
}

TABLE_LABELS = {
    'import_labs_data': 'Lab Results',
    'import_icd10_data': 'ICD-10 / OPS',
    'import_device_motion_data': 'Device Motion',
    'import_device_1hz_motion_data': 'Device 1Hz',
    'import_medication_inpatient_data': 'Medications',
    'import_nursing_daily_reports_data': 'Nursing Reports',
}


def _log_import(run_type, t0, **kwargs):
    """Create an ImportLog entry."""
    duration = int((time.time() - t0) * 1000)
    return ImportLog.objects.create(
        run_type=run_type,
        duration_ms=duration,
        **kwargs,
    )


@api_view(['GET'])
def health_check(request):
    return Response({'status': 'ok'})


@api_view(['POST'])
def run_pipeline(request):
    """Run the full data harmonization pipeline across all source files."""
    from .ingestion.pipeline import run_pipeline as execute
    t0 = time.time()
    results = execute()

    tables = results.get('tables', {})
    inserted = sum(t.get('total_in_db', 0) for t in tables.values())
    failed = sum(t.get('corrupted_remaining', 0) for t in tables.values())
    per_table = []
    for tbl, data in tables.items():
        per_table.append({
            'table': tbl,
            'label': TABLE_LABELS.get(tbl, tbl),
            'inserted': data.get('total_in_db', 0),
            'failed': data.get('corrupted_remaining', 0),
        })

    _log_import(
        'pipeline', t0,
        rows_inserted=inserted,
        rows_failed=failed,
        files_processed=sum(len(data.get('files', {}).get('csv', []) or []) + len(data.get('files', {}).get('xlsx', []) or []) for data in tables.values()) or len(tables) * 2,
        tables_affected=list(tables.keys()),
        details={
            'iterations': results.get('iterations', 0),
            'per_table': per_table,
        },
    )
    return Response(results)


@api_view(['POST'])
def run_verification(request):
    """Run pipeline on clean files only and compare DB against source."""
    from .ingestion.pipeline import run_verification as execute
    t0 = time.time()
    results = execute()

    _log_import(
        'verification', t0,
        rows_inserted=sum(t.get('db_rows', 0) for t in results) if isinstance(results, list) else 0,
        tables_affected=[t.get('table', '') for t in results] if isinstance(results, list) else [],
        details={'tables': [{'table': t.get('table', ''), 'label': t.get('label', ''), 'accuracy': t.get('overall_accuracy', 0), 'wrong_cells': t.get('wrong_cells', 0)} for t in results]} if isinstance(results, list) else {},
    )
    return Response(results)


@api_view(['POST'])
def run_cross_validation(request):
    """Cross-validate the current DB: ground truth, joins, integrity, sanity."""
    from .ingestion.pipeline import run_cross_validation as execute
    t0 = time.time()
    results = execute()

    summary = results.get('summary', {})
    _log_import(
        'cross_validation', t0,
        details={
            'score': summary.get('score', 0),
            'passed': summary.get('passed', 0),
            'failed': summary.get('failed', 0),
            'total_checks': summary.get('total_checks', 0),
        },
        status='ok' if summary.get('failed', 0) == 0 else 'warning',
    )
    return Response(results)


@api_view(['POST'])
def run_roundtrip_test(request):
    """Generate clean->corrupt->pipeline->compare round-trip verification."""
    from .ingestion.roundtrip_test import run_roundtrip_test as execute
    t0 = time.time()
    results = execute()

    summary = results.get('summary', {})
    _log_import(
        'roundtrip', t0,
        rows_inserted=summary.get('total_cells_compared', 0),
        details={
            'accuracy': summary.get('overall_accuracy', 0),
            'tables_passed': summary.get('tables_passed', 0),
            'tables_total': summary.get('tables_total', 0),
            'all_passed': summary.get('all_passed', False),
        },
        status='ok' if summary.get('all_passed', False) else 'warning',
    )
    return Response(results)


@api_view(['POST'])
def run_accuracy_test(request):
    """Run error pipeline then compare DB against clean ground truth."""
    from .ingestion.pipeline import run_accuracy_test as execute
    results = execute()
    return Response(results)


@api_view(['POST'])
def run_clinic_harmonization(request):
    """Run the clinic harmonization pipeline across all split clinic files.

    Query params:
        dry_run=1  — run mapping/normalization but skip DB insertion
        verbose=1  — include confidence math, full mapping dicts, unmapped column details
    """
    from .ingestion.clinic_pipeline import run_clinic_harmonization as execute
    dry_run = request.query_params.get('dry_run', '0') == '1'
    verbose = request.query_params.get('verbose', '0') == '1'
    results = execute(dry_run=dry_run, verbose=verbose)
    return Response(results)


@api_view(['GET'])
def db_stats(request):
    """Return row counts and sample data for each table."""
    stats = {}
    for table_name, Model in TABLE_MODEL_MAP.items():
        count = Model.objects.count()
        fields = [f.name for f in Model._meta.get_fields()
                  if f.name != 'id' and hasattr(f, 'column')]
        sample = []
        if count > 0:
            for obj in Model.objects.all()[:5]:
                row = {f: str(getattr(obj, f, '') or '') for f in fields[:10]}
                sample.append(row)
        stats[table_name] = {
            'count': count,
            'fields': fields[:20],
            'sample': sample,
        }
    return Response(stats)


@api_view(['GET'])
def import_logs(request):
    """Return all import logs for the analytics dashboard."""
    logs = ImportLog.objects.all()[:100]
    data = []
    for log in logs:
        data.append({
            'id': log.id,
            'run_type': log.run_type,
            'run_type_label': dict(ImportLog.RUN_TYPES).get(log.run_type, log.run_type),
            'started_at': log.started_at.isoformat(),
            'duration_ms': log.duration_ms,
            'rows_inserted': log.rows_inserted,
            'rows_failed': log.rows_failed,
            'files_processed': log.files_processed,
            'tables_affected': log.tables_affected,
            'clinic_breakdown': log.clinic_breakdown,
            'details': log.details,
            'status': log.status,
        })

    # Aggregate stats for charts
    total_inserted = sum(l['rows_inserted'] for l in data)
    total_failed = sum(l['rows_failed'] for l in data)
    run_type_counts = {}
    for l in data:
        rt = l['run_type_label']
        run_type_counts[rt] = run_type_counts.get(rt, 0) + 1

    # Gather DB table row counts
    table_counts = {}
    for tbl_name, Model in TABLE_MODEL_MAP.items():
        cnt = Model.objects.count()
        if cnt > 0:
            table_counts[tbl_name] = cnt

    return Response({
        'logs': data,
        'summary': {
            'total_runs': len(data),
            'total_inserted': total_inserted,
            'total_failed': total_failed,
            'run_type_counts': run_type_counts,
            'table_counts': table_counts,
        },
    })


@api_view(['GET'])
def llm_status(request):
    """Check if local LLM (Ollama) is available."""
    from .ingestion.llm_service import get_installed_models
    models = get_installed_models()
    available = len(models) > 0
    return Response({
        'available': available,
        'model': models[0] if available else None,
        'models': models,
    })


@api_view(['POST'])
def llm_chat(request):
    """Proxy a chat conversation to the local Ollama instance."""
    from .ingestion.llm_service import chat_with_model
    messages = request.data.get('messages', [])
    model = request.data.get('model') or None
    if not messages:
        return Response({'error': 'No messages provided'}, status=400)
    reply = chat_with_model(messages, model=model)
    if reply is None:
        return Response(
            {'error': 'Ollama not available. Make sure it is running and a model is installed.'},
            status=503,
        )
    return Response({'reply': reply})


@api_view(['POST'])
def llm_nursing_analysis(request):
    """Extract structured data from nursing notes using local LLM.

    Processes all nursing notes in the DB (or a subset by case_id).
    """
    from .ingestion.llm_service import is_available, extract_nursing_structured

    if not is_available():
        return Response({'error': 'Local LLM not available. Start Ollama.'}, status=503)

    case_id = request.query_params.get('case_id')
    limit = int(request.query_params.get('limit', '20'))

    qs = ImportNursingDailyReportsData.objects.exclude(nursing_note_free_text='')
    if case_id:
        qs = qs.filter(case_id=case_id)
    qs = qs[:limit]

    results = []
    for note in qs:
        extracted = extract_nursing_structured(note.nursing_note_free_text)
        if extracted:
            results.append({
                'id': note.id,
                'case_id': note.case_id,
                'ward': note.ward,
                'shift': note.shift,
                'report_date': note.report_date,
                'extracted': extracted,
                'note_preview': note.nursing_note_free_text[:200],
            })

    return Response({
        'total_processed': len(qs),
        'total_extracted': len(results),
        'results': results,
    })


@api_view(['POST'])
def llm_anomaly_detection(request):
    """Run LLM-powered medical anomaly detection on patient data.

    Joins labs + case data to build patient context, then asks LLM to find
    contextual anomalies.
    """
    from .ingestion.llm_service import is_available, detect_medical_anomalies

    if not is_available():
        return Response({'error': 'Local LLM not available. Start Ollama.'}, status=503)

    limit = int(request.query_params.get('limit', '10'))

    # Build patient contexts from labs + case data
    case_ids = (ImportLabsData.objects
                .values_list('case_id', flat=True)
                .distinct()[:limit])

    all_anomalies = []
    for cid in case_ids:
        ctx = {'case_id': cid}

        # Get case demographics
        case = CaseData.objects.filter(case_id=cid).first()
        if case:
            ctx['age'] = case.age_years
            ctx['gender'] = case.gender
            icd = case.icd_primary
            if icd:
                ctx['primary_diagnosis'] = icd

        # Get lab values
        labs = ImportLabsData.objects.filter(case_id=cid).first()
        if labs:
            lab_vals = {}
            lab_fields = [
                'sodium_mmol_l', 'potassium_mmol_l', 'creatinine_mg_dl',
                'egfr_ml_min_1_73m2', 'glucose_mg_dl', 'hemoglobin_g_dl',
                'wbc_10_9_l', 'platelets_10_9_l', 'crp_mg_l',
                'alt_u_l', 'ast_u_l', 'bilirubin_mg_dl', 'albumin_g_dl',
                'inr', 'lactate_mmol_l',
            ]
            for f in lab_fields:
                v = getattr(labs, f, None)
                if v is not None and str(v).strip():
                    try:
                        lab_vals[f] = float(v)
                    except (ValueError, TypeError):
                        pass
            if lab_vals:
                ctx['lab_values'] = lab_vals

        # Get ICD codes
        icds = ImportIcd10Data.objects.filter(case_id=cid).values_list(
            'icd_code', flat=True)[:10]
        if icds:
            ctx['diagnoses'] = [c for c in icds if c]

        anomalies = detect_medical_anomalies(ctx)
        if anomalies:
            all_anomalies.append({
                'case_id': cid,
                'patient_context': ctx,
                'anomalies': anomalies,
            })

    return Response({
        'patients_analyzed': len(case_ids),
        'patients_with_anomalies': len(all_anomalies),
        'results': all_anomalies,
    })


# ---------------------------------------------------------------------------
# Upload → Normalize → Flag → Edit → Export workflow
# ---------------------------------------------------------------------------

@api_view(['POST'])
@parser_classes([MultiPartParser])
def upload_normalize(request):
    """Upload files, normalize, flag, return results with session_id."""
    from .ingestion.normalize_service import upload_and_normalize

    files = request.FILES.getlist('files')
    if not files:
        return Response({'error': 'No files uploaded'}, status=400)

    result = upload_and_normalize(files)
    return Response(result)


@api_view(['POST'])
def edit_row_view(request):
    """Edit a single cell in a session table."""
    from .ingestion.normalize_service import edit_row

    data = request.data
    required = ('session_id', 'table_name', 'row_index', 'field', 'value')
    missing = [k for k in required if k not in data]
    if missing:
        return Response(
            {'error': f'Missing fields: {", ".join(missing)}'}, status=400
        )

    result = edit_row(
        data['session_id'],
        data['table_name'],
        int(data['row_index']),
        data['field'],
        data['value'],
    )
    if 'error' in result:
        return Response(result, status=404)
    return Response(result)


@api_view(['POST'])
def bulk_edit_view(request):
    """Apply multiple edits to a session table."""
    from .ingestion.normalize_service import bulk_edit

    data = request.data
    required = ('session_id', 'table_name', 'edits')
    missing = [k for k in required if k not in data]
    if missing:
        return Response(
            {'error': f'Missing fields: {", ".join(missing)}'}, status=400
        )

    result = bulk_edit(
        data['session_id'],
        data['table_name'],
        data['edits'],
    )
    if 'error' in result:
        return Response(result, status=404)
    return Response(result)


@api_view(['GET'])
def export_clean(request, session_id, table_name):
    """Download clean rows as CSV."""
    from .ingestion.normalize_service import export_clean_csv

    csv_content, info = export_clean_csv(session_id, table_name)
    if csv_content is None:
        return Response({'error': info}, status=404)

    response = HttpResponse(csv_content, content_type='text/csv')
    response['Content-Disposition'] = (
        f'attachment; filename="{table_name}_clean.csv"'
    )
    return response


@api_view(['GET'])
def export_clinic_zip_view(request, session_id, clinic_name):
    """Download all clean data for a clinic as a ZIP of CSV files."""
    from .ingestion.normalize_service import export_clinic_zip

    # URL-decode clinic_name (e.g. "Clinic%201" → "Clinic 1")
    from urllib.parse import unquote
    clinic_name = unquote(clinic_name)

    zip_bytes, info = export_clinic_zip(session_id, clinic_name)
    if zip_bytes is None:
        return Response({'error': info}, status=404)

    response = HttpResponse(zip_bytes, content_type='application/zip')
    response['Content-Disposition'] = f'attachment; filename="{info}"'
    return response


@api_view(['GET'])
def export_mega_view(request, session_id):
    """Download all clean data merged into one CSV."""
    from .ingestion.normalize_service import export_mega_csv

    csv_str, info = export_mega_csv(session_id)
    if csv_str is None:
        return Response({'error': info}, status=404)

    response = HttpResponse(csv_str, content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="{info}"'
    return response


@api_view(['POST'])
def run_validation_view(request):
    """Run ohneFehler pipeline validation tests."""
    from .ingestion.validation_service import run_validation
    return Response(run_validation())


@api_view(['GET'])
def export_sqlite_view(request, session_id, clinic_name=None):
    """Export session data as SQLite3 database matching the SQL Server schema."""
    from .ingestion.normalize_service import export_sqlite
    db_bytes, info = export_sqlite(session_id, clinic_name=clinic_name)
    if db_bytes is None:
        return Response({'error': info}, status=404)
    response = HttpResponse(db_bytes, content_type='application/x-sqlite3')
    response['Content-Disposition'] = f'attachment; filename="{info}"'
    return response


@api_view(['POST'])
def reflag_view(request):
    """Re-run flagging on a session table."""
    from .ingestion.normalize_service import reflag_table

    data = request.data
    required = ('session_id', 'table_name')
    missing = [k for k in required if k not in data]
    if missing:
        return Response(
            {'error': f'Missing fields: {", ".join(missing)}'}, status=400
        )

    result = reflag_table(data['session_id'], data['table_name'])
    if 'error' in result:
        return Response(result, status=404)
    return Response(result)


@api_view(['GET'])
def session_view(request, session_id):
    """Get current session state with all rows and flags."""
    from .ingestion.normalize_service import get_session

    result = get_session(session_id)
    if 'error' in result:
        return Response(result, status=404)
    return Response(result)


@api_view(['POST'])
def update_mapping_view(request):
    """Update column mapping for a session table, re-normalize all rows."""
    from .ingestion.normalize_service import update_mapping

    data = request.data
    required = ('session_id', 'table_name', 'mapping')
    missing = [k for k in required if k not in data]
    if missing:
        return Response(
            {'error': f'Missing fields: {", ".join(missing)}'}, status=400
        )

    result = update_mapping(
        data['session_id'],
        data['table_name'],
        data['mapping'],
    )
    if 'error' in result:
        return Response(result, status=404)
    return Response(result)


@api_view(['GET'])
def export_mapped(request, session_id, table_name):
    """Download mapped rows as CSV (all or clean-only)."""
    from .ingestion.normalize_service import export_mapped_csv

    clean_only = request.query_params.get('clean_only', '0') == '1'
    csv_content, info = export_mapped_csv(session_id, table_name, clean_only)
    if csv_content is None:
        return Response({'error': info}, status=404)

    response = HttpResponse(csv_content, content_type='text/csv')
    response['Content-Disposition'] = f'attachment; filename="{info}"'
    return response


@api_view(['GET'])
def available_fields_view(request, table_name):
    """Get available model fields for a target table."""
    from .ingestion.normalize_service import get_available_fields
    fields = get_available_fields(table_name)
    return Response({'table': table_name, 'fields': fields})


@api_view(['GET'])
def export_sqlite_view(request, session_id):
    """Download session data as SQLite3 file with the target epaCC schema."""
    from .ingestion.normalize_service import export_session_sqlite

    data, info = export_session_sqlite(session_id)
    if data is None:
        return Response({'error': info}, status=404)

    response = HttpResponse(data, content_type='application/x-sqlite3')
    response['Content-Disposition'] = f'attachment; filename="{info}"'
    return response


@api_view(['POST'])
def save_to_db_view(request):
    """Save normalized session data to the database.

    Body: { session_id, clean_only? (default true) }
    Creates ImportLog entry for analytics tracking.
    """
    from .ingestion.normalize_service import save_session_to_db

    data = request.data
    session_id = data.get('session_id')
    if not session_id:
        return Response({'error': 'session_id is required'}, status=400)

    clean_only = data.get('clean_only', True)

    t0 = time.time()
    result = save_session_to_db(session_id, clean_only=clean_only)

    if 'error' in result:
        return Response(result, status=404)

    # Build per-table breakdown for ImportLog
    per_table = []
    for tbl, info in result['tables'].items():
        per_table.append({
            'table': tbl,
            'label': TABLE_LABELS.get(tbl, tbl),
            'inserted': info['inserted'],
            'failed': info['failed'],
        })

    _log_import(
        'upload', t0,
        rows_inserted=result.get('total_clean', result['total_inserted']),
        rows_failed=result.get('total_corrupted', result['total_failed']),
        files_processed=len(result.get('files', [])),
        tables_affected=result['tables_affected'],
        clinic_breakdown=result.get('clinic_breakdown', {}),
        details={
            'per_table': per_table,
            'total_rows': result.get('total_rows', 0),
            'total_clean': result.get('total_clean', 0),
            'total_corrupted': result.get('total_corrupted', 0),
        },
    )

    return Response(result)


# ── API Key management ──────────────────────────────────────────────────────

def _auth_api_key(request):
    """Return True if request carries a valid API key."""
    key = request.GET.get('api_key') or request.headers.get('Authorization', '').removeprefix('Bearer ').strip()
    return bool(key and ApiKey.objects.filter(key=key).exists())


@api_view(['GET', 'POST'])
def api_keys_view(request):
    if request.method == 'POST':
        body = json.loads(request.body or b'{}')
        label = body.get('label', '')
        key = secrets.token_urlsafe(32)
        obj = ApiKey.objects.create(key=key, label=label)
        return Response({'id': obj.id, 'key': key, 'label': obj.label, 'created_at': obj.created_at.isoformat()})
    # GET — list all keys (masked)
    keys = [
        {'id': k.id, 'label': k.label, 'key_preview': f'...{k.key[-8:]}', 'created_at': k.created_at.isoformat()}
        for k in ApiKey.objects.all()
    ]
    return Response({'keys': keys})


@api_view(['DELETE'])
def api_key_delete_view(request, pk):
    try:
        ApiKey.objects.get(pk=pk).delete()
        return Response({'deleted': pk})
    except ApiKey.DoesNotExist:
        return Response({'error': 'Not found'}, status=404)


@api_view(['GET'])
def api_data_view(request, table_name):
    if not _auth_api_key(request):
        return Response({'error': 'Invalid or missing API key'}, status=401)

    Model = TABLE_MODEL_MAP.get(table_name)
    if not Model:
        return Response({'error': f'Unknown table: {table_name}. Valid: {list(TABLE_MODEL_MAP)}'}, status=404)

    try:
        limit = min(int(request.GET.get('limit', 1000)), 10000)
        offset = int(request.GET.get('offset', 0))
    except ValueError:
        return Response({'error': 'limit/offset must be integers'}, status=400)

    qs = list(Model.objects.all()[offset: offset + limit].values())
    total = Model.objects.count()

    fmt = request.GET.get('format', 'json')
    if fmt == 'csv':
        buf = io.StringIO()
        if qs:
            writer = csv.DictWriter(buf, fieldnames=qs[0].keys())
            writer.writeheader()
            writer.writerows(qs)
        resp = HttpResponse(buf.getvalue(), content_type='text/csv')
        resp['Content-Disposition'] = f'attachment; filename="{table_name}.csv"'
        return resp

    return Response({'table': table_name, 'total': total, 'offset': offset, 'count': len(qs), 'rows': qs})


@api_view(['GET'])
def api_catalog_view(request):
    """GET /api/data/ — list all tables with row counts. No auth required (discovery)."""
    tables = {}
    for name, Model in TABLE_MODEL_MAP.items():
        tables[name] = {
            'label': TABLE_LABELS.get(name, name),
            'rows': Model.objects.count(),
            'endpoint': f'/api/data/{name}/',
        }
    return Response({
        'tables': tables,
        'usage': 'Pass ?api_key=KEY or Authorization: Bearer KEY header',
        'formats': ['json', 'csv'],
        'pagination': '?limit=1000&offset=0 (max 10 000)',
    })


# ── DB Viewer ────────────────────────────────────────────────────────────────

@api_view(['GET'])
def db_table_view(request, table_name):
    """GET /api/db/<table>/ — paginated, sortable, searchable table rows."""
    Model = TABLE_MODEL_MAP.get(table_name)
    if not Model:
        return Response({'error': f'Unknown table: {table_name}'}, status=404)

    qs = Model.objects.all()

    # Clinic filter via CaseClinicMap (works for any table that has case_id)
    clinic = request.GET.get('clinic', '').strip()
    if clinic:
        fields = {f.name for f in Model._meta.get_fields()}
        if 'case_id' in fields:
            clinic_case_ids = CaseClinicMap.objects.filter(
                clinic_name=clinic
            ).values_list('case_id', flat=True)
            qs = qs.filter(case_id__in=clinic_case_ids)

    # Search across text fields
    search = request.GET.get('search', '').strip()
    if search:
        from django.db.models import Q
        text_fields = [
            f.name for f in Model._meta.get_fields()
            if hasattr(f, 'get_internal_type') and f.get_internal_type() in ('CharField', 'TextField')
        ]
        if text_fields:
            q = Q()
            for f in text_fields[:8]:
                q |= Q(**{f'{f}__icontains': search})
            qs = qs.filter(q)

    total = qs.count()

    # Sort
    sort = request.GET.get('sort', 'id')
    direction = request.GET.get('dir', 'asc')
    order = f'-{sort}' if direction == 'desc' else sort
    try:
        qs = qs.order_by(order)
    except Exception:
        qs = qs.order_by('id')

    # Paginate
    try:
        limit = min(int(request.GET.get('limit', 50)), 500)
        offset = int(request.GET.get('offset', 0))
    except ValueError:
        limit, offset = 50, 0

    rows = list(qs.values()[offset: offset + limit])
    return Response({'rows': rows, 'total': total, 'limit': limit, 'offset': offset})


@api_view(['PATCH'])
def db_row_update(request, table_name, pk):
    """PATCH /api/db/<table>/<pk>/ — update fields of a single row."""
    Model = TABLE_MODEL_MAP.get(table_name)
    if not Model:
        return Response({'error': 'Unknown table'}, status=404)
    try:
        obj = Model.objects.get(pk=pk)
    except Model.DoesNotExist:
        return Response({'error': 'Row not found'}, status=404)

    try:
        update_fields = []
        for field, value in request.data.items():
            if field == 'id':
                continue
            try:
                Model._meta.get_field(field)
            except Exception:
                continue
            setattr(obj, field, value if value not in ('', None) else None)
            update_fields.append(field)
        if update_fields:
            obj.save(update_fields=update_fields)
        return Response({'ok': True, 'id': obj.pk})
    except Exception as e:
        return Response({'error': str(e)}, status=400)


@api_view(['DELETE'])
def db_row_delete(request, table_name, pk):
    """DELETE /api/db/<table>/<pk>/ — delete a single row."""
    Model = TABLE_MODEL_MAP.get(table_name)
    if not Model:
        return Response({'error': 'Unknown table'}, status=404)
    try:
        Model.objects.filter(pk=pk).delete()
    except Exception as e:
        return Response({'error': str(e)}, status=400)
    return Response({'ok': True})


# ── Clinics ──────────────────────────────────────────────────────────────────

@api_view(['GET'])
def clinics_view(request):
    """GET /api/clinics/ — list all clinics with stats."""
    clinics = list(Clinic.objects.values(
        'id', 'name', 'clinic_key', 'first_seen', 'last_seen',
        'total_rows', 'clean_rows', 'corrupted_rows', 'files_imported',
    ))
    for c in clinics:
        c['first_seen'] = c['first_seen'].isoformat() if c['first_seen'] else None
        c['last_seen'] = c['last_seen'].isoformat() if c['last_seen'] else None
    return Response({'clinics': clinics})


# ── Error Log ─────────────────────────────────────────────────────────────────

@api_view(['GET', 'POST', 'DELETE'])
def error_log_view(request):
    if request.method == 'POST':
        body = json.loads(request.body or b'{}')
        ErrorLog.objects.create(
            source=body.get('source', 'frontend'),
            level=body.get('level', 'error'),
            message=body.get('message', '')[:2000],
            detail=body.get('detail', {}),
            path=body.get('path', ''),
        )
        return Response({'ok': True})

    if request.method == 'DELETE':
        ErrorLog.objects.all().delete()
        return Response({'ok': True})

    # GET
    try:
        limit = min(int(request.GET.get('limit', 200)), 500)
    except ValueError:
        limit = 200
    source_filter = request.GET.get('source', '')
    qs = ErrorLog.objects.all()
    if source_filter:
        qs = qs.filter(source=source_filter)
    entries = list(qs[:limit].values())
    return Response({'errors': entries, 'total': ErrorLog.objects.count()})
