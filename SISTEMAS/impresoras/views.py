# impresoras/views.py
import json
import logging
from datetime import date, timedelta
from collections import defaultdict

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.http import JsonResponse
from django.db.models import Sum, Count, F, Q
from django.db.models.functions import TruncMonth
from django.utils import timezone

from core.decorators import role_required, is_sistemas
from core.models import Impresora

from .models import ProveedorImp, TonerTinta, MovimientoToner
from .forms import (
    ImpresoraForm, ProveedorImpForm, TonerTintaForm,
    MovimientoEntradaForm, MovimientoSalidaForm,
)

logger = logging.getLogger(__name__)


# ═════════════════════════════════════════════════════════════════════
#  PANEL / DASHBOARD
# ═════════════════════════════════════════════════════════════════════

@role_required(is_sistemas)
def panel(request):
    """Dashboard analítico de consumos y compras de toner/tinta."""
    hoy = date.today()
    qs_mov = MovimientoToner.objects.all()

    # Filtros de Dashboard
    mes_str = request.GET.get('mes')
    desde_str = request.GET.get('desde')
    hasta_str = request.GET.get('hasta')

    # Status de si hay filtro activo (para no limitar a solo 6 meses)
    filtro_activo = False

    if mes_str:
        try:
            year, month = map(int, mes_str.split('-'))
            qs_mov = qs_mov.filter(fecha__year=year, fecha__month=month)
            filtro_activo = True
        except ValueError:
            pass
    else:
        if desde_str:
            qs_mov = qs_mov.filter(fecha__gte=desde_str)
            filtro_activo = True
        if hasta_str:
            qs_mov = qs_mov.filter(fecha__lte=hasta_str)
            filtro_activo = True

    # Base QuerySet para Gráficos
    # Si no hay filtros explícitos, por defecto mostrar últimos 6 meses en los gráficos y Top 5
    if filtro_activo:
        qs_graficos = qs_mov
    else:
        fecha_inicio = hoy - timedelta(days=180)
        qs_graficos = qs_mov.filter(fecha__gte=fecha_inicio)

    # ── KPIs globales ──
    total_productos = TonerTinta.objects.count()
    stock_total = TonerTinta.objects.aggregate(s=Sum('cantidad'))['s'] or 0
    stock_bajo = TonerTinta.objects.filter(cantidad__lte=2).count()

    # ── KPIs del periodo (basado en el form) ──
    entradas_periodo = qs_mov.filter(tipo='Compra').aggregate(s=Sum('cantidad'))['s'] or 0
    salidas_periodo = qs_mov.filter(tipo='Consumo').aggregate(s=Sum('cantidad'))['s'] or 0

    # Consumos por area
    consumos_area = (
        qs_graficos.filter(tipo='Consumo')
        .values(area_nombre=F('area__nombre'))
        .order_by()
        .annotate(total=Sum('cantidad'))
        .order_by('-total')[:10]
    )

    # Consumos por mes
    consumos_mes = (
        qs_graficos.filter(tipo='Consumo')
        .annotate(mes=TruncMonth('fecha'))
        .values('mes')
        .order_by()
        .annotate(total=Sum('cantidad'))
        .order_by('mes')
    )

    # Top 5 productos más consumidos
    top_productos = (
        qs_graficos.filter(tipo='Consumo')
        .values(
            producto_nombre=F('toner_tinta__nombre_pro'),
            producto_codigo=F('toner_tinta__codigo'),
        )
        .order_by()
        .annotate(total=Sum('cantidad'))
        .order_by('-total')[:5]
    )

    productos_bajo_stock = TonerTinta.objects.filter(cantidad__lte=2).order_by('cantidad')[:10]

    ctx = {
        'total_productos': total_productos,
        'stock_total': stock_total,
        'stock_bajo': stock_bajo,
        'entradas_periodo': entradas_periodo,
        'salidas_periodo': salidas_periodo,
        'consumos_area': list(consumos_area),
        'consumos_mes_labels': json.dumps([
            m['mes'].strftime('%b %Y') for m in consumos_mes
        ]),
        'consumos_mes_data': json.dumps([m['total'] for m in consumos_mes]),
        'consumos_area_labels': json.dumps([
            (c['area_nombre'] or 'Sin área') for c in consumos_area
        ]),
        'consumos_area_data': json.dumps([c['total'] for c in consumos_area]),
        'top_productos': top_productos,
        'productos_bajo_stock': productos_bajo_stock,
    }
    return render(request, 'impresoras/panel.html', ctx)



# ═════════════════════════════════════════════════════════════════════
#  CRUD IMPRESORAS
# ═════════════════════════════════════════════════════════════════════

@role_required(is_sistemas)
def impresora_list(request):
    qs = Impresora.objects.select_related(
        'area', 'region', 'responsable', 'proveedor_imp'
    ).prefetch_related('toneres_compatibles').filter(is_deleted=False).order_by('-created_at')
    return render(request, 'impresoras/impresora_list.html', {'items': qs})


@role_required(is_sistemas)
def impresora_create(request):
    if request.method == 'POST':
        form = ImpresoraForm(request.POST)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.created_by = request.user
            obj.updated_by = request.user
            obj.save()
            messages.success(request, f'Impresora "{obj}" creada correctamente.')
            return redirect('impresoras:impresora_list')
        else:
            messages.error(request, 'Corrige los errores del formulario.')
    else:
        form = ImpresoraForm()
    return render(request, 'impresoras/impresora_form.html', {
        'form': form, 'titulo': 'Nueva Impresora', 'action': 'Crear',
    })


@role_required(is_sistemas)
def impresora_update(request, pk):
    obj = get_object_or_404(Impresora, pk=pk, is_deleted=False)
    if request.method == 'POST':
        form = ImpresoraForm(request.POST, instance=obj)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.updated_by = request.user
            obj.save()
            messages.success(request, f'Impresora "{obj}" actualizada.')
            return redirect('impresoras:impresora_list')
        else:
            messages.error(request, 'Corrige los errores del formulario.')
    else:
        form = ImpresoraForm(instance=obj)
    return render(request, 'impresoras/impresora_form.html', {
        'form': form, 'titulo': f'Editar: {obj}', 'action': 'Guardar',
    })


@role_required(is_sistemas)
def impresora_delete(request, pk):
    obj = get_object_or_404(Impresora, pk=pk, is_deleted=False)
    if request.method == 'POST':
        obj.is_deleted = True
        obj.updated_by = request.user
        obj.save()
        messages.success(request, f'Impresora "{obj}" eliminada.')
        return redirect('impresoras:impresora_list')
    return render(request, 'impresoras/confirm_delete.html', {
        'obj': obj, 'tipo': 'Impresora',
        'cancel_url': 'impresoras:impresora_list',
    })


# ═════════════════════════════════════════════════════════════════════
#  CRUD PROVEEDORES
# ═════════════════════════════════════════════════════════════════════

@role_required(is_sistemas)
def proveedor_list(request):
    qs = ProveedorImp.objects.all().order_by('nombre')
    return render(request, 'impresoras/proveedor_list.html', {'items': qs})


@role_required(is_sistemas)
def proveedor_create(request):
    if request.method == 'POST':
        form = ProveedorImpForm(request.POST)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.created_by = request.user
            obj.updated_by = request.user
            obj.save()
            messages.success(request, f'Proveedor "{obj}" creado correctamente.')
            return redirect('impresoras:proveedor_list')
        else:
            messages.error(request, 'Corrige los errores del formulario.')
    else:
        form = ProveedorImpForm()
    return render(request, 'impresoras/generic_form.html', {
        'form': form, 'titulo': 'Nuevo Proveedor', 'action': 'Crear',
        'cancel_url': 'impresoras:proveedor_list',
    })


@role_required(is_sistemas)
def proveedor_update(request, pk):
    obj = get_object_or_404(ProveedorImp, pk=pk)
    if request.method == 'POST':
        form = ProveedorImpForm(request.POST, instance=obj)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.updated_by = request.user
            obj.save()
            messages.success(request, f'Proveedor "{obj}" actualizado.')
            return redirect('impresoras:proveedor_list')
        else:
            messages.error(request, 'Corrige los errores del formulario.')
    else:
        form = ProveedorImpForm(instance=obj)
    return render(request, 'impresoras/generic_form.html', {
        'form': form, 'titulo': f'Editar: {obj}', 'action': 'Guardar',
        'cancel_url': 'impresoras:proveedor_list',
    })


@role_required(is_sistemas)
def proveedor_delete(request, pk):
    obj = get_object_or_404(ProveedorImp, pk=pk)
    if request.method == 'POST':
        obj.delete()
        messages.success(request, f'Proveedor "{obj}" eliminado.')
        return redirect('impresoras:proveedor_list')
    return render(request, 'impresoras/confirm_delete.html', {
        'obj': obj, 'tipo': 'Proveedor',
        'cancel_url': 'impresoras:proveedor_list',
    })


# ═════════════════════════════════════════════════════════════════════
#  CRUD TONERES / TINTAS
# ═════════════════════════════════════════════════════════════════════

@role_required(is_sistemas)
def toner_list(request):
    qs = TonerTinta.objects.select_related('proveedor').order_by('categoria', 'nombre_pro')
    return render(request, 'impresoras/toner_list.html', {'items': qs})


@role_required(is_sistemas)
def toner_create(request):
    if request.method == 'POST':
        form = TonerTintaForm(request.POST)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.created_by = request.user
            obj.updated_by = request.user
            obj.save()
            messages.success(request, f'Producto "{obj}" creado correctamente.')
            return redirect('impresoras:toner_list')
        else:
            messages.error(request, 'Corrige los errores del formulario.')
    else:
        form = TonerTintaForm()
    return render(request, 'impresoras/generic_form.html', {
        'form': form, 'titulo': 'Nuevo Toner / Tinta', 'action': 'Crear',
        'cancel_url': 'impresoras:toner_list',
    })


@role_required(is_sistemas)
def toner_update(request, pk):
    obj = get_object_or_404(TonerTinta, pk=pk)
    if request.method == 'POST':
        form = TonerTintaForm(request.POST, instance=obj)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.updated_by = request.user
            obj.save()
            messages.success(request, f'Producto "{obj}" actualizado.')
            return redirect('impresoras:toner_list')
        else:
            messages.error(request, 'Corrige los errores del formulario.')
    else:
        form = TonerTintaForm(instance=obj)
    return render(request, 'impresoras/generic_form.html', {
        'form': form, 'titulo': f'Editar: {obj}', 'action': 'Guardar',
        'cancel_url': 'impresoras:toner_list',
    })


@role_required(is_sistemas)
def toner_delete(request, pk):
    obj = get_object_or_404(TonerTinta, pk=pk)
    if request.method == 'POST':
        try:
            obj.delete()
            messages.success(request, f'Producto eliminado.')
        except Exception:
            messages.error(request, 'No se puede eliminar: tiene movimientos asociados.')
        return redirect('impresoras:toner_list')
    return render(request, 'impresoras/confirm_delete.html', {
        'obj': obj, 'tipo': 'Toner / Tinta',
        'cancel_url': 'impresoras:toner_list',
    })


# ═════════════════════════════════════════════════════════════════════

@role_required(is_sistemas)
def area_update(request, pk):
    obj = get_object_or_404(AreaImp, pk=pk)
    if request.method == 'POST':
        form = AreaImpForm(request.POST, instance=obj)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.updated_by = request.user
            obj.save()
            messages.success(request, f'Área "{obj}" actualizada.')
            return redirect('impresoras:area_list')
        else:
            messages.error(request, 'Corrige los errores del formulario.')
    else:
        form = AreaImpForm(instance=obj)
    return render(request, 'impresoras/generic_form.html', {
        'form': form, 'titulo': f'Editar: {obj}', 'action': 'Guardar',
        'cancel_url': 'impresoras:area_list',
    })


@role_required(is_sistemas)
def area_delete(request, pk):
    obj = get_object_or_404(AreaImp, pk=pk)
    if request.method == 'POST':
        obj.delete()
        messages.success(request, f'Área eliminada.')
        return redirect('impresoras:area_list')
    return render(request, 'impresoras/confirm_delete.html', {
        'obj': obj, 'tipo': 'Área',
        'cancel_url': 'impresoras:area_list',
    })


# ═════════════════════════════════════════════════════════════════════
#  MOVIMIENTOS (Entradas / Salidas)
# ═════════════════════════════════════════════════════════════════════

@role_required(is_sistemas)
def movimiento_list(request):
    qs = MovimientoToner.objects.select_related(
        'toner_tinta', 'area', 'impresora', 'proveedor'
    ).order_by('-fecha', '-created_at')

    # Filtros opcionales
    tipo = request.GET.get('tipo')
    if tipo in ('Compra', 'Consumo'):
        qs = qs.filter(tipo=tipo)

    desde = request.GET.get('desde')
    hasta = request.GET.get('hasta')
    if desde:
        qs = qs.filter(fecha__gte=desde)
    if hasta:
        qs = qs.filter(fecha__lte=hasta)

    return render(request, 'impresoras/movimiento_list.html', {
        'items': qs[:200],
        'filtro_tipo': tipo or '',
        'filtro_desde': desde or '',
        'filtro_hasta': hasta or '',
    })


@role_required(is_sistemas)
def movimiento_entrada(request):
    """Registrar una COMPRA (entrada de stock)."""
    if request.method == 'POST':
        form = MovimientoEntradaForm(request.POST)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.created_by = request.user
            obj.updated_by = request.user
            obj.save()
            messages.success(
                request,
                f'Entrada registrada: {obj.cantidad}x {obj.toner_tinta} '
                f'(Doc #{obj.n_doc or "s/n"}).'
            )
            return redirect('impresoras:movimiento_list')
        else:
            messages.error(request, 'Corrige los errores del formulario.')
    else:
        form = MovimientoEntradaForm(initial={'fecha': date.today(), 'unidad': 'Und'})
    return render(request, 'impresoras/movimiento_form.html', {
        'form': form,
        'titulo': '📥 Registrar Entrada (Compra)',
        'action': 'Registrar Entrada',
        'tipo_mov': 'entrada',
    })


@role_required(is_sistemas)
def movimiento_salida(request):
    """Registrar un CONSUMO (salida de stock)."""
    if request.method == 'POST':
        form = MovimientoSalidaForm(request.POST)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.created_by = request.user
            obj.updated_by = request.user
            # Verificar stock disponible
            producto = obj.toner_tinta
            if producto.cantidad < obj.cantidad:
                messages.error(
                    request,
                    f'Stock insuficiente para {producto}. '
                    f'Disponible: {producto.cantidad}, Solicitado: {obj.cantidad}.'
                )
            else:
                obj.save()
                messages.success(
                    request,
                    f'Salida registrada: {obj.cantidad}x {obj.toner_tinta} → '
                    f'{obj.area or "Sin área"} (Doc #{obj.n_doc or "s/n"}).'
                )
                return redirect('impresoras:movimiento_list')
        else:
            messages.error(request, 'Corrige los errores del formulario.')
    else:
        form = MovimientoSalidaForm(initial={'fecha': date.today(), 'unidad': 'Und'})
    return render(request, 'impresoras/movimiento_form.html', {
        'form': form,
        'titulo': '📤 Registrar Salida (Consumo)',
        'action': 'Registrar Salida',
        'tipo_mov': 'salida',
    })


@role_required(is_sistemas)
def movimiento_update(request, pk):
    obj = get_object_or_404(MovimientoToner, pk=pk)
    FormClass = MovimientoEntradaForm if obj.tipo == 'Compra' else MovimientoSalidaForm
    if request.method == 'POST':
        form = FormClass(request.POST, instance=obj)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.updated_by = request.user
            obj.save()
            messages.success(request, f'Movimiento #{obj.pk} actualizado.')
            return redirect('impresoras:movimiento_list')
        else:
            messages.error(request, 'Corrige los errores del formulario.')
    else:
        form = FormClass(instance=obj)
    tipo_label = 'Entrada' if obj.tipo == 'Compra' else 'Salida'
    return render(request, 'impresoras/movimiento_form.html', {
        'form': form,
        'titulo': f'Editar {tipo_label} #{obj.pk}',
        'action': 'Guardar',
        'tipo_mov': 'entrada' if obj.tipo == 'Compra' else 'salida',
    })


@role_required(is_sistemas)
def movimiento_delete(request, pk):
    obj = get_object_or_404(MovimientoToner, pk=pk)
    if request.method == 'POST':
        obj.delete()
        messages.success(request, 'Movimiento eliminado y stock revertido.')
        return redirect('impresoras:movimiento_list')
    return render(request, 'impresoras/confirm_delete.html', {
        'obj': obj, 'tipo': 'Movimiento',
        'cancel_url': 'impresoras:movimiento_list',
    })
