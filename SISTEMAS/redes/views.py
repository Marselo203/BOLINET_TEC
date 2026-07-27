# redes/views.py
import logging

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.db.models import Count, Q

from core.decorators import role_required, is_sistemas

from .models import Isp, IpPublica, Red, Vlan, IpDispositivo
from .forms import IspForm, IpPublicaForm, RedForm, VlanForm, IpDispositivoForm

logger = logging.getLogger(__name__)


# ═════════════════════════════════════════════════════════════════════
#  PANEL
# ═════════════════════════════════════════════════════════════════════

@role_required(is_sistemas)
def panel(request):
    ctx = {
        'total_isps': Isp.objects.filter(is_deleted=False).count(),
        'total_ips_publicas': IpPublica.objects.filter(is_deleted=False).count(),
        'total_redes': Red.objects.filter(is_deleted=False).count(),
        'total_vlans': Vlan.objects.filter(is_deleted=False).count(),
        'total_ips_disp': IpDispositivo.objects.filter(is_deleted=False).count(),
        'isps': (
            Isp.objects.filter(is_deleted=False)
            .select_related('region')
            .annotate(
                n_redes=Count('redes', filter=Q(redes__is_deleted=False), distinct=True),
                n_ips=Count('ips_publicas', filter=Q(ips_publicas__is_deleted=False), distinct=True),
            )
            .order_by('nombre')
        ),
    }
    return render(request, 'redes/panel.html', ctx)


# ═════════════════════════════════════════════════════════════════════
#  TOPOLOGÍA (esquema gráfico de cómo está conectado todo)
# ═════════════════════════════════════════════════════════════════════

_DEV_ICON = {'pc': '💻', 'impresora': '🖨️', 'router': '📡', 'switch': '🔀'}


def _mermaid_label(text, maxlen=42):
    """Sanitiza texto para usarlo dentro de una etiqueta de nodo Mermaid."""
    t = str(text or '').strip()
    for ch in ('"', '[', ']', '{', '}', '|', ';', '<', '>', '(', ')', '\n', '\r'):
        t = t.replace(ch, ' ')
    t = ' '.join(t.split())
    if len(t) > maxlen:
        t = t[:maxlen - 1] + '…'
    return t or '—'


@role_required(is_sistemas)
def topologia(request):
    """Genera un diagrama Mermaid con la topología real de la red."""
    from core.models import Router  # import local para evitar ciclos de carga

    isps = list(Isp.objects.filter(is_deleted=False))
    redes = list(Red.objects.filter(is_deleted=False).select_related('isp'))
    vlans = list(Vlan.objects.filter(is_deleted=False).select_related('switch', 'red'))
    ips = list(
        IpDispositivo.objects.filter(is_deleted=False)
        .select_related('red', 'content_type')
        .prefetch_related('dispositivo')
    )
    routers = list(
        Router.objects.filter(is_deleted=False).select_related('isp', 'red')
    )

    lines = ['flowchart LR']
    defined_switches = set()

    # --- Nodos ISP ---
    for isp in isps:
        vel = f'<br/><small>{_mermaid_label(isp.velocidad)}</small>' if isp.velocidad else ''
        lines.append(f'  isp{isp.pk}["🌐 {_mermaid_label(isp.nombre)}{vel}"]:::isp')

    # --- Routers (enlazan ISP → Red) ---
    for rt in routers:
        lines.append(f'  rt{rt.pk}["📡 {_mermaid_label(rt.nombre or rt)}"]:::router')
        if rt.isp_id:
            lines.append(f'  isp{rt.isp_id} --> rt{rt.pk}')
        if rt.red_id:
            lines.append(f'  rt{rt.pk} --> red{rt.red_id}')

    # --- Redes LAN ---
    for red in redes:
        sub = f'<br/><small>{_mermaid_label(red.ip_subred)}</small>' if red.ip_subred else ''
        lines.append(f'  red{red.pk}["🔗 {_mermaid_label(red.nombre)}{sub}"]:::red')
        if red.isp_id:
            lines.append(f'  isp{red.isp_id} --> red{red.pk}')

    # --- VLANs (Red → VLAN → Switch) ---
    for v in vlans:
        etiqueta = v.nombre or f'VLAN {v.numero_vlan}'
        lines.append(f'  vlan{v.pk}["🏷️ {_mermaid_label(etiqueta)} ({v.numero_vlan})"]:::vlan')
        if v.red_id:
            lines.append(f'  red{v.red_id} --> vlan{v.pk}')
        if v.switch_id:
            if v.switch_id not in defined_switches:
                lines.append(f'  sw{v.switch_id}["🔀 {_mermaid_label(v.switch)}"]:::switch')
                defined_switches.add(v.switch_id)
            lines.append(f'  vlan{v.pk} --> sw{v.switch_id}')

    # --- IPs de dispositivos (Red → Dispositivo) ---
    for ip in ips:
        modelo = ip.content_type.model if ip.content_type_id else ''
        icon = _DEV_ICON.get(modelo, '🖥️')
        nombre = _mermaid_label(ip.dispositivo if ip.dispositivo else f'{modelo} #{ip.object_id}')
        lines.append(f'  dev{ip.pk}["{icon} {nombre}<br/><small>{_mermaid_label(ip.direccion_ip)}</small>"]:::dev')
        if ip.red_id:
            lines.append(f'  red{ip.red_id} --> dev{ip.pk}')
        else:
            lines.append(f'  net_sinred["⚠️ Sin red asignada"]:::warn')
            lines.append(f'  net_sinred --> dev{ip.pk}')

    # --- Estilos de clases ---
    lines += [
        'classDef isp fill:#dbeafe,stroke:#2563eb,stroke-width:2px,color:#1e3a8a;',
        'classDef router fill:#ede9fe,stroke:#7c3aed,color:#4c1d95;',
        'classDef red fill:#cffafe,stroke:#0891b2,color:#155e75;',
        'classDef vlan fill:#dcfce7,stroke:#16a34a,color:#166534;',
        'classDef switch fill:#fef9c3,stroke:#ca8a04,color:#854d0e;',
        'classDef dev fill:#f1f5f9,stroke:#64748b,color:#334155;',
        'classDef warn fill:#fee2e2,stroke:#dc2626,color:#991b1b;',
    ]

    diagram = '\n'.join(lines)
    has_data = bool(isps or redes or vlans or ips or routers)

    return render(request, 'redes/topologia.html', {
        'diagram': diagram,
        'has_data': has_data,
        'counts': {
            'isps': len(isps), 'routers': len(routers), 'redes': len(redes),
            'vlans': len(vlans), 'dispositivos': len(ips),
        },
    })


# ═════════════════════════════════════════════════════════════════════
#  Helper genérico de CRUD (reduce repetición)
# ═════════════════════════════════════════════════════════════════════

def _create(request, FormClass, titulo, redirect_name):
    if request.method == 'POST':
        form = FormClass(request.POST)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.created_by = request.user
            obj.updated_by = request.user
            obj.save()
            messages.success(request, f'"{obj}" creado correctamente.')
            return redirect(redirect_name)
        messages.error(request, 'Corrige los errores del formulario.')
    else:
        form = FormClass()
    return render(request, 'redes/generic_form.html', {
        'form': form, 'titulo': titulo, 'action': 'Crear', 'cancel_url': redirect_name,
    })


def _update(request, Model, FormClass, pk, titulo_prefix, redirect_name):
    obj = get_object_or_404(Model, pk=pk, is_deleted=False)
    if request.method == 'POST':
        form = FormClass(request.POST, instance=obj)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.updated_by = request.user
            obj.save()
            messages.success(request, f'"{obj}" actualizado.')
            return redirect(redirect_name)
        messages.error(request, 'Corrige los errores del formulario.')
    else:
        form = FormClass(instance=obj)
    return render(request, 'redes/generic_form.html', {
        'form': form, 'titulo': f'{titulo_prefix}: {obj}', 'action': 'Guardar',
        'cancel_url': redirect_name,
    })


def _delete(request, Model, pk, tipo, redirect_name):
    obj = get_object_or_404(Model, pk=pk, is_deleted=False)
    if request.method == 'POST':
        obj.is_deleted = True
        obj.updated_by = request.user
        obj.save()
        messages.success(request, f'{tipo} "{obj}" eliminado.')
        return redirect(redirect_name)
    return render(request, 'redes/confirm_delete.html', {
        'obj': obj, 'tipo': tipo, 'cancel_url': redirect_name,
    })


# ═════════════════════════════════════════════════════════════════════
#  ISP
# ═════════════════════════════════════════════════════════════════════

@role_required(is_sistemas)
def isp_list(request):
    qs = (
        Isp.objects.filter(is_deleted=False)
        .select_related('region')
        .annotate(
            n_redes=Count('redes', filter=Q(redes__is_deleted=False), distinct=True),
            n_ips=Count('ips_publicas', filter=Q(ips_publicas__is_deleted=False), distinct=True),
        )
        .order_by('nombre')
    )
    return render(request, 'redes/isp_list.html', {'items': qs})


@role_required(is_sistemas)
def isp_create(request):
    return _create(request, IspForm, 'Nuevo ISP', 'redes:isp_list')


@role_required(is_sistemas)
def isp_update(request, pk):
    return _update(request, Isp, IspForm, pk, 'Editar ISP', 'redes:isp_list')


@role_required(is_sistemas)
def isp_delete(request, pk):
    return _delete(request, Isp, pk, 'ISP', 'redes:isp_list')


# ═════════════════════════════════════════════════════════════════════
#  IP PÚBLICA
# ═════════════════════════════════════════════════════════════════════

@role_required(is_sistemas)
def ippublica_list(request):
    qs = (
        IpPublica.objects.filter(is_deleted=False)
        .select_related('isp')
        .order_by('direccion_ip')
    )
    return render(request, 'redes/ippublica_list.html', {'items': qs})


@role_required(is_sistemas)
def ippublica_create(request):
    return _create(request, IpPublicaForm, 'Nueva IP Pública', 'redes:ippublica_list')


@role_required(is_sistemas)
def ippublica_update(request, pk):
    return _update(request, IpPublica, IpPublicaForm, pk, 'Editar IP Pública', 'redes:ippublica_list')


@role_required(is_sistemas)
def ippublica_delete(request, pk):
    return _delete(request, IpPublica, pk, 'IP Pública', 'redes:ippublica_list')


# ═════════════════════════════════════════════════════════════════════
#  RED (LAN)
# ═════════════════════════════════════════════════════════════════════

@role_required(is_sistemas)
def red_list(request):
    qs = (
        Red.objects.filter(is_deleted=False)
        .select_related('isp')
        .annotate(
            n_vlans=Count('vlans', filter=Q(vlans__is_deleted=False), distinct=True),
            n_ips=Count('ips_dispositivo', filter=Q(ips_dispositivo__is_deleted=False), distinct=True),
        )
        .order_by('nombre')
    )
    return render(request, 'redes/red_list.html', {'items': qs})


@role_required(is_sistemas)
def red_create(request):
    return _create(request, RedForm, 'Nueva Red (LAN)', 'redes:red_list')


@role_required(is_sistemas)
def red_update(request, pk):
    return _update(request, Red, RedForm, pk, 'Editar Red', 'redes:red_list')


@role_required(is_sistemas)
def red_delete(request, pk):
    return _delete(request, Red, pk, 'Red', 'redes:red_list')


# ═════════════════════════════════════════════════════════════════════
#  VLAN
# ═════════════════════════════════════════════════════════════════════

@role_required(is_sistemas)
def vlan_list(request):
    qs = (
        Vlan.objects.filter(is_deleted=False)
        .select_related('switch', 'red', 'isp')
        .order_by('switch', 'numero_vlan')
    )
    return render(request, 'redes/vlan_list.html', {'items': qs})


@role_required(is_sistemas)
def vlan_create(request):
    return _create(request, VlanForm, 'Nueva VLAN', 'redes:vlan_list')


@role_required(is_sistemas)
def vlan_update(request, pk):
    return _update(request, Vlan, VlanForm, pk, 'Editar VLAN', 'redes:vlan_list')


@role_required(is_sistemas)
def vlan_delete(request, pk):
    return _delete(request, Vlan, pk, 'VLAN', 'redes:vlan_list')


# ═════════════════════════════════════════════════════════════════════
#  IP DE DISPOSITIVO
# ═════════════════════════════════════════════════════════════════════

@role_required(is_sistemas)
def ipdispositivo_list(request):
    qs = (
        IpDispositivo.objects.filter(is_deleted=False)
        .select_related('red', 'content_type')
        # prefetch del GenericForeignKey: la plantilla muestra item.dispositivo.
        .prefetch_related('dispositivo')
        .order_by('direccion_ip')
    )
    return render(request, 'redes/ipdispositivo_list.html', {'items': qs})


@role_required(is_sistemas)
def ipdispositivo_create(request):
    return _create(request, IpDispositivoForm, 'Nueva IP de Dispositivo', 'redes:ipdispositivo_list')


@role_required(is_sistemas)
def ipdispositivo_update(request, pk):
    return _update(request, IpDispositivo, IpDispositivoForm, pk, 'Editar IP de Dispositivo', 'redes:ipdispositivo_list')


@role_required(is_sistemas)
def ipdispositivo_delete(request, pk):
    return _delete(request, IpDispositivo, pk, 'IP de Dispositivo', 'redes:ipdispositivo_list')
