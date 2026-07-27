from django.urls import path
from . import views
from . import views_api
from . import views_pdf

app_name = 'tecnica'

urlpatterns = [
    path('', views.redirect_portal, name='index'),
    path('portal/', views.redirect_portal, name='portal'),
    
    # Rutas para Jefe
    path('jefe/dashboard/', views.jefe_dashboard, name='jefe_dashboard'),
    path('jefe/usuarios/', views.tecnico_list, name='tecnico_list'),
    path('jefe/usuarios/crear/', views.crear_usuario_tecnico, name='crear_usuario_tecnico'),
    path('jefe/usuarios/<int:pk>/editar/', views.tecnico_edit, name='tecnico_edit'),
    path('jefe/usuarios/<int:pk>/eliminar/', views.tecnico_delete, name='tecnico_delete'),
    path('jefe/mantenimiento/programar/', views.programar_mantenimiento, name='programar_mantenimiento'),
    path('jefe/mantenimiento/<int:pk>/', views.detalle_mantenimiento, name='detalle_mantenimiento'),
    path('jefe/mantenimiento/<int:pk>/editar/', views.editar_mantenimiento, name='editar_mantenimiento'),
    path('jefe/mantenimiento/<int:pk>/eliminar/', views.eliminar_mantenimiento, name='eliminar_mantenimiento'),
    path('jefe/mantenimiento/<int:pk>/revisar/', views.revisar_mantenimiento, name='revisar_mantenimiento'),
    path('jefe/mantenimiento/<int:pk>/pdf/', views_pdf.exportar_mantenimiento_pdf, name='exportar_mantenimiento_pdf'),

    # Rutas para Inventario (Jefe)
    path('jefe/inventario/', views.inventario_list, name='inventario_list'),
    path('jefe/inventario/crear/', views.crear_equipo, name='crear_equipo'),
    path('jefe/inventario/<int:pk>/', views.detalle_equipo, name='detalle_equipo'),
    path('jefe/inventario/<int:pk>/editar/', views.editar_equipo, name='editar_equipo'),
    path('jefe/inventario/<int:pk>/eliminar/', views.eliminar_equipo, name='eliminar_equipo'),

    # Technician Inventory URLs
    path('tecnico/inventario/', views.tecnico_inventario_list, name='tecnico_inventario_list'),
    path('tecnico/inventario/crear/', views.tecnico_crear_equipo, name='tecnico_crear_equipo'),
    path('tecnico/inventario/<int:pk>/', views.detalle_equipo, name='tecnico_detalle_equipo'),
    path('tecnico/inventario/<int:pk>/editar/', views.tecnico_editar_equipo, name='tecnico_editar_equipo'),
    path('tecnico/inventario/<int:pk>/eliminar/', views.tecnico_eliminar_equipo, name='tecnico_eliminar_equipo'),
    path('tecnico/inventario/<int:pk>/mantenimiento/correctivo/', views.tecnico_crear_mantenimiento_correctivo, name='tecnico_crear_mantenimiento_correctivo'),
    path('tecnico/inventario/<int:pk>/mantenimiento/programar/', views.tecnico_programar_mantenimiento, name='tecnico_programar_mantenimiento'),
    
    # Rutas para Técnico
    path('tecnico/dashboard/', views.tecnico_dashboard, name='tecnico_dashboard'),
    path('tecnico/mantenimiento/<int:pk>/llenar/', views.llenar_mantenimiento, name='llenar_mantenimiento'),
    path('tecnico/mantenimiento/siguiente-preventivo/', views.tecnico_opcional_siguiente_preventivo, name='opcional_siguiente_preventivo'),
    
    # ============================================
    # Ubicacion CRUD Routes
    # ============================================
    path('ubicaciones/', views.ubicacion_list, name='ubicacion_list'),
    path('ubicaciones/crear/', views.ubicacion_create, name='ubicacion_create'),
    path('ubicaciones/<int:pk>/editar/', views.ubicacion_update, name='ubicacion_update'),
    path('ubicaciones/<int:pk>/eliminar/', views.ubicacion_delete, name='ubicacion_delete'),

    # ============================================
    # Asignaciones (MantenimientoTecnicos) Routes
    # ============================================
    path('asignaciones/', views.AsignacionListView.as_view(), name='asignacion_list'),
    path('asignaciones/crear/', views.AsignacionCreateView.as_view(), name='asignacion_create'),
    path('asignaciones/<int:pk>/editar/', views.AsignacionUpdateView.as_view(), name='asignacion_update'),
    path('asignaciones/<int:pk>/eliminar/', views.AsignacionDeleteView.as_view(), name='asignacion_delete'),
    
    # ============================================
    # API Endpoints for AJAX Search
    # ============================================
    path('api/search/ubicacion/', views_api.ubicacion_search_ajax, name='ubicacion_search_ajax'),
    path('api/search/equipo/', views_api.equipo_search_ajax, name='equipo_search_ajax'),
    path('api/search/tecnico/', views_api.tecnico_search_ajax, name='tecnico_search_ajax'),
    path('api/search/mantenimiento/', views_api.mantenimiento_search_ajax, name='mantenimiento_search_ajax'),
    path('api/search/region/', views_api.region_search_ajax, name='region_search_ajax'),
    path('api/search/area/', views_api.area_search_ajax, name='area_search_ajax'),
    path('api/search/responsable/', views_api.responsable_search_ajax, name='responsable_search_ajax'),
    
    # ============================================
    # API Endpoints for Modal Forms
    # ============================================
    path('api/modal/ubicacion/', views_api.modal_ubicacion_form, name='modal_ubicacion_form'),
    path('api/modal/ubicacion/<int:pk>/', views_api.modal_ubicacion_form, name='modal_ubicacion_edit'),
    path('api/modal/region/', views_api.modal_region_form, name='modal_region_form'),
    path('api/modal/region/<int:pk>/', views_api.modal_region_form, name='modal_region_edit'),
    path('api/modal/area/', views_api.modal_area_form, name='modal_area_form'),
    path('api/modal/area/<int:pk>/', views_api.modal_area_form, name='modal_area_edit'),
    path('api/modal/responsable/', views_api.modal_responsable_form, name='modal_responsable_form'),
    path('api/modal/responsable/<int:pk>/', views_api.modal_responsable_form, name='modal_responsable_edit'),
    path('api/modal/equipo/', views_api.modal_equipo_form, name='modal_equipo_form'),
    path('api/modal/equipo/<int:pk>/', views_api.modal_equipo_form, name='modal_equipo_edit'),
    
    # ============================================
    # Informes de Turno Routes
    # ============================================
    path('tecnico/informes/', views.InformeTurnoListView.as_view(), name='informe_list'),
    path('tecnico/informes/crear/', views.InformeTurnoCreateView.as_view(), name='informe_create'),
    path('tecnico/informes/<int:pk>/editar/', views.InformeTurnoUpdateView.as_view(), name='informe_editar'),
    path('tecnico/informes/<int:pk>/', views.InformeTurnoDetailView.as_view(), name='informe_detalle'),
]
