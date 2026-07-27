# inventario/views.py
import logging

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.db.models import Count, Q

from core.decorators import role_required, is_sistemas
from core.models import PC

from .models import (
    Sucursal, UbicacionSistemas, CategoriaComponente, Componente, Movimiento,
    resolver_codigo_inventario, registrar_movimientos,
)
from .forms import (
    SucursalForm, UbicacionSistemasForm, CategoriaComponenteForm, ComponenteForm,
    EquipoForm,
)

logger = logging.getLogger(__name__)

# Campos cuyo cambio queda registrado en la bitácora de movimientos.
CAMPOS_MOV_EQUIPO = [
    ('ubicacion', 'Ubicación'), ('area', 'Área'),
    ('region', 'Región'), ('responsable', 'Responsable'),
]
CAMPOS_MOV_COMPONENTE = [
    ('ubicacion', 'Ubicación'), ('disponibilidad', 'Disponibilidad'),
]


def _snapshot(obj, campos):
    return {attr: getattr(obj, attr, None) for attr, _ in campos}


def _log_cambio_pc(user, componente, pc_antes, pc_despues):
    """Instalación/retiro de un componente: una fila por PC afectada."""
    if pc_antes == pc_despues:
        return
    if pc_antes:
        Movimiento.objects.create(
            equipo=pc_antes, componente=componente, campo='Componente',
            anterior=componente.nombre, nuevo='Retirado de esta PC', usuario=user,
        )
    if pc_despues:
        Movimiento.objects.create(
            equipo=pc_despues, componente=componente, campo='Componente',
            anterior='', nuevo=f'Instalado: {componente.nombre}', usuario=user,
        )


# ═════════════════════════════════════════════════════════════════════
#  PANEL
# ═════════════════════════════════════════════════════════════════════

@role_required(is_sistemas)
def panel(request):
    # Un solo recorrido a 'componentes' para total / stock / averiados.
    comp = Componente.objects.filter(is_deleted=False).aggregate(
        total=Count('pk'),
        stock=Count('pk', filter=Q(disponibilidad='Stock')),
        averiados=Count('pk', filter=Q(disponibilidad='Averiado')),
    )
    ctx = {
        'total_sucursales': Sucursal.objects.filter(is_deleted=False).count(),
        'total_ubicaciones': UbicacionSistemas.objects.filter(is_deleted=False).count(),
        'total_componentes': comp['total'],
        'total_pcs': PC.objects.filter(is_deleted=False).count(),
        'componentes_stock': comp['stock'],
        'componentes_averiados': comp['averiados'],
        'sucursales': (
            Sucursal.objects.filter(is_deleted=False)
            .select_related('region')
            .annotate(n_ubicaciones=Count('ubicaciones', filter=Q(ubicaciones__is_deleted=False)))
            .order_by('nombre')
        ),
    }
    return render(request, 'inventario/panel.html', ctx)


# ═════════════════════════════════════════════════════════════════════
#  CRUD SUCURSALES
# ═════════════════════════════════════════════════════════════════════

@role_required(is_sistemas)
def sucursal_list(request):
    qs = (
        Sucursal.objects.filter(is_deleted=False)
        .select_related('region')
        .annotate(n_ubicaciones=Count('ubicaciones', filter=Q(ubicaciones__is_deleted=False)))
        .order_by('nombre')
    )
    return render(request, 'inventario/sucursal_list.html', {'items': qs})


@role_required(is_sistemas)
def sucursal_create(request):
    if request.method == 'POST':
        form = SucursalForm(request.POST)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.created_by = request.user
            obj.updated_by = request.user
            obj.save()
            messages.success(request, f'Sucursal "{obj}" creada correctamente.')
            return redirect('inventario:sucursal_list')
        messages.error(request, 'Corrige los errores del formulario.')
    else:
        form = SucursalForm()
    return render(request, 'inventario/generic_form.html', {
        'form': form, 'titulo': 'Nueva Sucursal', 'action': 'Crear',
        'cancel_url': 'inventario:sucursal_list',
    })


@role_required(is_sistemas)
def sucursal_update(request, pk):
    obj = get_object_or_404(Sucursal, pk=pk, is_deleted=False)
    if request.method == 'POST':
        form = SucursalForm(request.POST, instance=obj)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.updated_by = request.user
            obj.save()
            messages.success(request, f'Sucursal "{obj}" actualizada.')
            return redirect('inventario:sucursal_list')
        messages.error(request, 'Corrige los errores del formulario.')
    else:
        form = SucursalForm(instance=obj)
    return render(request, 'inventario/generic_form.html', {
        'form': form, 'titulo': f'Editar: {obj}', 'action': 'Guardar',
        'cancel_url': 'inventario:sucursal_list',
    })


@role_required(is_sistemas)
def sucursal_delete(request, pk):
    obj = get_object_or_404(Sucursal, pk=pk, is_deleted=False)
    if request.method == 'POST':
        obj.is_deleted = True
        obj.updated_by = request.user
        obj.save()
        messages.success(request, f'Sucursal "{obj}" eliminada.')
        return redirect('inventario:sucursal_list')
    return render(request, 'inventario/confirm_delete.html', {
        'obj': obj, 'tipo': 'Sucursal', 'cancel_url': 'inventario:sucursal_list',
    })


# ═════════════════════════════════════════════════════════════════════
#  CRUD UBICACIONES
# ═════════════════════════════════════════════════════════════════════

@role_required(is_sistemas)
def ubicacion_list(request):
    qs = (
        UbicacionSistemas.objects.filter(is_deleted=False)
        # 'area__region' evita un N+1: Area.__str__ accede a self.region.
        .select_related('sucursal', 'sucursal__region', 'area', 'area__region', 'responsable')
        .annotate(n_componentes=Count('componentes', filter=Q(componentes__is_deleted=False)))
        .order_by('sucursal__nombre', 'nombre')
    )
    return render(request, 'inventario/ubicacion_list.html', {'items': qs})


@role_required(is_sistemas)
def ubicacion_create(request):
    if request.method == 'POST':
        form = UbicacionSistemasForm(request.POST)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.created_by = request.user
            obj.updated_by = request.user
            obj.save()
            messages.success(request, f'Ubicación "{obj}" creada correctamente.')
            return redirect('inventario:ubicacion_list')
        messages.error(request, 'Corrige los errores del formulario.')
    else:
        form = UbicacionSistemasForm()
    return render(request, 'inventario/generic_form.html', {
        'form': form, 'titulo': 'Nueva Ubicación', 'action': 'Crear',
        'cancel_url': 'inventario:ubicacion_list',
    })


@role_required(is_sistemas)
def ubicacion_update(request, pk):
    obj = get_object_or_404(UbicacionSistemas, pk=pk, is_deleted=False)
    if request.method == 'POST':
        form = UbicacionSistemasForm(request.POST, instance=obj)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.updated_by = request.user
            obj.save()
            messages.success(request, f'Ubicación "{obj}" actualizada.')
            return redirect('inventario:ubicacion_list')
        messages.error(request, 'Corrige los errores del formulario.')
    else:
        form = UbicacionSistemasForm(instance=obj)
    return render(request, 'inventario/generic_form.html', {
        'form': form, 'titulo': f'Editar: {obj}', 'action': 'Guardar',
        'cancel_url': 'inventario:ubicacion_list',
    })


@role_required(is_sistemas)
def ubicacion_delete(request, pk):
    obj = get_object_or_404(UbicacionSistemas, pk=pk, is_deleted=False)
    if request.method == 'POST':
        obj.is_deleted = True
        obj.updated_by = request.user
        obj.save()
        messages.success(request, f'Ubicación "{obj}" eliminada.')
        return redirect('inventario:ubicacion_list')
    return render(request, 'inventario/confirm_delete.html', {
        'obj': obj, 'tipo': 'Ubicación', 'cancel_url': 'inventario:ubicacion_list',
    })


# ═════════════════════════════════════════════════════════════════════
#  CRUD CATEGORÍAS
# ═════════════════════════════════════════════════════════════════════

@role_required(is_sistemas)
def categoria_list(request):
    qs = (
        CategoriaComponente.objects.filter(is_deleted=False)
        .annotate(n_componentes=Count('componentes', filter=Q(componentes__is_deleted=False)))
        .order_by('nombre')
    )
    return render(request, 'inventario/categoria_list.html', {'items': qs})


@role_required(is_sistemas)
def categoria_create(request):
    if request.method == 'POST':
        form = CategoriaComponenteForm(request.POST)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.created_by = request.user
            obj.updated_by = request.user
            obj.save()
            messages.success(request, f'Categoría "{obj}" creada correctamente.')
            return redirect('inventario:categoria_list')
        messages.error(request, 'Corrige los errores del formulario.')
    else:
        form = CategoriaComponenteForm()
    return render(request, 'inventario/generic_form.html', {
        'form': form, 'titulo': 'Nueva Categoría', 'action': 'Crear',
        'cancel_url': 'inventario:categoria_list',
    })


@role_required(is_sistemas)
def categoria_update(request, pk):
    obj = get_object_or_404(CategoriaComponente, pk=pk, is_deleted=False)
    if request.method == 'POST':
        form = CategoriaComponenteForm(request.POST, instance=obj)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.updated_by = request.user
            obj.save()
            messages.success(request, f'Categoría "{obj}" actualizada.')
            return redirect('inventario:categoria_list')
        messages.error(request, 'Corrige los errores del formulario.')
    else:
        form = CategoriaComponenteForm(instance=obj)
    return render(request, 'inventario/generic_form.html', {
        'form': form, 'titulo': f'Editar: {obj}', 'action': 'Guardar',
        'cancel_url': 'inventario:categoria_list',
    })


@role_required(is_sistemas)
def categoria_delete(request, pk):
    obj = get_object_or_404(CategoriaComponente, pk=pk, is_deleted=False)
    if request.method == 'POST':
        obj.is_deleted = True
        obj.updated_by = request.user
        obj.save()
        messages.success(request, f'Categoría "{obj}" eliminada.')
        return redirect('inventario:categoria_list')
    return render(request, 'inventario/confirm_delete.html', {
        'obj': obj, 'tipo': 'Categoría', 'cancel_url': 'inventario:categoria_list',
    })


# ═════════════════════════════════════════════════════════════════════
#  CRUD COMPONENTES
# ═════════════════════════════════════════════════════════════════════

@role_required(is_sistemas)
def componente_list(request):
    qs = (
        Componente.objects.filter(is_deleted=False)
        .select_related('categoria', 'ubicacion', 'ubicacion__sucursal', 'pc')
        .order_by('nombre')
    )

    disp = request.GET.get('disponibilidad')
    if disp in ('En uso', 'Stock', 'Averiado'):
        qs = qs.filter(disponibilidad=disp)

    asignado = request.GET.get('asignado')
    if asignado == 'si':
        qs = qs.filter(pc__isnull=False)
    elif asignado == 'no':
        qs = qs.filter(pc__isnull=True)

    q = request.GET.get('q')
    if q:
        qs = qs.filter(
            Q(nombre__icontains=q) | Q(codigo__icontains=q)
            | Q(nserie__icontains=q) | Q(marca__icontains=q)
        )

    return render(request, 'inventario/componente_list.html', {
        'items': qs,
        'filtro_disp': disp or '',
        'filtro_asignado': asignado or '',
        'filtro_q': q or '',
    })


@role_required(is_sistemas)
def componente_create(request):
    if request.method == 'POST':
        form = ComponenteForm(request.POST, request.FILES)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.created_by = request.user
            obj.updated_by = request.user
            obj.save()
            if obj.pc_id:
                _log_cambio_pc(request.user, obj, None, obj.pc)
            messages.success(request, f'Componente "{obj}" creado correctamente.')
            return redirect('inventario:componente_list')
        messages.error(request, 'Corrige los errores del formulario.')
    else:
        form = ComponenteForm()
    return render(request, 'inventario/generic_form.html', {
        'form': form, 'titulo': 'Nuevo Componente', 'action': 'Crear',
        'cancel_url': 'inventario:componente_list',
    })


@role_required(is_sistemas)
def componente_update(request, pk):
    obj = get_object_or_404(Componente, pk=pk, is_deleted=False)
    if request.method == 'POST':
        antes = _snapshot(obj, CAMPOS_MOV_COMPONENTE)
        pc_antes = obj.pc
        form = ComponenteForm(request.POST, request.FILES, instance=obj)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.updated_by = request.user
            obj.save()
            _log_cambio_pc(request.user, obj, pc_antes, obj.pc)
            registrar_movimientos(request.user, antes, obj,
                                  CAMPOS_MOV_COMPONENTE, componente=obj)
            messages.success(request, f'Componente "{obj}" actualizado.')
            return redirect('inventario:componente_list')
        messages.error(request, 'Corrige los errores del formulario.')
    else:
        form = ComponenteForm(instance=obj)
    return render(request, 'inventario/generic_form.html', {
        'form': form, 'titulo': f'Editar: {obj}', 'action': 'Guardar',
        'cancel_url': 'inventario:componente_list',
    })


@role_required(is_sistemas)
def componente_delete(request, pk):
    obj = get_object_or_404(Componente, pk=pk, is_deleted=False)
    if request.method == 'POST':
        obj.is_deleted = True
        obj.updated_by = request.user
        obj.save()
        messages.success(request, f'Componente "{obj}" eliminado.')
        return redirect('inventario:componente_list')
    return render(request, 'inventario/confirm_delete.html', {
        'obj': obj, 'tipo': 'Componente', 'cancel_url': 'inventario:componente_list',
    })


# ═════════════════════════════════════════════════════════════════════
#  CRUD EQUIPOS (PCs)  —  para luego anexarles componentes
# ═════════════════════════════════════════════════════════════════════

@role_required(is_sistemas)
def equipo_list(request):
    tipo_vista = request.GET.get('tipo_vista', 'pcs')
    q = request.GET.get('q', '')

    if tipo_vista == 'pcs':
        qs = (
            PC.objects.filter(is_deleted=False)
            .select_related('region', 'area', 'responsable', 'ubicacion', 'ubicacion__sucursal', 'gpu')
            .prefetch_related('componentes__categoria', 'accesorios')
            .annotate(n_componentes=Count('componentes', filter=Q(componentes__is_deleted=False)))
            .order_by('nombre')
        )
        if q:
            qs = qs.filter(
                Q(nombre__icontains=q) | Q(codigo_qr__icontains=q)
                | Q(tipo__icontains=q) | Q(categoria__icontains=q)
            )
        
        # Categorize components per PC for the template
        items = list(qs)
        for pc in items:
            pc.comp_ram = []
            pc.comp_disco = []
            pc.comp_monitor = []
            pc.comp_teclado = []
            pc.comp_mouse = []
            pc.comp_impresora = []
            pc.comp_tarjeta = []
            pc.comp_otros = []
            pc.comp_marca = ""
            pc.comp_modelo = ""
            pc.comp_serie = ""
            
            for c in pc.componentes.all():
                if not c.is_deleted:
                    cat = (c.categoria.nombre.lower() if c.categoria else "").strip()
                    # Try to extract general PC brand/model/serial from motherboard or generic chassis if present
                    if "motherboard" in cat or "placa" in cat or "chasis" in cat or "case" in cat:
                        if c.marca and not pc.comp_marca: pc.comp_marca = c.marca
                        if c.modelo and not pc.comp_modelo: pc.comp_modelo = c.modelo
                        if c.nserie and not pc.comp_serie: pc.comp_serie = c.nserie

                    if "ram" in cat or "memoria" in cat:
                        pc.comp_ram.append(c)
                    elif "disco" in cat or "almacenamiento" in cat or "hdd" in cat or "ssd" in cat:
                        pc.comp_disco.append(c)
                    elif "monitor" in cat or "pantalla" in cat:
                        pc.comp_monitor.append(c)
                    elif "teclado" in cat:
                        pc.comp_teclado.append(c)
                    elif "mouse" in cat or "raton" in cat:
                        pc.comp_mouse.append(c)
                    elif "impresora" in cat:
                        pc.comp_impresora.append(c)
                    elif "tarjeta" in cat or "video" in cat or "gpu" in cat or "red" in cat:
                        pc.comp_tarjeta.append(c)
                    else:
                        pc.comp_otros.append(c)

        componentes_libres = None
    else:
        qs = (
            Componente.objects.filter(is_deleted=False, pc__isnull=True)
            .select_related('categoria', 'ubicacion', 'ubicacion__sucursal')
            .order_by('nombre')
        )
        if q:
            qs = qs.filter(
                Q(nombre__icontains=q) | Q(codigo__icontains=q)
                | Q(nserie__icontains=q) | Q(marca__icontains=q)
            )
        items = None
        componentes_libres = qs

    return render(request, 'inventario/equipo_list.html', {
        'items': items,
        'componentes_libres': componentes_libres,
        'filtro_q': q,
        'tipo_vista': tipo_vista
    })


@role_required(is_sistemas)
def equipo_create(request):
    if request.method == 'POST':
        form = EquipoForm(request.POST, request.FILES)
        if form.is_valid():
            obj = form.save(commit=False)
            # Código de inventario: prefijo escrito + 4 números, o derivado.
            obj.codigo_qr = resolver_codigo_inventario(
                obj.codigo_qr, obj.categoria or obj.nombre,
                modelo=PC, campo='codigo_qr', filtros_extra={'is_deleted': False},
            )
            obj.created_by = request.user
            obj.updated_by = request.user
            obj.save()
            messages.success(request, f'Equipo "{obj}" creado (código {obj.codigo_qr}).')
            return redirect('inventario:equipo_list')
        messages.error(request, 'Corrige los errores del formulario.')
    else:
        form = EquipoForm()
    return render(request, 'inventario/generic_form.html', {
        'form': form, 'titulo': 'Nuevo Equipo', 'action': 'Crear',
        'cancel_url': 'inventario:equipo_list',
    })


@role_required(is_sistemas)
def equipo_update(request, pk):
    obj = get_object_or_404(PC, pk=pk, is_deleted=False)
    if request.method == 'POST':
        antes = _snapshot(obj, CAMPOS_MOV_EQUIPO)
        form = EquipoForm(request.POST, request.FILES, instance=obj)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.updated_by = request.user
            obj.save()
            registrar_movimientos(request.user, antes, obj,
                                  CAMPOS_MOV_EQUIPO, equipo=obj)
            # La ubicación de la PC arrastra la de sus componentes instalados.
            if antes.get('ubicacion') != obj.ubicacion:
                obj.componentes.filter(is_deleted=False).update(ubicacion=obj.ubicacion)
            messages.success(request, f'Equipo "{obj}" actualizado.')
            return redirect('inventario:equipo_list')
        messages.error(request, 'Corrige los errores del formulario.')
    else:
        form = EquipoForm(instance=obj)
    return render(request, 'inventario/generic_form.html', {
        'form': form, 'titulo': f'Editar: {obj}', 'action': 'Guardar',
        'cancel_url': 'inventario:equipo_list',
    })


@role_required(is_sistemas)
def equipo_delete(request, pk):
    obj = get_object_or_404(PC, pk=pk, is_deleted=False)
    if request.method == 'POST':
        obj.is_deleted = True
        obj.updated_by = request.user
        obj.save()
        messages.success(request, f'Equipo "{obj}" eliminado.')
        return redirect('inventario:equipo_list')
    return render(request, 'inventario/confirm_delete.html', {
        'obj': obj, 'tipo': 'Equipo', 'cancel_url': 'inventario:equipo_list',
    })


# ═════════════════════════════════════════════════════════════════════
#  MOVIMIENTOS (bitácora de cambios de equipos y componentes)
# ═════════════════════════════════════════════════════════════════════

@role_required(is_sistemas)
def movimiento_list(request):
    qs = (
        Movimiento.objects
        .select_related('equipo', 'componente', 'usuario')
        .order_by('-fecha')
    )

    campo = request.GET.get('campo') or ''
    if campo:
        qs = qs.filter(campo=campo)

    equipo = request.GET.get('equipo') or ''
    if equipo.isdigit():
        qs = qs.filter(equipo_id=equipo)

    componente = request.GET.get('componente') or ''
    if componente.isdigit():
        qs = qs.filter(componente_id=componente)

    q = request.GET.get('q')
    if q:
        qs = qs.filter(
            Q(equipo__nombre__icontains=q) | Q(componente__nombre__icontains=q)
            | Q(anterior__icontains=q) | Q(nuevo__icontains=q)
        )

    return render(request, 'inventario/movimiento_list.html', {
        'items': qs[:300],
        'total': qs.count(),
        'campos': ['Ubicación', 'Área', 'Región', 'Responsable',
                   'Componente', 'Disponibilidad'],
        'filtro_campo': campo,
        'filtro_q': q or '',
        'filtro_equipo': equipo,
        'filtro_componente': componente,
    })
