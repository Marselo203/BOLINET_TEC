#sims/urls.py
from django.urls import path
from . import views

app_name = "sims"

urlpatterns = [
    path("", views.sims_home, name="home"),  # UI del módulo
    path("start/entel/", views.sims_start_entel, name="start_entel"),
    path("start/tigo/", views.sims_start_tigo, name="start_tigo"),
    path("progreso/<uuid:job_id>/", views.sims_progress, name="progress"),
    path('export_to_excel/', views.export_to_excel, name='export_to_excel'),  # Asegúrate de incluir esta línea
    path("reportes/", views.reportes_sims, name="reportes"),
]
