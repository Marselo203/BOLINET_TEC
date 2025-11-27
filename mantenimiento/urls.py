# mantenimiento/urls.py
from django.urls import path
from . import views

app_name = "mantenimiento"

urlpatterns = [
    path("", views.inventario, name="inventario"),
]
