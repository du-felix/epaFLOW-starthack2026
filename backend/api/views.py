from django.http import HttpResponse
from rest_framework.decorators import api_view, parser_classes
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response

from .models import (
    CaseData, ImportAcData, ImportDevice1HzMotionData,
    ImportDeviceMotionData, ImportIcd10Data, ImportLabsData,
    ImportMedicationInpatientData, ImportNursingDailyReportsData,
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


@api_view(['GET'])
def health_check(request):
    return Response({'status': 'ok'})


@api_view(['POST'])
def run_pipeline(request):
    """Run the full data harmonization pipeline across all source files."""
    from .ingestion.pipeline import run_pipeline as execute
    results = execute()
    return Response(results)


@api_view(['POST'])
def run_verification(request):
    """Run pipeline on clean files only and compare DB against source."""
    from .ingestion.pipeline import run_verification as execute
    results = execute()
    return Response(results)


@api_view(['POST'])
def run_cross_validation(request):
    """Cross-validate the current DB: ground truth, joins, integrity, sanity."""
    from .ingestion.pipeline import run_cross_validation as execute
    results = execute()
    return Response(results)


@api_view(['POST'])
def run_roundtrip_test(request):
    """Generate clean→corrupt→pipeline→compare round-trip verification."""
    from .ingestion.roundtrip_test import run_roundtrip_test as execute
    results = execute()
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
def llm_status(request):
    """Check if local LLM (Ollama) is available."""
    from .ingestion.llm_service import is_available, _get_model
    available = is_available()
    return Response({
        'available': available,
        'model': _get_model() if available else None,
    })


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
