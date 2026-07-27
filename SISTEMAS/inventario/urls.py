# inventario/urls.py
from django.urls import path
from . import views

app_name = "inventario"

urlpatterns = [
    path("", views.panel, name="panel"),

    # Sucursales
    path("sucursales/", views.sucursal_list, name="sucursal_list"),
    path("sucursales/crear/", views.sucursal_create, name="sucursal_create"),
    path("sucursales/<int:pk>/editar/", views.sucursal_update, name="sucursal_update"),
    path("sucursales/<int:pk>/eliminar/", views.sucursal_delete, name="sucursal_delete"),

    # Ubicaciones
    path("ubicaciones/", views.ubicacion_list, name="ubicacion_list"),
    path("ubicaciones/crear/", views.ubicacion_create, name="ubicacion_create"),
    path("ubicaciones/<int:pk>/editar/", views.ubicacion_update, name="ubicacion_update"),
    path("ubicaciones/<int:pk>/eliminar/", views.ubicacion_delete, name="ubicacion_delete"),

    # Categorías de componente
    path("categorias/", views.categoria_list, name="categoria_list"),
    path("categorias/crear/", views.categoria_create, name="categoria_create"),
    path("categorias/<int:pk>/editar/", views.categoria_update, name="categoria_update"),
    path("categorias/<int:pk>/eliminar/", views.categoria_delete, name="categoria_delete"),

    # Equipos (PCs)
    path("equipos/", views.equipo_list, name="equipo_list"),
    path("equipos/crear/", views.equipo_create, name="equipo_create"),
    path("equipos/<int:pk>/editar/", views.equipo_update, name="equipo_update"),
    path("equipos/<int:pk>/eliminar/", views.equipo_delete, name="equipo_delete"),

    # Componentes
    path("componentes/", views.componente_list, name="componente_list"),
    path("componentes/crear/", views.componente_create, name="componente_create"),
    path("componentes/<int:pk>/editar/", views.componente_update, name="componente_update"),
    path("componentes/<int:pk>/eliminar/", views.componente_delete, name="componente_delete"),

    # Movimientos (bitácora de cambios)
    path("movimientos/", views.movimiento_list, name="movimiento_list"),
]
