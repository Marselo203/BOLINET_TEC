from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from core.decorators import role_required, RoleRequiredMixin
from django.contrib.auth.models import Group, User
import logging
import json

from .models import Mantenimiento
from .forms import MantenimientoForm, MantenimientoTecnicoForm, TecnicoCreationForm
from .forms import TecnicoEditForm
from django.http import JsonResponse, HttpResponseBadRequest
from django.db.models import Q
from django.views.generic import ListView, CreateView, UpdateView, DeleteView
from django.urls import reverse_lazy
from django.contrib.auth.mixins import LoginRequiredMixin
from .models import Mantenimiento, MantenimientoTecnicos
from .forms import MantenimientoForm, MantenimientoTecnicoForm, TecnicoCreationForm, MantenimientoTecnicosForm, EditarMantenimientoJefeForm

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
    """
    Access guard for tecnica views only.
    Jefe_de_Sistemas can supervise everything (including tecnica).
    Regular 'Sistemas' CANNOT access tecnica — they only see SISTEMAS modules.
    """
    return user.is_superuser or user.groups.filter(name='Jefe_de_Sistemas').exists()

def is_jefe(user):
    """Access guard: Jefe de Técnica OR Jefe_de_Sistemas (for supervision)."""
    return is_sistemas(user) or user.groups.filter(name='Jefe de Técnica').exists()

def is_tecnico(user):
    """Access guard: Técnicos OR Jefe_de_Sistemas (for supervision)."""
    return is_sistemas(user) or user.groups.filter(name='Técnicos').exists()

@login_required
def redirect_portal(request):
    """
    Scalable post-login redirect.
    Uses GROUP_REDIRECT_MAP from auth_token.py — add a new area there.
    NOTE: This does NOT use is_jefe/is_tecnico (those are access guards only).
    """
    from core.auth_token import get_login_redirect
    logger.info("Entré a la vista redirect_portal con el usuario %s", request.user)
    target = get_login_redirect(request.user)
    logger.info("Redirigiendo a %s para usuario %s", target, request.user.username)
    return redirect(target) 

@role_required(is_jefe)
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

    # Count of completed maintenances pending Jefe review
    TERMINAL_STATES = [Mantenimiento.COMPLETADO, Mantenimiento.COMPLETADO_CON_RETRASO]
    pendientes_revision = Mantenimiento.objects.filter(
        estado__in=TERMINAL_STATES,
        aprobacion_jefe='PENDIENTE_REVISION'
    ).count()

    # Pagination
    paginator = Paginator(mantenimientos, 10)  # 10 items per page
    page_number = request.GET.get('page')
    page_obj = paginator.get_page(page_number)

    context = {
        'page_obj': page_obj,
        'mantenimientos': page_obj.object_list,
        'estados': Mantenimiento.ESTADO_CHOICES,
        'pendientes_revision': pendientes_revision,
        "can_mant": request.user.has_perm("mantenimiento.view_*") or request.user.groups.filter(name__in=["Sistemas", "Admin"]).exists(),
        "can_sims": request.user.has_perm("sims.view_sims") or request.user.groups.filter(name__in=["Sistemas", "Admin"]).exists(),
        "can_inv": request.user.has_perm("core.view_pc") or request.user.groups.filter(name__in=["Sistemas", "Admin"]).exists(),
        "can_tec_reg": request.user.groups.filter(name__in=["Tecnica", "Admin"]).exists(),
        "is_staff": request.user.is_staff,
    }
    return render(request, 'tecnica/jefe_dashboard.html', context)

@role_required(is_jefe)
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

@role_required(is_jefe)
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


@role_required(is_jefe)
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


@role_required(is_jefe)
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

@role_required(is_jefe)
def programar_mantenimiento(request):
    logger.info("Entré a la vista programar_mantenimiento con el usuario %s", request.user)
    if request.method == 'POST':
        form = ProgramarMantenimientoForm(request.POST)
        if form.is_valid():
            mantenimiento = form.save(commit=False)
            mantenimiento.usuario_jefe = request.user
            mantenimiento.estado = Mantenimiento.PENDIENTE
            mantenimiento.save()
            form.save_m2m()
            return redirect('tecnica:jefe_dashboard')
    else:
        form = ProgramarMantenimientoForm()

    # Build technician list for the JS picker (safe JSON from Python, not template)
    tecnicos_qs = User.objects.filter(groups__name='Técnicos').order_by('first_name', 'last_name')
    tecnicos_json = json.dumps([
        {
            'id': str(u.pk),
            'label': u.get_full_name() or u.username,
            'username': u.username,
        }
        for u in tecnicos_qs
    ], ensure_ascii=False)

    return render(request, 'tecnica/programar_mantenimiento.html', {
        'form': form,
        'tecnicos_json': tecnicos_json,
    })


@role_required(is_jefe)
def detalle_mantenimiento(request, pk):
    logger.info("Entré a la vista detalle_mantenimiento con el usuario %s", request.user)
    mantenimiento = get_object_or_404(Mantenimiento, pk=pk)
    # Pre-process estado_recepcion tags so the template doesn't need .split(",")
    raw = mantenimiento.estado_recepcion or ''
    estado_recepcion_tags = [t.strip() for t in raw.split(',') if t.strip()]
    return render(request, 'tecnica/detalle_mantenimiento.html', {
        'mantenimiento': mantenimiento,
        'estado_recepcion_tags': estado_recepcion_tags,
    })

@role_required(is_jefe)
def editar_mantenimiento(request, pk):
    logger.info("Entré a la vista editar_mantenimiento con el usuario %s", request.user)
    mantenimiento = get_object_or_404(Mantenimiento, pk=pk)

    # Only PENDIENTE or EN_CURSO records are editable
    EDITABLE_STATES = [Mantenimiento.PENDIENTE, Mantenimiento.EN_CURSO]
    if mantenimiento.is_locked or mantenimiento.estado not in EDITABLE_STATES:
        messages.error(
            request,
            'Este mantenimiento no puede editarse. Solo se pueden modificar '
            'mantenimientos Pendientes o En Curso.'
        )
        return redirect('tecnica:detalle_mantenimiento', pk=pk)

    if request.method == 'POST':
        form = EditarMantenimientoJefeForm(request.POST, instance=mantenimiento)
        if form.is_valid():
            # Save but guarantee usuario_jefe is never changed
            obj = form.save(commit=False)
            obj.usuario_jefe = mantenimiento.usuario_jefe
            obj.save()
            form.save_m2m()  # save tecnicos_asignados M2M
            messages.success(request, 'Mantenimiento actualizado correctamente.')
            return redirect('tecnica:detalle_mantenimiento', pk=pk)
    else:
        form = EditarMantenimientoJefeForm(instance=mantenimiento)

    # Build technician JSON for the JS picker (same pattern as programar)
    tecnicos_qs = User.objects.filter(groups__name='Técnicos').order_by('first_name', 'last_name')
    tecnicos_json = json.dumps([
        {'id': str(u.pk), 'label': u.get_full_name() or u.username, 'username': u.username}
        for u in tecnicos_qs
    ], ensure_ascii=False)

    return render(request, 'tecnica/editar_mantenimiento.html', {
        'form': form,
        'mantenimiento': mantenimiento,
        'tecnicos_json': tecnicos_json,
    })


@role_required(is_jefe)
def eliminar_mantenimiento(request, pk):
    """Delete a maintenance record — only allowed when estado == PENDIENTE."""
    mantenimiento = get_object_or_404(Mantenimiento, pk=pk)

    if mantenimiento.estado != Mantenimiento.PENDIENTE:
        messages.error(
            request,
            f'No se puede eliminar el mantenimiento #{pk}. '
            'Solo los mantenimientos en estado Pendiente pueden eliminarse.'
        )
        return redirect('tecnica:jefe_dashboard')

    if request.method == 'POST':
        equipo_nombre = mantenimiento.equipo.nombre
        mantenimiento.delete()
        messages.success(
            request,
            f'Mantenimiento #{pk} ({equipo_nombre}) eliminado correctamente.'
        )
        return redirect('tecnica:jefe_dashboard')

    # GET — should not normally be reached; redirect for safety
    return redirect('tecnica:jefe_dashboard')

@role_required(is_tecnico)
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
from .forms import FotoMantenimientoFormSet

@role_required(is_tecnico)
def llenar_mantenimiento(request, pk):
    logger.info("Entré a la vista llenar_mantenimiento con el usuario %s", request.user)
    mantenimiento = get_object_or_404(Mantenimiento, pk=pk)
    # Ensure the technician is assigned to this maintenance
    if request.user not in mantenimiento.tecnicos_asignados.all():
         return redirect('tecnica:tecnico_dashboard')

    # Check if maintenance is already completed / locked (immutable history)
    if mantenimiento.is_locked or mantenimiento.estado in [Mantenimiento.COMPLETADO, Mantenimiento.COMPLETADO_CON_RETRASO]:
        form = MantenimientoTecnicoForm(instance=mantenimiento)
        for field in form.fields:
            form.fields[field].disabled = True
        fotos_existentes = mantenimiento.fotos.all()
        return render(request, 'tecnica/llenar_mantenimiento.html', {
            'form': form,
            'mantenimiento': mantenimiento,
            'readonly': True,
            'fotos_existentes': fotos_existentes,
        })

    if request.method == 'POST':
        form = MantenimientoTecnicoForm(request.POST, instance=mantenimiento)
        foto_formset = FotoMantenimientoFormSet(
            request.POST, request.FILES,
            instance=mantenimiento,
            prefix='fotos',
        )
        if form.is_valid() and foto_formset.is_valid():
            mant = form.save(commit=False)

            if 'completar' in request.POST:
                # Mark as completed — Jefe must review before scheduling next
                mant.fecha_ejecutada = date.today()
                if mant.fecha_ejecutada > mant.fecha_asignada:
                    mant.estado = Mantenimiento.COMPLETADO_CON_RETRASO
                else:
                    mant.estado = Mantenimiento.COMPLETADO
                # Set pending review flag so Jefe is notified
                mant.aprobacion_jefe = 'PENDIENTE_REVISION'
                mant.save()
            else:
                # Saving in-progress work
                if mant.estado == Mantenimiento.PENDIENTE:
                    mant.estado = Mantenimiento.EN_CURSO
                mant.save()

            # Save photo formset (only non-empty files)
            foto_formset.instance = mant
            foto_formset.save()

            return redirect('tecnica:tecnico_dashboard')
    else:
        form = MantenimientoTecnicoForm(instance=mantenimiento)
        foto_formset = FotoMantenimientoFormSet(
            instance=mantenimiento,
            prefix='fotos',
        )

    fotos_existentes = mantenimiento.fotos.all()
    return render(request, 'tecnica/llenar_mantenimiento.html', {
        'form': form,
        'mantenimiento': mantenimiento,
        'foto_formset': foto_formset,
        'fotos_existentes': fotos_existentes,
    })


@role_required(is_jefe)
def revisar_mantenimiento(request, pk):
    """Allow Jefe to approve or reject a completed maintenance and optionally schedule the next one."""
    mantenimiento = get_object_or_404(Mantenimiento, pk=pk)

    # Only completed maintenances pending review can be acted upon
    TERMINAL_STATES = [Mantenimiento.COMPLETADO, Mantenimiento.COMPLETADO_CON_RETRASO]
    if mantenimiento.estado not in TERMINAL_STATES or mantenimiento.aprobacion_jefe != 'PENDIENTE_REVISION':
        messages.error(request, 'Este mantenimiento no está pendiente de revisión.')
        return redirect('tecnica:detalle_mantenimiento', pk=pk)

    if request.method != 'POST':
        return redirect('tecnica:detalle_mantenimiento', pk=pk)

    accion = request.POST.get('accion', '').strip()
    observaciones = request.POST.get('observaciones_jefe', '').strip()
    intervalo_str = request.POST.get('intervalo_meses', '1').strip()

    try:
        intervalo = max(1, int(intervalo_str))
    except (ValueError, TypeError):
        intervalo = 1

    # Save review notes and interval regardless of action
    mantenimiento.observaciones_jefe = observaciones
    mantenimiento.intervalo_proximo_meses = intervalo

    if accion == 'aprobar':
        mantenimiento.aprobacion_jefe = 'APROBADO'
        mantenimiento.save()

        # Schedule next preventive maintenance using the chosen interval
        next_date = mantenimiento.fecha_ejecutada + relativedelta(months=intervalo)
        nuevo_mant = Mantenimiento.objects.create(
            tipo_mantenimiento=mantenimiento.tipo_mantenimiento,
            estado=Mantenimiento.PENDIENTE,
            equipo=mantenimiento.equipo,
            usuario_jefe=mantenimiento.usuario_jefe,
            fecha_asignada=next_date,
        )
        nuevo_mant.tecnicos_asignados.set(mantenimiento.tecnicos_asignados.all())

        messages.success(
            request,
            f'Mantenimiento #{pk} aprobado. '
            f'Próximo mantenimiento programado para el {next_date.strftime("%d/%m/%Y")} '
            f'({intervalo} mes(es)).'
        )
    elif accion == 'rechazar':
        mantenimiento.aprobacion_jefe = 'RECHAZADO'
        mantenimiento.save()
        messages.warning(request, f'Mantenimiento #{pk} rechazado. No se programará el siguiente.')
    else:
        messages.error(request, 'Acción no reconocida.')

    return redirect('tecnica:detalle_mantenimiento', pk=pk)


@role_required(lambda u: is_jefe(u) or is_tecnico(u))
def detalle_equipo(request, pk):
    """Equipment detail view: full equipment info + complete maintenance history."""
    logger.info("Entré a la vista detalle_equipo con el usuario %s", request.user)
    equipo = get_object_or_404(
        EquipoTecnica.objects.select_related('ubicacion', 'region', 'area', 'responsable'),
        pk=pk
    )
    todos_mantenimientos = Mantenimiento.objects.filter(
        equipo=equipo
    ).select_related('usuario_jefe', 'completado_por').prefetch_related('tecnicos_asignados').order_by('-fecha_asignada')

    TERMINAL_STATES = [Mantenimiento.COMPLETADO, Mantenimiento.COMPLETADO_CON_RETRASO, Mantenimiento.EXPIRADO]
    mantenimientos_activos = todos_mantenimientos.filter(estado__in=[Mantenimiento.PENDIENTE, Mantenimiento.EN_CURSO])
    historial = todos_mantenimientos.filter(estado__in=TERMINAL_STATES)

    _is_jefe_user = is_jefe(request.user)

    context = {
        'equipo': equipo,
        'mantenimientos_activos': mantenimientos_activos,
        'historial': historial,
        'total_mantenimientos': todos_mantenimientos.count(),
        'is_jefe_user': _is_jefe_user,
        'is_tecnico_user': is_tecnico(request.user),
    }
    return render(request, 'tecnica/detalle_equipo.html', context)

from .models import EquipoTecnica
from .forms import EquipoForm

@role_required(is_jefe)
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

@role_required(is_jefe)
def crear_equipo(request):
    logger.info("Entré a la vista crear_equipo con el usuario %s", request.user)
    if request.method == 'POST':
        form = EquipoForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            return redirect('tecnica:inventario_list')
    else:
        form = EquipoForm()
    return render(request, 'tecnica/equipo_form.html', {'form': form, 'titulo': 'Crear Equipo'})

@role_required(is_jefe)
def editar_equipo(request, pk):
    logger.info("Entré a la vista editar_equipo con el usuario %s", request.user)
    equipo = get_object_or_404(EquipoTecnica, pk=pk)
    if request.method == 'POST':
        foto_anterior = equipo.foto  # guardar por si no hay nueva foto
        form = EquipoForm(request.POST, request.FILES, instance=equipo)
        if form.is_valid():
            equipo = form.save(commit=False)
            # Si no se subio una nueva foto, conservar la existente
            if not request.FILES.get('foto'):
                equipo.foto = foto_anterior
            equipo.save()
            return redirect('tecnica:inventario_list')
    else:
        form = EquipoForm(instance=equipo)
    return render(request, 'tecnica/equipo_form.html', {'form': form, 'titulo': 'Editar Equipo'})

@role_required(is_jefe)
def eliminar_equipo(request, pk):
    logger.info("Entré a la vista eliminar_equipo con el usuario %s", request.user)
    equipo = get_object_or_404(EquipoTecnica, pk=pk)
    if request.method == 'POST':
        equipo.activo = False
        equipo.save()
        return redirect('tecnica:inventario_list')
    return render(request, 'tecnica/eliminar_equipo.html', {'equipo': equipo})

# Technician Inventory Views

@role_required(is_tecnico)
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

@role_required(is_tecnico)
def tecnico_crear_equipo(request):
    logger.info("Entré a la vista tecnico_crear_equipo con el usuario %s", request.user)
    if request.method == 'POST':
        form = EquipoForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            return redirect('tecnica:tecnico_inventario_list')
    else:
        form = EquipoForm()
    return render(request, 'tecnica/equipo_form.html', {'form': form, 'titulo': 'Crear Equipo', 'is_tecnico': True})

@role_required(is_tecnico)
def tecnico_editar_equipo(request, pk):
    logger.info("Entré a la vista tecnico_editar_equipo con el usuario %s", request.user)
    equipo = get_object_or_404(EquipoTecnica, pk=pk)
    if request.method == 'POST':
        foto_anterior = equipo.foto
        form = EquipoForm(request.POST, request.FILES, instance=equipo)
        if form.is_valid():
            equipo = form.save(commit=False)
            if not request.FILES.get('foto'):
                equipo.foto = foto_anterior
            equipo.save()
            return redirect('tecnica:tecnico_inventario_list')
    else:
        form = EquipoForm(instance=equipo)
    return render(request, 'tecnica/equipo_form.html', {'form': form, 'titulo': 'Editar Equipo', 'is_tecnico': True})

@role_required(is_tecnico)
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

@role_required(lambda u: is_jefe(u) or is_tecnico(u))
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


@role_required(is_jefe)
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


@role_required(is_jefe)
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


@role_required(is_jefe)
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

class AsignacionListView(LoginRequiredMixin, RoleRequiredMixin, ListView):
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

class AsignacionCreateView(LoginRequiredMixin, RoleRequiredMixin, CreateView):
    model = MantenimientoTecnicos
    form_class = MantenimientoTecnicosForm
    template_name = 'tecnica/asignacion/asignacion_form.html'
    success_url = reverse_lazy('tecnica:asignacion_list')

    def test_func(self):
        return is_jefe(self.request.user)

class AsignacionUpdateView(LoginRequiredMixin, RoleRequiredMixin, UpdateView):
    model = MantenimientoTecnicos
    form_class = MantenimientoTecnicosForm
    template_name = 'tecnica/asignacion/asignacion_form.html'
    success_url = reverse_lazy('tecnica:asignacion_list')

    def test_func(self):
        return is_jefe(self.request.user)

class AsignacionDeleteView(LoginRequiredMixin, RoleRequiredMixin, DeleteView):
    model = MantenimientoTecnicos
    success_url = reverse_lazy('tecnica:asignacion_list')

    def test_func(self):
        return is_jefe(self.request.user)

    def get(self, request, *args, **kwargs):
        # Allow delete via GET for simplicity in lists (with confirmation JS)
        return self.post(request, *args, **kwargs)

# ============================================
# Mantenimientos por Técnicos (Correctivos y Programación)
# ============================================

@role_required(is_tecnico)
def tecnico_crear_mantenimiento_correctivo(request, pk):
    logger.info("Entré a la vista tecnico_crear_mantenimiento_correctivo con el usuario %s", request.user)
    from django.utils import timezone
    equipo = get_object_or_404(EquipoTecnica, pk=pk)
    
    nuevo_mant = Mantenimiento.objects.create(
        tipo_mantenimiento='CORRECTIVO',
        estado=Mantenimiento.EN_CURSO,
        equipo=equipo,
        usuario_jefe=request.user,  # El técnico actúa como creador
        fecha_asignada=timezone.now().date(),
    )
    # Assign the current technician manually
    nuevo_mant.tecnicos_asignados.add(request.user)
    
    messages.success(request, f'Mantenimiento correctivo iniciado para {equipo.nombre}.')
    return redirect('tecnica:llenar_mantenimiento', pk=nuevo_mant.pk)

@role_required(is_tecnico)
def tecnico_programar_mantenimiento(request, pk):
    logger.info("Entré a la vista tecnico_programar_mantenimiento con el usuario %s", request.user)
    from .forms import ProgramarMantenimientoTecnicoForm
    equipo = get_object_or_404(EquipoTecnica, pk=pk)
    
    if request.method == 'POST':
        form = ProgramarMantenimientoTecnicoForm(request.POST)
        if form.is_valid():
            mantenimiento = form.save(commit=False)
            mantenimiento.usuario_jefe = request.user
            mantenimiento.estado = Mantenimiento.PENDIENTE
            mantenimiento.save()
            
            # Asignar automáticamente al técnico que lo programó
            mantenimiento.tecnicos_asignados.add(request.user)
            
            messages.success(request, f'Mantenimiento programado para {equipo.nombre}.')
            return redirect('tecnica:tecnico_dashboard')
    else:
        # Pre-seleccionar el equipo
        form = ProgramarMantenimientoTecnicoForm(initial={'equipo': equipo})

    return render(request, 'tecnica/tecnico_programar_mantenimiento.html', {
        'form': form,
        'equipo': equipo,
    })


# ============================================
# Informes de Turno Views
# ============================================
from django.urls import reverse_lazy, reverse
from django.views.generic import ListView, CreateView, UpdateView, DetailView
from django.db import transaction
from django.http import HttpResponseRedirect
from django.contrib import messages
from .models import (
    InformeTurno, SenalMonitoreo, DetalleSenal, ProgramaTurno, 
    ParametroPrograma, DetallePrograma, CargoOperador, 
    AsignacionOperadorDefault, DetalleOperador
)
from .forms import (
    InformeTurnoCreateForm, InformeTurnoUpdateForm, 
    DetalleSenalFormSet, DetalleProgramaFormSet, DetalleOperadorFormSet
)

class InformeTurnoListView(LoginRequiredMixin, ListView):
    model = InformeTurno
    template_name = 'tecnica/informes/lista.html'
    context_object_name = 'informes'
    paginate_by = 20

    def get_queryset(self):
        qs = super().get_queryset().select_related('region', 'tecnico').order_by('-fecha', '-created_at')
        
        region = self.request.GET.get('region')
        turno = self.request.GET.get('turno')
        fecha = self.request.GET.get('fecha')
        estado = self.request.GET.get('estado')
        
        if region:
            qs = qs.filter(region_id=region)
        if turno:
            qs = qs.filter(turno=turno)
        if fecha:
            qs = qs.filter(fecha=fecha)
        if estado == 'completado':
            qs = qs.filter(completado=True)
        elif estado == 'proceso':
            qs = qs.filter(completado=False)
            
        return qs

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        from core.models import Regiones
        context['regiones'] = Regiones.objects.filter(activo=True)
        from .models import TurnoChoices, ProgramaTurno
        context['turnos'] = TurnoChoices.choices
        
        region_turnos = {}
        programas = ProgramaTurno.objects.filter(activo=True)
        for p in programas:
            if p.region_id not in region_turnos:
                region_turnos[p.region_id] = set()
            region_turnos[p.region_id].add(p.turno)
        
        context['region_turnos_json'] = json.dumps({k: list(v) for k, v in region_turnos.items()})
        return context

class InformeTurnoCreateView(LoginRequiredMixin, CreateView):
    model = InformeTurno
    form_class = InformeTurnoCreateForm
    template_name = 'tecnica/informes/crear_informe_step1.html'

    def post(self, request, *args, **kwargs):
        region_id = request.POST.get('region')
        turno = request.POST.get('turno')
        fecha = request.POST.get('fecha')
        
        if region_id and turno and fecha:
            existing = InformeTurno.objects.filter(region_id=region_id, turno=turno, fecha=fecha).first()
            if existing:
                messages.warning(request, "Ya existe un informe para esta región y turno en esta fecha. Redirigiendo para su edición.")
                from django.shortcuts import redirect
                return redirect('tecnica:informe_editar', pk=existing.pk)
                
        return super().post(request, *args, **kwargs)

    def form_valid(self, form):
        with transaction.atomic():
            informe = form.save(commit=False)
            informe.tecnico = self.request.user
            informe.save()

            senales = SenalMonitoreo.objects.filter(regiones=informe.region, activo=True).order_by('orden')
            for senal in senales:
                DetalleSenal.objects.create(informe=informe, senal=senal)

            programas = ProgramaTurno.objects.filter(
                region=informe.region, turno=informe.turno, activo=True
            ).order_by('orden')
            
            for programa in programas:
                parametros = ParametroPrograma.objects.filter(programa=programa, activo=True).order_by('parent__orden', 'orden')
                for param in parametros:
                    DetallePrograma.objects.create(informe=informe, parametro=param)

            cargos = CargoOperador.objects.filter(region=informe.region, activo=True).order_by('orden')
            for cargo in cargos:
                asignacion = AsignacionOperadorDefault.objects.filter(cargo=cargo, turno=informe.turno).first()
                responsable = asignacion.responsable if asignacion else None
                DetalleOperador.objects.create(informe=informe, cargo=cargo, responsable=responsable)

        return redirect(f"{reverse_lazy('tecnica:informe_editar', kwargs={'pk': informe.pk})}?new=1")

class InformeTurnoUpdateView(LoginRequiredMixin, UpdateView):
    model = InformeTurno
    form_class = InformeTurnoUpdateForm
    template_name = 'tecnica/informes/crear_informe_step2.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if not hasattr(self, 'senales_formset'):
            context['senales_formset'] = DetalleSenalFormSet(instance=self.object)
            context['programas_formset'] = DetalleProgramaFormSet(instance=self.object)
            context['operadores_formset'] = DetalleOperadorFormSet(instance=self.object)
        else:
            context['senales_formset'] = self.senales_formset
            context['programas_formset'] = self.programas_formset
            context['operadores_formset'] = self.operadores_formset
        return context

    def dispatch(self, request, *args, **kwargs):
        informe = self.get_object()
        if informe.completado:
            messages.error(request, "Este informe ya fue completado y no puede ser editado.")
            return redirect('tecnica:informe_detalle', pk=informe.pk)
        if request.user != informe.tecnico and not request.user.is_superuser:
            messages.error(request, "Solo el creador del informe puede editarlo.")
            return redirect('tecnica:informe_detalle', pk=informe.pk)
        return super().dispatch(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        self.object = self.get_object()
        
        if 'cancelar_nuevo' in request.POST:
            self.object.delete()
            messages.info(request, "Creación de informe cancelada y borrador eliminado.")
            return redirect('tecnica:informe_list')
            
        form_class = self.get_form_class()
        form = self.get_form(form_class)

        self.senales_formset = DetalleSenalFormSet(request.POST, request.FILES, instance=self.object)
        self.programas_formset = DetalleProgramaFormSet(request.POST, request.FILES, instance=self.object)
        self.operadores_formset = DetalleOperadorFormSet(request.POST, request.FILES, instance=self.object)

        if (form.is_valid() and self.senales_formset.is_valid() and 
            self.programas_formset.is_valid() and self.operadores_formset.is_valid()):
            return self.form_valid(form)
        else:
            if not self.senales_formset.is_valid():
                messages.error(request, f"Revisa las señales: faltan datos o hay errores.")
            if not self.programas_formset.is_valid():
                messages.error(request, f"Revisa los programas: faltan datos o hay errores.")
            if not self.operadores_formset.is_valid():
                messages.error(request, f"Revisa los operadores: faltan datos o hay errores.")
            return self.form_invalid(form)

    def form_valid(self, form):
        with transaction.atomic():
            self.object = form.save(commit=False)
            
            if 'completar' in self.request.POST:
                self.object.completado = True
                
            self.object.save()
            self.senales_formset.save()
            self.programas_formset.save()
            self.operadores_formset.save()
            
            if self.object.completado:
                messages.success(self.request, "Informe de Turno completado exitosamente.")
            else:
                messages.success(self.request, "Informe de Turno guardado parcialmente.")
                
            return redirect('tecnica:informe_detalle', pk=self.object.pk)

class InformeTurnoDetailView(LoginRequiredMixin, DetailView):
    model = InformeTurno
    template_name = 'tecnica/informes/detalle_informe.html'
    context_object_name = 'informe'
