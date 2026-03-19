from django.urls import path

from . import views

urlpatterns = [
    path('health/', views.health_check),
    path('pipeline/', views.run_pipeline),
    path('verify/', views.run_verification),
    path('stats/', views.db_stats),
    path('cross-validate/', views.run_cross_validation),
    path('roundtrip/', views.run_roundtrip_test),
    path('accuracy-test/', views.run_accuracy_test),
    path('clinic-harmonize/', views.run_clinic_harmonization),
    path('llm/status/', views.llm_status),
    path('llm/nursing/', views.llm_nursing_analysis),
    path('llm/anomalies/', views.llm_anomaly_detection),
]
