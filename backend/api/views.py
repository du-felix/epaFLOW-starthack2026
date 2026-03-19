from rest_framework.decorators import api_view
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
