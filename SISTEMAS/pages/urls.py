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
    path("telegram/", views.recipients_list, name="recipients_list"),
    path("telegram/delete/<int:pk>/", views.recipient_delete, name="recipient_delete"),
    path("telegram/edit/<int:pk>/", views.recipient_edit, name="recipient_edit"),
    path("telegram/toggle/<int:pk>/", views.recipient_toggle, name="recipient_toggle"),
    path("telegram/ping/<int:pk>/", views.recipient_ping, name="recipient_ping"),
    
    # QR Pages
    path("qr/", views.qr_generator_view, name="qr_generator"),
    path("qr/history/", views.qr_list_view, name="qr_list_view"),
    path("qr/templates/", views.qr_template_view, name="qr_template_view"),
    path("qr/<int:pk>/edit/", views.qr_edit_view, name="qr_edit_view"),

    # QR APIs
    path("qr/generate/", views.generate_qr_api, name="qr_generate_api"),
    path("qr/list/", views.qr_list_api, name="qr_list_api"),
    path("qr/<int:pk>/update/", views.qr_update_api, name="qr_update_api"),
    path("qr/<int:pk>/delete/", views.qr_delete_api, name="qr_delete_api"),
    
    path("qr/template/", views.qr_template_api, name="qr_template_api"),
    path("qr/template/<int:pk>/delete/", views.delete_qr_template_api, name="delete_qr_template_api"),

]

 