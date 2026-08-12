# mantenimiento/urls.py
from django.urls import path
from django.views.generic import RedirectView
from . import views

app_name = "mantenimiento"

urlpatterns = [
    path("", RedirectView.as_view(pattern_name="mantenimiento:mantenimiento_list", permanent=False), name="inventario"),

    # Registro de mantenimientos (polimórfico)
    path("registros/", views.mantenimiento_list, name="mantenimiento_list"),
    path("registros/crear/", views.mantenimiento_create, name="mantenimiento_create"),
    path("registros/<int:pk>/editar/", views.mantenimiento_update, name="mantenimiento_update"),
    path("registros/<int:pk>/eliminar/", views.mantenimiento_delete, name="mantenimiento_delete"),
    path("registros/<int:pk>/", views.mantenimiento_detalle, name="mantenimiento_detalle"),
    path("registros/<int:pk>/pdf/", views.mantenimiento_exportar_pdf, name="mantenimiento_exportar_pdf"),
    path("registros/<int:pk>/realizar/", views.mantenimiento_realizar, name="mantenimiento_realizar"),
    path("registros/<int:pk>/siguiente/", views.programar_siguiente, name="programar_siguiente"),
    path("registros/reporte/<str:formato>/", views.mantenimiento_reporte, name="mantenimiento_reporte"),
    path("registros/equipo/<str:modelo>/<int:pk>/", views.equipo_historial, name="equipo_historial"),
]
