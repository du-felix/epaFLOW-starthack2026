import time

from django.utils import timezone
from rest_framework.decorators import api_view
from rest_framework.response import Response

from .models import (
    CaseData, ImportAcData, ImportDevice1HzMotionData,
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

    return Response({
        'logs': data,
        'summary': {
            'total_runs': len(data),
            'total_inserted': total_inserted,
            'total_failed': total_failed,
            'run_type_counts': run_type_counts,
        },
    })
