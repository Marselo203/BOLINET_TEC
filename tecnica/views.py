from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.models import Group, User
import logging

from .models import Mantenimiento
from .forms import MantenimientoForm, MantenimientoTecnicoForm, TecnicoCreationForm
from .forms import TecnicoEditForm
from django.http import JsonResponse, HttpResponseBadRequest
from django.db.models import Q
from django.views.generic import ListView, CreateView, UpdateView, DeleteView
from django.urls import reverse_lazy
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from .models import Mantenimiento, MantenimientoTecnicos
from .forms import MantenimientoForm, MantenimientoTecnicoForm, TecnicoCreationForm, MantenimientoTecnicosForm

EQUIPO_SEARCH_FIELDS = [
    "nombre",
    "codigo",
    "serie",
    "modelo",
    "marca",
    "categoria",
    "estado_equipo",
    "ubicacion__nombre",
    "region__nombre",
    "responsable__nombre",
    # Si tienes más campos útiles, agrégalos aquí:
    # "area__nombre",
]

def build_multi_term_search(q: str, fields: list[str]) -> Q:
    """
    - Divide q por espacios
    - Para cada término: OR entre campos
    - Para todos los términos: AND
    Resultado: cada palabra debe aparecer en alguna columna.
    """
    terms = [t.strip() for t in (q or "").split() if t.strip()]
    if not terms:
        return Q()

    final_q = Q()
    for term in terms:
        term_q = Q()
        for f in fields:
            term_q |= Q(**{f"{f}__icontains": term})
        final_q &= term_q
    return final_q

logger = logging.getLogger(__name__)

def is_sistemas(user):
    return user.is_superuser or user.groups.filter(name='Sistemas').exists()

def is_jefe(user):
    return is_sistemas(user) or user.groups.filter(name='Jefe de Técnica').exists()

def is_tecnico(user):
    return is_sistemas(user) or user.groups.filter(name='Técnicos').exists()

@login_required
def redirect_portal(request):
    logger.info("Entré a la vista redirect_portal con el usuario %s", request.user)
    # Prioritize Jefe dashboard if user has both roles
    if is_jefe(request.user):
        return redirect('tecnica:jefe_dashboard')
    elif is_tecnico(request.user):
        return redirect('tecnica:tecnico_dashboard')
    else:
        # Fallback or error page if user has no group
        return redirect('home') 

@login_required
@user_passes_test(is_jefe)
def jefe_dashboard(request):
    logger.info("Entré a la vista jefe_dashboard con el usuario %s", request.user)
    mantenimientos = Mantenimiento.objects.select_related(
        'equipo', 'usuario_jefe'
    ).prefetch_related('tecnicos_asignados').order_by('-fecha_asignada')

    # Search filter
    q = request.GET.get('q', '').strip()
    if q:
        mantenimientos = mantenimientos.filter(
            Q(id__icontains=q) |
            Q(equipo__nombre__icontains=q) |
            Q(equipo__codigo__icontains=q) |
            Q(tecnicos_asignados__first_name__icontains=q) |
            Q(tecnicos_asignados__last_name__icontains=q)
        ).distinct()

    # Status filter
    estado = request.GET.get('estado', '').strip()
    if estado:
        mantenimientos = mantenimientos.filter(estado=estado)

    # Type filter
    tipo = request.GET.get('tipo', '').strip()
    if tipo:
        mantenimientos = mantenimientos.filter(tipo_mantenimiento=tipo)

    # Date range filter
    fecha_inicio = request.GET.get('fecha_inicio', '').strip()
    fecha_fin = request.GET.get('fecha_fin', '').strip()
    
    if fecha_inicio:
        mantenimientos = mantenimientos.filter(fecha_asignada__gte=fecha_inicio)
    if fecha_fin:
        mantenimientos = mantenimientos.filter(fecha_asignada__lte=fecha_fin)

    # Pagination
    paginator = Paginator(mantenimientos, 10)  # 10 items per page
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'page_obj': page_obj,
        'mantenimientos': page_obj.object_list,
        'estados': Mantenimiento.ESTADO_CHOICES,
        "can_mant": request.user.has_perm("mantenimiento.view_*") or request.user.groups.filter(name__in=["Sistemas", "Admin"]).exists(),
        "can_sims": request.user.has_perm("sims.view_sims") or request.user.groups.filter(name__in=["Sistemas", "Admin"]).exists(),
        "can_inv": request.user.has_perm("core.view_pc") or request.user.groups.filter(name__in=["Sistemas", "Admin"]).exists(),
        "can_tec_reg": request.user.groups.filter(name__in=["Tecnica", "Admin"]).exists(),
        "is_staff": request.user.is_staff,
    }
    return render(request, 'tecnica/jefe_dashboard.html', context)

@login_required
@user_passes_test(is_jefe)
def crear_usuario_tecnico(request):
    logger.info("Entré a la vista crear_usuario_tecnico con el usuario %s", request.user)
    if request.method == 'POST':
        form = TecnicoCreationForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('tecnica:jefe_dashboard')
    else:
        form = TecnicoCreationForm()
    return render(request, 'tecnica/crear_usuario.html', {'form': form})

@login_required
@user_passes_test(is_jefe)
def tecnico_list(request):
    logger.info("Entré a la vista tecnico_list con el usuario %s", request.user)
    """List all users in the 'Técnicos' group"""
    # Get group
    try:
        tecnico_group = Group.objects.get(name='Técnicos')
        # Only show active users (logical deletion uses is_active=False)
        tecnicos = tecnico_group.user_set.filter(is_active=True).order_by('first_name', 'last_name')
    except Group.DoesNotExist:
        tecnicos = []

    # Search filter
    q = request.GET.get('q', '').strip()
    if q:
        tecnicos = tecnicos.filter(
            Q(username__icontains=q) |
            Q(first_name__icontains=q) |
            Q(last_name__icontains=q) |
            Q(email__icontains=q)
        )

    # Simple Pagination
    paginator = Paginator(tecnicos, 20)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    return render(request, 'tecnica/tecnico_list.html', {
        'page_obj': page_obj,
        'tecnicos': page_obj.object_list,
        'q': q
    })


@login_required
@user_passes_test(is_jefe)
def tecnico_edit(request, pk):
    logger.info("Entré a la vista tecnico_edit con el usuario %s", request.user)
    """Edit a technician (User in group 'Técnicos'). Supports AJAX modal form."""
    tecnico = get_object_or_404(User, pk=pk, groups__name='Técnicos')
    if request.method == 'POST':
        form = TecnicoEditForm(request.POST, instance=tecnico)
        if form.is_valid():
            user = form.save()
            # Return updated fields so frontend can update the row without reloading
            return JsonResponse({
                'success': True,
                'pk': user.pk,
                'first_name': user.first_name,
                'last_name': user.last_name,
                'email': user.email,
                'is_active': user.is_active,
            })
        else:
            return JsonResponse({'success': False, 'errors': form.errors}, status=400)
    else:
        form = TecnicoEditForm(instance=tecnico)
        return render(request, 'tecnica/partial_tecnico_edit_form.html', {'form': form, 'tecnico': tecnico})


@login_required
@user_passes_test(is_jefe)
def tecnico_delete(request, pk):
    logger.info("Entré a la vista tecnico_delete con el usuario %s", request.user)
    """Logical delete: mark user as inactive."""
    tecnico = get_object_or_404(User, pk=pk, groups__name='Técnicos')
    if request.method == 'POST':
        tecnico.is_active = False
        tecnico.save()
        return JsonResponse({'success': True})
    # For non-POST requests, return a small confirmation template (optional)
    return render(request, 'tecnica/confirm_tecnico_delete.html', {'tecnico': tecnico})


from .forms import MantenimientoForm, MantenimientoTecnicoForm, TecnicoCreationForm, ProgramarMantenimientoForm

# ... (imports remain the same)

@login_required
@user_passes_test(is_jefe)
def programar_mantenimiento(request):
    logger.info("Entré a la vista programar_mantenimiento con el usuario %s", request.user)
    if request.method == 'POST':
        form = ProgramarMantenimientoForm(request.POST)
        if form.is_valid():
            mantenimiento = form.save(commit=False)
            mantenimiento.usuario_jefe = request.user
            mantenimiento.estado = Mantenimiento.PENDIENTE # Ensure default
            mantenimiento.save()
            form.save_m2m() # Save many-to-many data
            return redirect('tecnica:jefe_dashboard')
    else:
        form = ProgramarMantenimientoForm()
    return render(request, 'tecnica/programar_mantenimiento.html', {'form': form})

@login_required
@user_passes_test(is_jefe)
def detalle_mantenimiento(request, pk):
    logger.info("Entré a la vista detalle_mantenimiento con el usuario %s", request.user)
    mantenimiento = get_object_or_404(Mantenimiento, pk=pk)
    return render(request, 'tecnica/detalle_mantenimiento.html', {'mantenimiento': mantenimiento})

@login_required
@user_passes_test(is_jefe)
def editar_mantenimiento(request, pk):
    logger.info("Entré a la vista editar_mantenimiento con el usuario %s", request.user)
    mantenimiento = get_object_or_404(Mantenimiento, pk=pk)
    if request.method == 'POST':
        form = MantenimientoForm(request.POST, instance=mantenimiento)
        if form.is_valid():
            form.save()
            return redirect('tecnica:detalle_mantenimiento', pk=pk)
    else:
        form = MantenimientoForm(instance=mantenimiento)
    return render(request, 'tecnica/editar_mantenimiento.html', {'form': form, 'mantenimiento': mantenimiento})

@login_required
@user_passes_test(is_tecnico)
def tecnico_dashboard(request):
    logger.info("Entré a la vista tecnico_dashboard con el usuario %s", request.user)
    # Filter maintenances assigned to this technician
    mantenimientos = Mantenimiento.objects.filter(tecnicos_asignados=request.user).select_related('equipo').order_by('-fecha_asignada')

    # Search filter
    q = request.GET.get('q', '').strip()
    if q:
        mantenimientos = mantenimientos.filter(
            Q(id__icontains=q) |
            Q(equipo__nombre__icontains=q) |
            Q(equipo__codigo__icontains=q)
        ).distinct()

    # Status filter
    estado = request.GET.get('estado', '').strip()
    if estado:
        mantenimientos = mantenimientos.filter(estado=estado)

    # Type filter
    tipo = request.GET.get('tipo', '').strip()
    if tipo:
        mantenimientos = mantenimientos.filter(tipo_mantenimiento=tipo)

    # Date range filter
    fecha_inicio = request.GET.get('fecha_inicio', '').strip()
    fecha_fin = request.GET.get('fecha_fin', '').strip()
    
    if fecha_inicio:
        mantenimientos = mantenimientos.filter(fecha_asignada__gte=fecha_inicio)
    if fecha_fin:
        mantenimientos = mantenimientos.filter(fecha_asignada__lte=fecha_fin)

    # Pagination
    paginator = Paginator(mantenimientos, 10)
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'page_obj': page_obj,
        'mantenimientos': page_obj.object_list,
        'estados': Mantenimiento.ESTADO_CHOICES,
    }
    return render(request, 'tecnica/tecnico_dashboard.html', context)

from datetime import date
from dateutil.relativedelta import relativedelta

@login_required
@user_passes_test(is_tecnico)
def llenar_mantenimiento(request, pk):
    logger.info("Entré a la vista llenar_mantenimiento con el usuario %s", request.user)
    mantenimiento = get_object_or_404(Mantenimiento, pk=pk)
    # Ensure the technician is assigned to this maintenance
    if request.user not in mantenimiento.tecnicos_asignados.all():
         return redirect('tecnica:tecnico_dashboard')

    # Check if maintenance is already completed
    if mantenimiento.estado in [Mantenimiento.COMPLETADO, Mantenimiento.COMPLETADO_CON_RETRASO]:
        # If completed, render as read-only or redirect
        # For now, let's render the same template but with a flag to disable fields
        form = MantenimientoTecnicoForm(instance=mantenimiento)
        for field in form.fields:
            form.fields[field].disabled = True
        return render(request, 'tecnica/llenar_mantenimiento.html', {'form': form, 'mantenimiento': mantenimiento, 'readonly': True})

    if request.method == 'POST':
        form = MantenimientoTecnicoForm(request.POST, instance=mantenimiento)
        if form.is_valid():
            mant = form.save(commit=False)
            
            if 'completar' in request.POST:
                # Logic for completion
                mant.fecha_ejecutada = date.today()
                if mant.fecha_ejecutada > mant.fecha_asignada:
                    mant.estado = Mantenimiento.COMPLETADO_CON_RETRASO
                else:
                    mant.estado = Mantenimiento.COMPLETADO
                mant.save()
                
                # Auto-schedule next maintenance
                next_date = mant.fecha_asignada + relativedelta(months=1)
                
                # Create new maintenance
                nuevo_mant = Mantenimiento.objects.create(
                    tipo_mantenimiento=mant.tipo_mantenimiento,
                    estado=Mantenimiento.PENDIENTE,
                    equipo=mant.equipo,
                    usuario_jefe=mant.usuario_jefe, # Assign same boss
                    fecha_asignada=next_date,
                    fecha_proxima=next_date + relativedelta(months=1), # Optional logic
                )
                # Assign same technicians
                nuevo_mant.tecnicos_asignados.set(mant.tecnicos_asignados.all())
                
            else:
                # Logic for just saving (in progress)
                if mant.estado == Mantenimiento.PENDIENTE:
                    mant.estado = Mantenimiento.EN_CURSO
                mant.save()

            return redirect('tecnica:tecnico_dashboard')
    else:
        form = MantenimientoTecnicoForm(instance=mantenimiento)
    return render(request, 'tecnica/llenar_mantenimiento.html', {'form': form, 'mantenimiento': mantenimiento})

from .models import EquipoTecnica
from .forms import EquipoForm

@login_required
@user_passes_test(is_jefe)
def inventario_list(request):
    logger.info("Entré a la vista inventario_list con el usuario %s", request.user)
    """List all equipos - Server Side Filtering enabled"""
    equipos = EquipoTecnica.objects.filter(activo=True).select_related(
        'ubicacion', 'region', 'area', 'responsable'
    ).order_by('nombre', 'id')
    
    # --- Server-Side Filtering ---
    
    # Search (q)
    # Search (q) - busca en TODAS las columnas definidas en EQUIPO_SEARCH_FIELDS
    q = request.GET.get('q', '').strip()
    if q:
        equipos = equipos.filter(build_multi_term_search(q, EQUIPO_SEARCH_FIELDS)).distinct()

    # Category
    categoria = request.GET.get('categoria', '').strip()
    if categoria:
        equipos = equipos.filter(categoria=categoria)

    # Location (Ubicacion ID)
    ubicacion_id = request.GET.get('ubicacion', '').strip()
    if ubicacion_id:
        equipos = equipos.filter(ubicacion_id=ubicacion_id)

    # City (Region ID)
    region_id = request.GET.get('region', '').strip()
    if region_id:
        equipos = equipos.filter(region_id=region_id)

    # Status
    estado = request.GET.get('estado', '').strip()
    if estado:
        equipos = equipos.filter(estado_equipo=estado)


    # --- Pagination ---
    paginator = Paginator(equipos, 20) 
    page_number = request.GET.get('page', 1)
    page_obj = paginator.get_page(page_number)
    
    # Get filter options for dropdowns
    categorias = EquipoTecnica.objects.values_list(
        'categoria', flat=True
    ).distinct().order_by('categoria')
    
    ubicaciones = UbicacionTecnica.objects.all().order_by('nombre')
    
    from core.models import Regiones
    regiones = Regiones.objects.filter(activo=True).order_by('nombre')
    
    estados = EquipoTecnica.objects.values_list(
        'estado_equipo', flat=True
    ).distinct().order_by('estado_equipo')
    
    context = {
        'page_obj': page_obj,
        'equipos': page_obj.object_list,
        'categorias': categorias,
        'ubicaciones': ubicaciones,
        'regiones': regiones,
        'estados': estados,
        'is_tecnico': False,
        # Pass current filters back to template to keep inputs populated
        'current_q': q,
        'current_categoria': categoria,
        'current_ubicacion': int(ubicacion_id) if ubicacion_id and ubicacion_id.isdigit() else '',
        'current_region': int(region_id) if region_id and region_id.isdigit() else '',
        'current_estado': estado,
    }
    
    return render(request, 'tecnica/inventario_list.html', context)

@login_required
@user_passes_test(is_jefe)
def crear_equipo(request):
    logger.info("Entré a la vista crear_equipo con el usuario %s", request.user)
    if request.method == 'POST':
        form = EquipoForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('tecnica:inventario_list')
    else:
        form = EquipoForm()
    return render(request, 'tecnica/equipo_form.html', {'form': form, 'titulo': 'Crear Equipo'})

@login_required
@user_passes_test(is_jefe)
def editar_equipo(request, pk):
    logger.info("Entré a la vista editar_equipo con el usuario %s", request.user)
    equipo = get_object_or_404(EquipoTecnica, pk=pk)
    if request.method == 'POST':
        form = EquipoForm(request.POST, instance=equipo)
        if form.is_valid():
            form.save()
            return redirect('tecnica:inventario_list')
    else:
        form = EquipoForm(instance=equipo)
    return render(request, 'tecnica/equipo_form.html', {'form': form, 'titulo': 'Editar Equipo'})

@login_required
@user_passes_test(is_jefe)
def eliminar_equipo(request, pk):
    logger.info("Entré a la vista eliminar_equipo con el usuario %s", request.user)
    equipo = get_object_or_404(EquipoTecnica, pk=pk)
    if request.method == 'POST':
        equipo.activo = False
        equipo.save()
        return redirect('tecnica:inventario_list')
    return render(request, 'tecnica/eliminar_equipo.html', {'equipo': equipo})

# Technician Inventory Views

@login_required
@user_passes_test(is_tecnico)
def tecnico_inventario_list(request):
    logger.info("Entré a la vista tecnico_inventario_list con el usuario %s", request.user)
    """List all equipos (Technician view) - Server Side Filtering"""
    equipos = EquipoTecnica.objects.filter(activo=True).select_related(
        'ubicacion', 'region', 'area', 'responsable'
    ).order_by('nombre', 'id')
    
    # --- Server-Side Filtering ---
    
    # Search (q)
    # Search (q) - busca en TODAS las columnas definidas en EQUIPO_SEARCH_FIELDS
    q = request.GET.get('q', '').strip()
    if q:
        equipos = equipos.filter(build_multi_term_search(q, EQUIPO_SEARCH_FIELDS)).distinct()

    # Category
    categoria = request.GET.get('categoria', '').strip()
    if categoria:
        equipos = equipos.filter(categoria=categoria)

    # Location (Ubicacion ID)
    ubicacion_id = request.GET.get('ubicacion', '').strip()
    if ubicacion_id:
        equipos = equipos.filter(ubicacion_id=ubicacion_id)

    # City (Region ID)
    region_id = request.GET.get('region', '').strip()
    if region_id:
        equipos = equipos.filter(region_id=region_id)

    # Status
    estado = request.GET.get('estado', '').strip()
    if estado:
        equipos = equipos.filter(estado_equipo=estado)
    
    # Pagination
    paginator = Paginator(equipos, 20)  # 20 items per page
    page_number = request.GET.get('page', 1)
    page_obj = paginator.get_page(page_number)
    
    # Get filter options
    categorias = EquipoTecnica.objects.values_list(
        'categoria', flat=True
    ).distinct().order_by('categoria')
    
    ubicaciones = UbicacionTecnica.objects.all().order_by('nombre')
    
    from core.models import Regiones
    regiones = Regiones.objects.filter(activo=True).order_by('nombre')
    
    estados = EquipoTecnica.objects.values_list(
        'estado_equipo', flat=True
    ).distinct().order_by('estado_equipo')
    
    context = {
        'page_obj': page_obj,
        'equipos': page_obj.object_list,
        'categorias': categorias,
        'ubicaciones': ubicaciones,
        'regiones': regiones,
        'estados': estados,
        'is_tecnico': True,
        # Pass current filters back
        'current_q': q,
        'current_categoria': categoria,
        'current_ubicacion': int(ubicacion_id) if ubicacion_id and ubicacion_id.isdigit() else '',
        'current_region': int(region_id) if region_id and region_id.isdigit() else '',
        'current_estado': estado,
    }
    
    return render(request, 'tecnica/inventario_list.html', context)

@login_required
@user_passes_test(is_tecnico)
def tecnico_crear_equipo(request):
    logger.info("Entré a la vista tecnico_crear_equipo con el usuario %s", request.user)
    if request.method == 'POST':
        form = EquipoForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('tecnica:tecnico_inventario_list')
    else:
        form = EquipoForm()
    return render(request, 'tecnica/equipo_form.html', {'form': form, 'titulo': 'Crear Equipo', 'is_tecnico': True})

@login_required
@user_passes_test(is_tecnico)
def tecnico_editar_equipo(request, pk):
    logger.info("Entré a la vista tecnico_editar_equipo con el usuario %s", request.user)
    equipo = get_object_or_404(EquipoTecnica, pk=pk)
    if request.method == 'POST':
        form = EquipoForm(request.POST, instance=equipo)
        if form.is_valid():
            form.save()
            return redirect('tecnica:tecnico_inventario_list')
    else:
        form = EquipoForm(instance=equipo)
    return render(request, 'tecnica/equipo_form.html', {'form': form, 'titulo': 'Editar Equipo', 'is_tecnico': True})

@login_required
@user_passes_test(is_tecnico)
def tecnico_eliminar_equipo(request, pk):
    logger.info("Entré a la vista tecnico_eliminar_equipo con el usuario %s", request.user)
    equipo = get_object_or_404(EquipoTecnica, pk=pk)
    if request.method == 'POST':
        equipo.activo = False
        equipo.save()
        return redirect('tecnica:tecnico_inventario_list')
    return render(request, 'tecnica/eliminar_equipo.html', {'equipo': equipo, 'is_tecnico': True})


# ============================================
# UbicacionTecnica CRUD Views
# ============================================

from .models import UbicacionTecnica
from .forms import UbicacionTecnicaForm
from django.contrib import messages
from django.core.paginator import Paginator

@login_required
@user_passes_test(lambda u: is_jefe(u) or is_tecnico(u))
def ubicacion_list(request):
    logger.info("Entré a la vista ubicacion_list con el usuario %s", request.user)
    """List all ubicaciones with search and pagination"""
    query = request.GET.get('q', '').strip()
    
    ubicaciones = UbicacionTecnica.objects.all().order_by('nombre')
    
    # Search filter
    if query:
        ubicaciones = ubicaciones.filter(
            Q(nombre__icontains=query) | Q(locacion__icontains=query)
        )
    
    # Pagination
    paginator = Paginator(ubicaciones, 20)  # 20 items per page
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)
    
    context = {
        'page_obj': page_obj,
        'query': query,
        'total_count': ubicaciones.count(),
    }
    
    return render(request, 'tecnica/ubicacion/ubicacion_list.html', context)


@login_required
@user_passes_test(is_jefe)
def ubicacion_create(request):
    """Create new ubicacion"""
    if request.method == 'POST':
        form = UbicacionTecnicaForm(request.POST)
        if form.is_valid():
            ubicacion = form.save()
            messages.success(request, f'Ubicación "{ubicacion.nombre}" creada exitosamente.')
            return redirect('tecnica:ubicacion_list')
    else:
        form = UbicacionTecnicaForm()
    
    context = {
        'form': form,
        'title': 'Nueva Ubicación',
        'submit_text': 'Crear Ubicación',
    }
    
    return render(request, 'tecnica/ubicacion/ubicacion_form.html', context)


@login_required
@user_passes_test(is_jefe)
def ubicacion_update(request, pk):
    logger.info("Entré a la vista ubicacion_update con el usuario %s", request.user)
    """Update existing ubicacion"""
    ubicacion = get_object_or_404(UbicacionTecnica, pk=pk)
    
    if request.method == 'POST':
        form = UbicacionTecnicaForm(request.POST, instance=ubicacion)
        if form.is_valid():
            ubicacion = form.save()
            messages.success(request, f'Ubicación "{ubicacion.nombre}" actualizada exitosamente.')
            return redirect('tecnica:ubicacion_list')
    else:
        form = UbicacionTecnicaForm(instance=ubicacion)
    
    context = {
        'form': form,
        'title': 'Editar Ubicación',
        'submit_text': 'Actualizar Ubicación',
        'ubicacion': ubicacion,
    }
    
    return render(request, 'tecnica/ubicacion/ubicacion_form.html', context)


@login_required
@user_passes_test(is_jefe)
def ubicacion_delete(request, pk):
    logger.info("Entré a la vista ubicacion_delete con el usuario %s", request.user)
    """Delete ubicacion"""
    ubicacion = get_object_or_404(UbicacionTecnica, pk=pk)
    
    # Check if ubicacion is being used
    equipos_count = ubicacion.equipotecnica_set.count()
    
    if request.method == 'POST':
        if equipos_count > 0:
            messages.error(
                request,
                f'No se puede eliminar "{ubicacion.nombre}" porque tiene {equipos_count} equipo(s) asociado(s).'
            )
            return redirect('tecnica:ubicacion_list')
        
        nombre = ubicacion.nombre
        ubicacion.delete()
        messages.success(request, f'Ubicación "{nombre}" eliminada exitosamente.')
        return redirect('tecnica:ubicacion_list')
    
    context = {
        'ubicacion': ubicacion,
        'equipos_count': equipos_count,
    }
    
    return render(request, 'tecnica/ubicacion/ubicacion_delete.html', context)


# ============================================
# Gestión de Asignaciones (MantenimientoTecnicos)
# ============================================

class AsignacionListView(LoginRequiredMixin, UserPassesTestMixin, ListView):
    model = MantenimientoTecnicos
    template_name = 'tecnica/asignacion/asignacion_list.html'
    context_object_name = 'asignaciones'
    paginate_by = 10

    def test_func(self):
        return is_jefe(self.request.user)

    def get_queryset(self):
        queryset = super().get_queryset().select_related(
            'mantenimiento__equipo', 'tecnico'
        ).order_by('-fecha_asignacion')

        q = self.request.GET.get('q')
        if q:
            queryset = queryset.filter(
                Q(tecnico__first_name__icontains=q) |
                Q(tecnico__last_name__icontains=q) |
                Q(mantenimiento__equipo__nombre__icontains=q)
            )

        estado = self.request.GET.get('estado')
        if estado:
            queryset = queryset.filter(estado=estado)
            
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['estados'] = MantenimientoTecnicos.ESTADO_CHOICES
        return context

class AsignacionCreateView(LoginRequiredMixin, UserPassesTestMixin, CreateView):
    model = MantenimientoTecnicos
    form_class = MantenimientoTecnicosForm
    template_name = 'tecnica/asignacion/asignacion_form.html'
    success_url = reverse_lazy('tecnica:asignacion_list')

    def test_func(self):
        return is_jefe(self.request.user)

class AsignacionUpdateView(LoginRequiredMixin, UserPassesTestMixin, UpdateView):
    model = MantenimientoTecnicos
    form_class = MantenimientoTecnicosForm
    template_name = 'tecnica/asignacion/asignacion_form.html'
    success_url = reverse_lazy('tecnica:asignacion_list')

    def test_func(self):
        return is_jefe(self.request.user)

class AsignacionDeleteView(LoginRequiredMixin, UserPassesTestMixin, DeleteView):
    model = MantenimientoTecnicos
    success_url = reverse_lazy('tecnica:asignacion_list')

    def test_func(self):
        return is_jefe(self.request.user)

    def get(self, request, *args, **kwargs):
        # Allow delete via GET for simplicity in lists (with confirmation JS)
        return self.post(request, *args, **kwargs)
