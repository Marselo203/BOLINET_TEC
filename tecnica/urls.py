from django.urls import path
from . import views

app_name = 'tecnica'

urlpatterns = [
    path('portal/', views.redirect_portal, name='portal'),
    
    # Rutas para Jefe
    path('jefe/dashboard/', views.jefe_dashboard, name='jefe_dashboard'),
    path('jefe/usuarios/crear/', views.crear_usuario_tecnico, name='crear_usuario_tecnico'),
    path('jefe/mantenimiento/programar/', views.programar_mantenimiento, name='programar_mantenimiento'),
    path('jefe/mantenimiento/<int:pk>/', views.detalle_mantenimiento, name='detalle_mantenimiento'),
    path('jefe/mantenimiento/<int:pk>/editar/', views.editar_mantenimiento, name='editar_mantenimiento'),
    
    # Rutas para Inventario (Jefe)
    path('jefe/inventario/', views.inventario_list, name='inventario_list'),
    path('jefe/inventario/crear/', views.crear_equipo, name='crear_equipo'),
    path('jefe/inventario/<int:pk>/editar/', views.editar_equipo, name='editar_equipo'),
    path('jefe/inventario/<int:pk>/eliminar/', views.eliminar_equipo, name='eliminar_equipo'),

    # Technician Inventory URLs
    path('tecnico/inventario/', views.tecnico_inventario_list, name='tecnico_inventario_list'),
    path('tecnico/inventario/crear/', views.tecnico_crear_equipo, name='tecnico_crear_equipo'),
    path('tecnico/inventario/<int:pk>/editar/', views.tecnico_editar_equipo, name='tecnico_editar_equipo'),
    path('tecnico/inventario/<int:pk>/eliminar/', views.tecnico_eliminar_equipo, name='tecnico_eliminar_equipo'),
    
    # Rutas para Técnico
    path('tecnico/dashboard/', views.tecnico_dashboard, name='tecnico_dashboard'),
    path('tecnico/mantenimiento/<int:pk>/llenar/', views.llenar_mantenimiento, name='llenar_mantenimiento'),
]
