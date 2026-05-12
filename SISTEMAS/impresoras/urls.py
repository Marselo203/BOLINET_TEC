# impresoras/urls.py
from django.urls import path
from . import views

app_name = "impresoras"

urlpatterns = [
    # Dashboard / Panel
    path("panel/", views.panel, name="panel"),

    # CRUD Impresoras
    path("impresoras/", views.impresora_list, name="impresora_list"),
    path("impresoras/crear/", views.impresora_create, name="impresora_create"),
    path("impresoras/<int:pk>/editar/", views.impresora_update, name="impresora_update"),
    path("impresoras/<int:pk>/eliminar/", views.impresora_delete, name="impresora_delete"),

    # CRUD Proveedores
    path("proveedores/", views.proveedor_list, name="proveedor_list"),
    path("proveedores/crear/", views.proveedor_create, name="proveedor_create"),
    path("proveedores/<int:pk>/editar/", views.proveedor_update, name="proveedor_update"),
    path("proveedores/<int:pk>/eliminar/", views.proveedor_delete, name="proveedor_delete"),

    # CRUD Toneres/Tintas
    path("toneres/", views.toner_list, name="toner_list"),
    path("toneres/crear/", views.toner_create, name="toner_create"),
    path("toneres/<int:pk>/editar/", views.toner_update, name="toner_update"),
    path("toneres/<int:pk>/eliminar/", views.toner_delete, name="toner_delete"),

    # Movimientos (Entradas/Salidas)
    path("movimientos/", views.movimiento_list, name="movimiento_list"),
    path("movimientos/entrada/", views.movimiento_entrada, name="movimiento_entrada"),
    path("movimientos/salida/", views.movimiento_salida, name="movimiento_salida"),
    path("movimientos/<int:pk>/editar/", views.movimiento_update, name="movimiento_update"),
    path("movimientos/<int:pk>/eliminar/", views.movimiento_delete, name="movimiento_delete"),
]
