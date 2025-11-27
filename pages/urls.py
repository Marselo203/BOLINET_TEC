#pages/urls.py
from django.urls import path
from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("reportes/ventas/", views.reportes_ventas, name="reportes_ventas"),
    path("reportes/toner/", views.reportes_toner, name="reportes_toner"),
    path("sims/", views.reportes_sims, name="reportes_sims"),
    path("reportes/extra/", views.reportes_extra, name="reportes_extra"),  # renómbralo luego
    path("inventario/", views.inventario, name="inventario"),  # ✅ nueva ruta

]

 