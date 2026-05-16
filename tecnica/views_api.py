# tecnica/views_api.py
"""
API Views for AJAX endpoints
Handles search requests and modal form rendering
"""

from django.http import JsonResponse
from django.template.loader import render_to_string
from django.views.decorators.http import require_http_methods
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404
from django.db.models import Q

from .models import UbicacionTecnica, EquipoTecnica, Mantenimiento, MantenimientoTecnicos
from tecnica.region_scope import (
    filter_equipo_qs,
    filter_mantenimiento_qs,
    filter_regiones_qs,
    filter_area_qs,
    filter_responsables_qs,
    filter_ubicacion_qs,
    ensure_equipo_visible,
)
from core.models import Regiones, Area, Responsables
from django.contrib.auth.models import User
from .forms import (
    UbicacionTecnicaForm, EquipoForm, MantenimientoForm,
    MantenimientoTecnicosForm, RegionesForm, AreaForm, ResponsablesForm,
    TecnicoEditForm
)


# ============================================
# Search Endpoints (for advanced selects)
# ============================================

@login_required
@require_http_methods(["GET"])
def ubicacion_search_ajax(request):
    """Search ubicaciones for advanced select"""
    query = request.GET.get('q', '').strip()
    
    ubicaciones = filter_ubicacion_qs(UbicacionTecnica.objects.all(), request.user)
    
    if query:
        ubicaciones = ubicaciones.filter(
            Q(nombre__icontains=query) | Q(locacion__icontains=query)
        )
    
    ubicaciones = ubicaciones[:20]  # Limit results
    
    results = [
        {'id': ub.id, 'text': f"{ub.nombre} - {ub.locacion}"}
        for ub in ubicaciones
    ]
    
    return JsonResponse({'results': results})


@login_required
@require_http_methods(["GET"])
def equipo_search_ajax(request):
    """Search equipos for advanced select"""
    query = request.GET.get('q', '').strip()
    
    equipos = filter_equipo_qs(
        EquipoTecnica.objects.select_related('ubicacion', 'region'),
        request.user,
    )
    
    if query:
        equipos = equipos.filter(
            Q(nombre__icontains=query) |
            Q(marca__icontains=query) |
            Q(modelo__icontains=query) |
            Q(codigo__icontains=query) |
            Q(serie__icontains=query)
        )
    
    equipos = equipos[:20]
    
    results = [
        {
            'id': eq.id,
            'text': f"{eq.nombre} - {eq.marca} {eq.modelo}" + 
                   (f" ({eq.codigo})" if eq.codigo else "")
        }
        for eq in equipos
    ]
    
    return JsonResponse({'results': results})


@login_required
@require_http_methods(["GET"])
def tecnico_search_ajax(request):
    """Search technicians (Técnicos group) for multi-select picker"""
    query = request.GET.get('q', '').strip()

    tecnicos = User.objects.filter(
        groups__name='Técnicos',
        is_active=True
    ).order_by('first_name', 'last_name')

    if query:
        tecnicos = tecnicos.filter(
            Q(first_name__icontains=query) |
            Q(last_name__icontains=query) |
            Q(username__icontains=query)
        )

    tecnicos = tecnicos[:20]

    results = [
        {
            'id': u.id,
            'text': u.get_full_name() or u.username,
            'username': u.username,
        }
        for u in tecnicos
    ]

    return JsonResponse({'results': results})


@login_required
@require_http_methods(["GET"])
def mantenimiento_search_ajax(request):
    """Search mantenimientos for advanced select"""
    query = request.GET.get('q', '').strip()
    
    mantenimientos = filter_mantenimiento_qs(
        Mantenimiento.objects.select_related('equipo'),
        request.user,
    )
    
    if query:
        mantenimientos = mantenimientos.filter(
            Q(id__icontains=query) |
            Q(equipo__nombre__icontains=query) |
            Q(tipo_mantenimiento__icontains=query)
        )
    
    mantenimientos = mantenimientos[:20]
    
    results = [
        {
            'id': mant.id,
            'text': f"#{mant.id} - {mant.equipo.nombre} ({mant.tipo_mantenimiento})"
        }
        for mant in mantenimientos
    ]
    
    return JsonResponse({'results': results})


@login_required
@require_http_methods(["GET"])
def region_search_ajax(request):
    """Search regiones for advanced select"""
    query = request.GET.get('q', '').strip()
    
    regiones = filter_regiones_qs(Regiones.objects.filter(activo=True), request.user)
    
    if query:
        regiones = regiones.filter(
            Q(nombre__icontains=query) | Q(codigo__icontains=query)
        )
    
    regiones = regiones[:20]
    
    results = [
        {'id': reg.pk, 'text': reg.nombre}
        for reg in regiones
    ]
    
    return JsonResponse({'results': results})


@login_required
@require_http_methods(["GET"])
def area_search_ajax(request):
    """Search areas for advanced select"""
    query = request.GET.get('q', '').strip()
    region_id = request.GET.get('region_id')
    
    areas = filter_area_qs(Area.objects.select_related('region'), request.user)
    
    if region_id:
        areas = areas.filter(region_id=region_id)
    
    if query:
        areas = areas.filter(
            Q(nombre__icontains=query) | Q(codigo__icontains=query)
        )
    
    areas = areas[:20]
    
    results = [
        {'id': area.pk, 'text': f"{area.nombre} ({area.region.nombre})"}
        for area in areas
    ]
    
    return JsonResponse({'results': results})


@login_required
@require_http_methods(["GET"])
def responsable_search_ajax(request):
    """Search responsables for advanced select"""
    query = request.GET.get('q', '').strip()
    
    responsables = filter_responsables_qs(
        Responsables.objects.select_related('region'),
        request.user,
    )
    
    if query:
        responsables = responsables.filter(
            Q(nombre__icontains=query)
            | Q(cedula__icontains=query)
            | Q(cargo__icontains=query)
            | Q(area__icontains=query)
        )
    
    responsables = responsables[:20]
    
    results = [
        {
            'id': resp.pk,
            'text': (resp.nombre or '').strip() +
                   (f" ({resp.region.nombre})" if resp.region else "")
        }
        for resp in responsables
    ]
    
    return JsonResponse({'results': results})


# ============================================
# Modal Form Endpoints
# ============================================

@login_required
def modal_ubicacion_form(request, pk=None):
    """Handle ubicacion create/edit in modal"""
    if pk:
        ubicacion = get_object_or_404(
            filter_ubicacion_qs(UbicacionTecnica.objects.all(), request.user),
            pk=pk,
        )
        form = UbicacionTecnicaForm(instance=ubicacion)
        title = "Editar Ubicación"
    else:
        ubicacion = None
        form = UbicacionTecnicaForm()
        title = "Nueva Ubicación"
    
    if request.method == 'POST':
        form = UbicacionTecnicaForm(request.POST, instance=ubicacion)
        if form.is_valid():
            obj = form.save()
            return JsonResponse({
                'success': True,
                'id': obj.id,
                'text': str(obj),
                'message': 'Ubicación guardada exitosamente'
            })
        else:
            return JsonResponse({
                'success': False,
                'errors': form.errors,
                'message': 'Por favor corrija los errores'
            })
    
    # Return HTML for modal
    html = render_to_string('tecnica/components/modal_form.html', {
        'form': form,
        'form_action': request.path,
        'object': ubicacion,
    }, request=request)
    
    return JsonResponse({'html': html})


@login_required
def modal_region_form(request, pk=None):
    """Handle region create/edit in modal"""
    if pk:
        region = get_object_or_404(
            filter_regiones_qs(Regiones.objects.all(), request.user),
            pk=pk,
        )
        form = RegionesForm(instance=region)
        title = "Editar Región"
    else:
        region = None
        form = RegionesForm()
        title = "Nueva Región"
    
    if request.method == 'POST':
        form = RegionesForm(request.POST, instance=region)
        if form.is_valid():
            obj = form.save()
            return JsonResponse({
                'success': True,
                'id': obj.id,
                'text': obj.nombre,
                'message': 'Región guardada exitosamente'
            })
        else:
            return JsonResponse({
                'success': False,
                'errors': form.errors,
                'message': 'Por favor corrija los errores'
            })
    
    html = render_to_string('tecnica/components/modal_form.html', {
        'form': form,
        'form_action': request.path,
        'object': region,
    }, request=request)
    
    return JsonResponse({'html': html})


@login_required
def modal_area_form(request, pk=None):
    """Handle area create/edit in modal"""
    if pk:
        area = get_object_or_404(
            filter_area_qs(Area.objects.select_related('region'), request.user),
            pk=pk,
        )
        form = AreaForm(instance=area)
        title = "Editar Área"
    else:
        area = None
        form = AreaForm()
        title = "Nueva Área"
    
    if request.method == 'POST':
        form = AreaForm(request.POST, instance=area)
        if form.is_valid():
            obj = form.save()
            return JsonResponse({
                'success': True,
                'id': obj.id,
                'text': f"{obj.nombre} ({obj.region.nombre})",
                'message': 'Área guardada exitosamente'
            })
        else:
            return JsonResponse({
                'success': False,
                'errors': form.errors,
                'message': 'Por favor corrija los errores'
            })
    
    html = render_to_string('tecnica/components/modal_form.html', {
        'form': form,
        'form_action': request.path,
        'object': area,
    }, request=request)
    
    return JsonResponse({'html': html})


@login_required
def modal_responsable_form(request, pk=None):
    """Handle responsable create/edit in modal"""
    if pk:
        responsable = get_object_or_404(
            filter_responsables_qs(Responsables.objects.all(), request.user),
            pk=pk,
        )
        form = ResponsablesForm(instance=responsable)
        title = "Editar Responsable"
    else:
        responsable = None
        form = ResponsablesForm()
        title = "Nuevo Responsable"
    
    if request.method == 'POST':
        form = ResponsablesForm(request.POST, instance=responsable)
        if form.is_valid():
            obj = form.save()
            return JsonResponse({
                'success': True,
                'id': obj.id,
                'text': (obj.nombre or '').strip(),
                'message': 'Responsable guardado exitosamente'
            })
        else:
            return JsonResponse({
                'success': False,
                'errors': form.errors,
                'message': 'Por favor corrija los errores'
            })
    
    html = render_to_string('tecnica/components/modal_form.html', {
        'form': form,
        'form_action': request.path,
        'object': responsable,
    }, request=request)
    
    return JsonResponse({'html': html})


@login_required
def modal_equipo_form(request, pk=None):
    """Handle equipo create/edit in modal"""
    if pk:
        equipo = get_object_or_404(EquipoTecnica, pk=pk)
        ensure_equipo_visible(request.user, equipo)
        form = EquipoForm(instance=equipo, user=request.user)
        title = "Editar Equipo"
    else:
        equipo = None
        form = EquipoForm(user=request.user)
        title = "Nuevo Equipo"
    
    if request.method == 'POST':
        form = EquipoForm(request.POST, request.FILES, instance=equipo, user=request.user)
        if form.is_valid():
            obj = form.save()
            return JsonResponse({
                'success': True,
                'id': obj.pk,
                'text': f"{obj.nombre} - {obj.marca} {obj.modelo}",
                'message': 'Equipo guardado exitosamente'
            })
        else:
            return JsonResponse({
                'success': False,
                'errors': form.errors,
                'message': 'Por favor corrija los errores'
            })
    
    html = render_to_string('tecnica/components/modal_form.html', {
        'form': form,
        'form_action': request.path,
        'object': equipo,
    }, request=request)
    
    return JsonResponse({'html': html})


@login_required
def modal_tecnico_form(request, pk):
    """Handle technician edit in modal"""
    tecnico = get_object_or_404(User, pk=pk)
    
    # Security check: ensure user is in Tecnicos group
    if not tecnico.groups.filter(name='Técnicos').exists():
        return JsonResponse({'success': False, 'message': 'El usuario no es técnico'}, status=403)

    if request.method == 'POST':
        form = TecnicoEditForm(request.POST, instance=tecnico)
        if form.is_valid():
            user = form.save()
            return JsonResponse({
                'success': True,
                'id': user.id,
                'text': f"{user.first_name} {user.last_name}",
                'message': 'Técnico actualizado exitosamente'
            })
        else:
             return JsonResponse({
                'success': False,
                'errors': form.errors,
                'message': 'Por favor corrija los errores'
            })
    else:
        form = TecnicoEditForm(instance=tecnico)
    
    html = render_to_string('tecnica/components/modal_form.html', {
        'form': form,
        'form_action': request.path,
        'object': tecnico,
    }, request=request)
    
    return JsonResponse({'html': html})


@login_required
@require_http_methods(["POST"])
def api_tecnico_delete(request, pk):
    """Logical delete of technician (is_active=False)"""
    tecnico = get_object_or_404(User, pk=pk)
    
    # Security check
    if not tecnico.groups.filter(name='Técnicos').exists():
        return JsonResponse({'success': False, 'message': 'El usuario no es técnico'}, status=403)
        
    tecnico.is_active = False
    tecnico.save()
    
    return JsonResponse({
        'success': True,
        'message': f'Técnico {tecnico.username} desactivado exitosamente'
    })
