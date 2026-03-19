from django.urls import path

from . import views

urlpatterns = [
    path('health/', views.health_check),
    path('pipeline/', views.run_pipeline),
    path('verify/', views.run_verification),
    path('stats/', views.db_stats),
    path('cross-validate/', views.run_cross_validation),
    path('roundtrip/', views.run_roundtrip_test),
    path('clinic-harmonize/', views.run_clinic_harmonization),
]
