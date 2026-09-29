#sims/urls.py
from django.urls import path
from . import views

app_name = "sims"

urlpatterns = [
    path("", views.sims_home, name="home"),  # UI del módulo
    path("start/entel/", views.sims_start_entel, name="start_entel"),
    path("start/tigo/", views.sims_start_tigo, name="start_tigo"),
    path("start/axs/", views.sims_start_axs, name="start_axs"),
    path("progreso/<uuid:job_id>/", views.sims_progress, name="progress"),
    path('export_to_excel/', views.export_to_excel, name='export_to_excel'),  # Asegúrate de incluir esta línea
    path("reportes/", views.reportes_sims, name="reportes"),

    # CRUD de líneas SIM
    path("lineas/", views.sims_list, name="sims_list"),
    path("lineas/crear/", views.sims_create, name="sims_create"),
    path("lineas/<int:pk>/editar/", views.sims_update, name="sims_update"),
    path("lineas/<int:pk>/eliminar/", views.sims_delete, name="sims_delete"),

    # CRUD de dispositivos
    path("dispositivos/", views.dispositivos_list, name="dispositivos_list"),
    path("dispositivos/<str:tipo>/crear/", views.dispositivo_create, name="dispositivo_create"),
    path("dispositivos/<str:tipo>/<int:pk>/editar/", views.dispositivo_update, name="dispositivo_update"),
    path("dispositivos/<str:tipo>/<int:pk>/eliminar/", views.dispositivo_delete, name="dispositivo_delete"),
]
