from django.urls import path

from . import views

urlpatterns = [
    path('health/', views.health_check),
    path('pipeline/', views.run_pipeline),
    path('verify/', views.run_verification),
    path('stats/', views.db_stats),
    path('cross-validate/', views.run_cross_validation),
    path('roundtrip/', views.run_roundtrip_test),
    path('import-logs/', views.import_logs),
    path('accuracy-test/', views.run_accuracy_test),
    path('clinic-harmonize/', views.run_clinic_harmonization),
    path('llm/status/', views.llm_status),
    path('llm/nursing/', views.llm_nursing_analysis),
    path('llm/anomalies/', views.llm_anomaly_detection),
    # Upload → Normalize → Flag → Edit → Export workflow
    path('upload-normalize/', views.upload_normalize),
    path('edit-row/', views.edit_row_view),
    path('bulk-edit/', views.bulk_edit_view),
    path('export-clean/<str:session_id>/<str:table_name>/', views.export_clean),
    path('export-clinic/<str:session_id>/<str:clinic_name>/', views.export_clinic_zip_view),
    path('export-mega/<str:session_id>/', views.export_mega_view),
    path('export-sqlite/<str:session_id>/', views.export_sqlite_view),
    path('export-sqlite/<str:session_id>/<str:clinic_name>/', views.export_sqlite_view),
    path('validate/', views.run_validation_view),
    path('reflag/', views.reflag_view),
    path('session/<str:session_id>/', views.session_view),
    path('update-mapping/', views.update_mapping_view),
    path('export-mapped/<str:session_id>/<str:table_name>/', views.export_mapped),
    path('fields/<str:table_name>/', views.available_fields_view),
    path('save-to-db/', views.save_to_db_view),
    path('export-sqlite/<str:session_id>/', views.export_sqlite_view),
    # API key management + external data access
    path('keys/', views.api_keys_view),
    path('data/', views.api_catalog_view),
    path('data/<str:table_name>/', views.api_data_view),
    path('db/<str:table_name>/', views.db_table_view),
    path('db/<str:table_name>/<int:pk>/', views.db_row_update),
    path('db-delete/<str:table_name>/<int:pk>/', views.db_row_delete),
    path('error-log/', views.error_log_view),
    path('clinics/', views.clinics_view),
]
