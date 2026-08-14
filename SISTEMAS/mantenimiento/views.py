# mantenimiento/views.py
import base64
import os
from datetime import date, timedelta
from io import BytesIO

from django.shortcuts import render, get_object_or_404, redirect
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.db.models import Prefetch
from django.http import Http404, HttpResponse
from django.contrib.auth.decorators import login_required
from core.decorators import role_required, is_sistemas

from core.models import PC, Accesorio

from .models import Mantenimiento
from .forms import MantenimientoForm, ProgramarSiguienteForm


def _region_from_user(user):
    try:
        region = getattr(getattr(user, "profile", None), "region", None)
        return getattr(region, "nombre", None) or str(region) or "Sin región"
    except Exception:
        return "Sin región"


@role_required(is_sistemas)
def inventario(request):
    # Panel lateral de categorías (lo que ya tenías)
    categorias = [
        {"slug": "responsables",   "titulo": "Responsables",     "desc": "Gestiona responsables del inventario."},
        {"slug": "areas",          "titulo": "Áreas",            "desc": "Define las áreas/departamentos."},
        {"slug": "accesorios",     "titulo": "Accesorios",       "desc": "Periféricos y complementos de PCs."},
        {"slug": "tarjetas-video", "titulo": "Tarjetas de Video","desc": "Gestión de GPUs dedicadas."},
        {"slug": "monitores",      "titulo": "Monitores",        "desc": "Pantallas y displays."},
        {"slug": "tablets",        "titulo": "Tablets",          "desc": "Tablets y dispositivos móviles."},
        {"slug": "switches",       "titulo": "Switches",         "desc": "Conmutadores de red."},
        {"slug": "routers",        "titulo": "Routers",          "desc": "Enrutadores y gateways."},
        {"slug": "lectores-lto",   "titulo": "Lectores LTO",     "desc": "Backups y cintas LTO."},
        {"slug": "encoders",       "titulo": "En/Decoders",      "desc": "Codificadores/decodificadores de video."},
        {"slug": "impresoras",     "titulo": "Impresoras",       "desc": "Gestión de impresoras."},
    ]

    # Prefetch de accesorios para evitar N+1
    acc_qs = Accesorio.objects.select_related(
        "area", "region", "responsable"
    ).order_by("tipo", "marca", "modelo")

    pcs = (
        PC.objects
        .select_related("gpu", "area", "responsable", "region")
        .prefetch_related(Prefetch("accesorios", queryset=acc_qs))
        .order_by("area__nombre", "responsable__nombre", "nombre")
    )

    items = []
    numero = 1

    for pc in pcs:
        # --- Campos directos / derivados ---
        ciudad = getattr(pc.region, "nombre", None) or str(getattr(pc, "region", "") or "") or "—"
        area = getattr(pc, "area", None) or "—"
        responsable = getattr(pc, "responsable", None) or "—"
        nombre_equipo = getattr(pc, "nombre", None) or "—"
        descripcion = getattr(pc, "descripcion", None) or "—"

        # campo de red (si tienes pc.red o pc.ip)
        red = getattr(pc, "red", None) or getattr(pc, "ip", None) or "—"

        marca = getattr(pc, "marca", None) or "—"
        modelo = getattr(pc, "modelo", None) or "—"
        serie = getattr(pc, "serie", None) or "—"
        procesador = getattr(pc, "procesador", None) or "—"

        # ----- RAM / Disco desde JSON -----
        rams = getattr(pc, "rams", None) or []
        roms = getattr(pc, "rom", None) or []

        memoria_ram = ", ".join(str(x) for x in rams) or "—"
        capacidad_disco = ", ".join(str(x) for x in roms) or "—"

        # ----- Sistema, Office, Antivirus, Precio, Categoría -----
        so = getattr(pc, "so", None) or getattr(pc, "sistema_operativo", None) or "—"
        office = getattr(pc, "office", None) or "—"
        antivirus = "Sí" if bool(getattr(pc, "antivirus", False)) else "No"

        precio_val = getattr(pc, "precio", None)
        if isinstance(precio_val, (int, float)):
            # 1.234,56
            precio = f"{precio_val:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        else:
            precio = precio_val or "—"

        categoria = getattr(pc, "categoria", None) or "PC"

        # ----- Fechas: compra + renovación (3 años) -----
        fecha_compra = getattr(pc, "comprado_en", None) or getattr(pc, "fecha_compra", None)

        if fecha_compra:
            try:
                renovacion = fecha_compra.replace(year=fecha_compra.year + 3)
            except Exception:
                renovacion = fecha_compra + timedelta(days=365 * 3)
        else:
            renovacion = None

        renovacion_txt = (
            renovacion.isoformat()
            if hasattr(renovacion, "isoformat") else (str(renovacion) if renovacion else "—")
        )

        # ----- Observaciones / historial -----
        observaciones = (
            getattr(pc, "observaciones", None)
            or getattr(pc, "historial", None)
            or "—"
        )

        # Código QR / Disponible / Estado
        codigo_qr = getattr(pc, "codigo_qr", None) or "—"
        disponible = "Sí" if bool(
            getattr(pc, "disponibilidad", False) or getattr(pc, "disponible", False)
        ) else "No"
        estado = getattr(pc, "estado", None) or "—"

        # ----- Accesorios agrupados -----
        buckets = {
            "monitores": [],
            "teclados": [],
            "impresoras": [],
            "mouses": [],
            "tarjetas": [],
            "otros": [],
        }

        for acc in getattr(pc, "accesorios", []).all():
            t = (acc.tipo or "").strip().lower()
            etiqueta = (
                "mouses" if "mouse" in t else
                "teclados" if t in {"teclado", "keyboard"} else
                "monitores" if "monitor" in t else
                "impresoras" if "impresora" in t or "printer" in t else
                "tarjetas" if "tarjeta" in t or "gpu" in t or "video" in t else
                "otros"
            )

            txt = f"{acc.marca or ''} {acc.modelo or ''} {('#' + acc.serie) if acc.serie else ''}".strip() \
                  or (acc.tipo or "Accesorio")
            buckets[etiqueta].append(txt)

        # Si PC tiene GPU relacionada, también la metemos en "tarjetas"
        try:
            if getattr(pc, "gpu", None):
                buckets["tarjetas"].append(str(pc.gpu))
        except Exception:
            pass

        # Accesorios 1–3 desde el bucket "otros"
        acc_otros = buckets["otros"][:3]
        acc1 = acc_otros[0] if len(acc_otros) >= 1 else "—"
        acc2 = acc_otros[1] if len(acc_otros) >= 2 else "—"
        acc3 = acc_otros[2] if len(acc_otros) >= 3 else "—"

        # ----- Imagen (foto BinaryField -> base64) -----
        imagen_b64 = None
        foto_bytes = getattr(pc, "foto", None)
        if foto_bytes:
            try:
                imagen_b64 = base64.b64encode(foto_bytes).decode("utf-8")
            except Exception:
                imagen_b64 = None

        items.append({
            "num": numero,
            "ciudad": ciudad,
            "area": area,
            "responsable": responsable,
            "nombre_equipo": nombre_equipo,
            "descripcion": descripcion,
            "red": red,
            "marca": marca,
            "modelo": modelo,
            "serie": serie,
            "procesador": procesador,
            "memoria_ram": memoria_ram,
            "capacidad_disco": capacidad_disco,
            "monitores": ", ".join(buckets["monitores"]) or "—",
            "teclados": ", ".join(buckets["teclados"]) or "—",
            "impresoras": ", ".join(buckets["impresoras"]) or "—",
            "mouses": ", ".join(buckets["mouses"]) or "—",
            "tarjetas": ", ".join(buckets["tarjetas"]) or "—",
            "accesorio1": acc1,
            "accesorio2": acc2,
            "accesorio3": acc3,
            "estado": estado,
            "categoria": categoria,
            "so": so,
            "office": office,
            "precio": precio,
            "fecha_compra": fecha_compra or "—",
            "antivirus": antivirus,
            "disponible": disponible,
            "renovacion": renovacion_txt,
            "observaciones": observaciones,
            "codigo_qr": codigo_qr,
            "imagen": imagen_b64,   # 👈 para la columna IMAGEN
        })
        numero += 1

    ctx = {
        "region": _region_from_user(request.user),
        "categorias": categorias,
        "items": items,
    }
    return render(request, "mantenimiento/inventario.html", ctx)


# ═════════════════════════════════════════════════════════════════════
#  CRUD MANTENIMIENTOS (registro polimórfico sobre PC/Impresora/Router/Switch)
# ═════════════════════════════════════════════════════════════════════

def _filtrar_mantenimientos(request):
    """Filtros compartidos entre la lista y los reportes exportables."""
    hoy = date.today()
    periodo = request.GET.get('periodo') or ''
    desde = request.GET.get('desde') or ''
    hasta = request.GET.get('hasta') or ''
    if periodo == 'semana':
        desde = (hoy - timedelta(days=hoy.weekday())).isoformat()
        hasta = hoy.isoformat()
    elif periodo == 'mes':
        desde = hoy.replace(day=1).isoformat()
        hasta = hoy.isoformat()

    qs = (
        Mantenimiento.objects.filter(is_deleted=False)
        .select_related('responsable', 'content_type')
    )

    tipo = request.GET.get('tipo')
    if tipo in ('Preventivo', 'Correctivo'):
        qs = qs.filter(tipo=tipo)

    estado = request.GET.get('estado')
    if estado in ('Programado', 'En progreso', 'Realizado'):
        qs = qs.filter(estado=estado)

    responsable = request.GET.get('responsable') or ''
    if responsable.isdigit():
        qs = qs.filter(responsable_id=responsable)

    if desde:
        qs = qs.filter(fecha__gte=desde)
    if hasta:
        qs = qs.filter(fecha__lte=hasta)

    filtros = {
        'tipo': tipo or '', 'estado': estado or '', 'responsable': responsable,
        'desde': desde, 'hasta': hasta, 'periodo': periodo,
    }
    return qs, filtros


@role_required(is_sistemas)
def mantenimiento_list(request):
    qs, filtros = _filtrar_mantenimientos(request)
    qs = qs.order_by('-fecha', '-created_at')

    return render(request, 'mantenimiento/mantenimiento_list.html', {
        'items': qs[:300],
        'total_registros': qs.count(),
        'programados_pendientes': Mantenimiento.objects.filter(
            is_deleted=False, estado='Programado').count(),
        'tecnicos': get_user_model().objects.filter(groups__name='Sistemas').exclude(username='admin').order_by('username'),
        'filtro_tipo': filtros['tipo'],
        'filtro_estado': filtros['estado'],
        'filtro_responsable': filtros['responsable'],
        'filtro_desde': filtros['desde'],
        'filtro_hasta': filtros['hasta'],
        'filtro_periodo': filtros['periodo'],
    })


def _aplicar_accion(obj, request):
    """Fija estado y responsable según el botón pulsado en el formulario."""
    accion = request.POST.get('accion')
    if accion == 'programar':
        obj.estado = 'Programado'
        obj.responsable = None  # tarea disponible para todo el grupo Sistemas
    elif accion == 'progreso':
        obj.estado = 'En progreso'
        obj.responsable = request.user
    else:
        obj.estado = 'Realizado'
        obj.responsable = request.user


@role_required(is_sistemas)
def mantenimiento_create(request):
    if request.method == 'POST':
        form = MantenimientoForm(request.POST)
        if form.is_valid():
            obj = form.save(commit=False)
            _aplicar_accion(obj, request)
            obj.created_by = request.user
            obj.updated_by = request.user
            obj.save()
            if obj.estado == 'Realizado':
                messages.success(request, 'Mantenimiento completado y registrado.')
                # Al terminar, se ofrece programar el siguiente (opcional).
                return redirect('mantenimiento:programar_siguiente', pk=obj.pk)
            if obj.estado == 'Programado':
                messages.success(request, 'Mantenimiento programado: quedó como tarea para el grupo Sistemas.')
            else:
                messages.success(request, 'Progreso guardado. Puedes retomarlo y completarlo cuando quieras.')
            return redirect('mantenimiento:mantenimiento_list')
        messages.error(request, 'Corrige los errores del formulario.')
    else:
        initial = {'fecha': date.today()}
        if request.GET.get('equipo'):  # llega desde el historial de un equipo
            initial['equipo'] = request.GET['equipo']
        form = MantenimientoForm(initial=initial)
    return render(request, 'mantenimiento/mantenimiento_form.html', {
        'form': form, 'titulo': 'Nuevo Mantenimiento', 'action': 'Registrar',
    })


@role_required(is_sistemas)
def mantenimiento_update(request, pk):
    obj = get_object_or_404(Mantenimiento, pk=pk, is_deleted=False)
    if obj.estado == 'Realizado':
        messages.warning(request, 'Un mantenimiento realizado no se puede modificar.')
        return redirect('mantenimiento:mantenimiento_list')
    if request.method == 'POST':
        form = MantenimientoForm(request.POST, instance=obj)
        if form.is_valid():
            obj = form.save(commit=False)
            _aplicar_accion(obj, request)
            obj.updated_by = request.user
            obj.save()
            if obj.estado == 'Realizado':
                messages.success(request, 'Mantenimiento completado.')
                return redirect('mantenimiento:programar_siguiente', pk=obj.pk)
            messages.success(request, 'Progreso guardado. Puedes retomarlo y completarlo cuando quieras.')
            return redirect('mantenimiento:mantenimiento_list')
        messages.error(request, 'Corrige los errores del formulario.')
    else:
        form = MantenimientoForm(instance=obj)
    return render(request, 'mantenimiento/mantenimiento_form.html', {
        'form': form, 'titulo': f'Mantenimiento #{obj.pk}', 'action': 'Guardar',
    })


@role_required(is_sistemas)
def mantenimiento_realizar(request, pk):
    """Marca un mantenimiento pendiente como realizado por quien está logueado."""
    obj = get_object_or_404(Mantenimiento, pk=pk, is_deleted=False)
    if request.method == 'POST' and obj.estado != 'Realizado':
        obj.estado = 'Realizado'
        obj.responsable = request.user  # lo completa quien lo agarra
        obj.updated_by = request.user
        obj.save()
        messages.success(request, 'Mantenimiento marcado como realizado.')
        return redirect('mantenimiento:programar_siguiente', pk=obj.pk)
    return redirect('mantenimiento:mantenimiento_list')


@role_required(is_sistemas)
def programar_siguiente(request, pk):
    """
    Tras terminar un mantenimiento, ofrece programar el próximo para el mismo
    equipo asignándolo a alguien de Sistemas (mismo flujo que en Técnica).
    """
    origen = get_object_or_404(Mantenimiento, pk=pk, is_deleted=False)
    if request.method == 'POST':
        if request.POST.get('omitir'):
            return redirect('mantenimiento:mantenimiento_list')
        form = ProgramarSiguienteForm(request.POST)
        if form.is_valid():
            Mantenimiento.objects.create(
                fecha=form.cleaned_data['fecha'],
                tipo=form.cleaned_data['tipo'],
                estado='Programado',
                responsable=None,  # tarea abierta: cualquiera de Sistemas la toma
                descripcion=form.cleaned_data['descripcion'],
                content_type_id=origen.content_type_id,
                object_id=origen.object_id,
                created_by=request.user,
                updated_by=request.user,
            )
            messages.success(
                request,
                f'Mantenimiento programado para el {form.cleaned_data["fecha"]:%d/%m/%Y}.',
            )
            return redirect('mantenimiento:mantenimiento_list')
    else:
        form = ProgramarSiguienteForm(initial={
            'fecha': date.today() + timedelta(days=90),  # sugerencia trimestral
        })
    return render(request, 'mantenimiento/programar_siguiente.html', {
        'form': form, 'origen': origen,
    })


@role_required(is_sistemas)
def mantenimiento_detalle(request, pk):
    """Ficha de solo lectura de un mantenimiento."""
    obj = get_object_or_404(
        Mantenimiento.objects.select_related('responsable', 'content_type'),
        pk=pk, is_deleted=False,
    )
    return render(request, 'mantenimiento/mantenimiento_detalle.html', {'obj': obj})


@role_required(is_sistemas)
def mantenimiento_exportar_pdf(request, pk):
    """PDF individual de un mantenimiento ya completado (inmutable)."""
    obj = get_object_or_404(
        Mantenimiento.objects.select_related('responsable', 'content_type').prefetch_related('dispositivo'),
        pk=pk, is_deleted=False,
    )
    if obj.estado != 'Realizado':
        raise Http404
    equipo_txt = f"{obj.content_type.model.capitalize()}: {obj.dispositivo or '(no encontrado)'}"
    titulo = f'Mantenimiento #{obj.pk}'
    meta = [
        ("Equipo", equipo_txt),
        ("Fecha", obj.fecha.strftime('%d/%m/%Y')),
        ("Tipo", obj.tipo),
        ("Estado", obj.estado),
        ("Técnico responsable", _nombre_usuario(obj.responsable)),
        ("Generado el", date.today().strftime('%d/%m/%Y')),
    ]
    filas = [(
        obj.fecha.strftime('%d/%m/%Y'), obj.tipo, equipo_txt,
        _nombre_usuario(obj.responsable), obj.materiales or "—", obj.descripcion or "—",
    )]
    return _reporte_pdf(titulo, meta, filas, f'mantenimiento_{obj.pk}')


@role_required(is_sistemas)
def mantenimiento_delete(request, pk):
    obj = get_object_or_404(Mantenimiento, pk=pk, is_deleted=False)
    if obj.estado == 'Realizado':
        messages.warning(request, 'Un mantenimiento realizado no se puede eliminar.')
        return redirect('mantenimiento:mantenimiento_list')
    if request.method == 'POST':
        obj.is_deleted = True
        obj.updated_by = request.user
        obj.save()
        messages.success(request, 'Mantenimiento eliminado.')
        return redirect('mantenimiento:mantenimiento_list')
    return render(request, 'mantenimiento/confirm_delete.html', {
        'obj': obj, 'tipo': 'Mantenimiento',
        'cancel_url': 'mantenimiento:mantenimiento_list',
    })


# ═════════════════════════════════════════════════════════════════════
#  REPORTES (PDF / DOCX) — semanal, mensual o rango libre, por técnico
# ═════════════════════════════════════════════════════════════════════

def _nombre_usuario(user):
    if not user:
        return "—"
    return user.get_full_name() or user.username


def _datos_reporte(request):
    qs, filtros = _filtrar_mantenimientos(request)
    qs = qs.prefetch_related('dispositivo').order_by(
        'responsable__username', 'fecha'
    )
    items = list(qs)

    titulos = {'semana': 'Reporte Semanal de Mantenimientos',
               'mes': 'Reporte Mensual de Mantenimientos'}
    titulo = titulos.get(filtros['periodo'], 'Reporte de Mantenimientos')

    tecnico = "Todos"
    if filtros['responsable']:
        u = get_user_model().objects.filter(pk=filtros['responsable']).first()
        tecnico = _nombre_usuario(u)

    meta = [
        ("Período", f"{filtros['desde'] or 'inicio'} al {filtros['hasta'] or 'hoy'}"),
        ("Técnico encargado", tecnico),
        ("Tipo", filtros['tipo'] or "Todos"),
        ("Total registros", str(len(items))),
        ("Preventivos", str(sum(1 for i in items if i.tipo == 'Preventivo'))),
        ("Correctivos", str(sum(1 for i in items if i.tipo == 'Correctivo'))),
        ("Generado por", _nombre_usuario(request.user)),
        ("Fecha de generación", date.today().strftime('%d/%m/%Y')),
    ]

    filas = [(
        i.fecha.strftime('%d/%m/%Y'),
        i.tipo,
        f"{i.content_type.model.capitalize()}: {i.dispositivo or '(no encontrado)'}",
        _nombre_usuario(i.responsable),
        i.materiales or "—",
        i.descripcion or "—",
    ) for i in items]

    sufijo = filtros['periodo'] or 'rango'
    filename = f"reporte_mantenimientos_{sufijo}_{date.today().isoformat()}"
    return titulo, meta, filas, filename


ENCABEZADOS = ("Fecha", "Tipo", "Equipo", "Técnico", "Materiales", "Trabajos realizados")

# Paleta corporativa (misma de base_sistemas.html / tecnica/views_pdf.py)
AZUL = '#00A7FF'       # Bolivisión Blue (primario de SISTEMAS)
AZUL_OSCURO = '#007bbd'
MORADO = '#5E2D96'     # acento
GRIS_CLARO = '#F8FAFC'
GRIS_MEDIO = '#E2E8F0'
GRIS_TEXTO = '#64748B'
OSCURO = '#1E293B'

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
LOGO_PATH = os.path.join(BASE_DIR, 'Bolivisión2025.png')


def _reporte_pdf(titulo, meta, filas, filename):
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4, landscape
    from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
    from reportlab.lib.units import cm, mm
    from reportlab.platypus import (
        HRFlowable, Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
    )

    azul = colors.HexColor(AZUL)
    base = getSampleStyleSheet()
    st_titulo = ParagraphStyle('titulo', parent=base['Normal'], fontSize=18,
                               fontName='Helvetica-Bold', textColor=azul, spaceAfter=2)
    st_sub = ParagraphStyle('sub', parent=base['Normal'], fontSize=10,
                            textColor=colors.HexColor(GRIS_TEXTO))
    st_label = ParagraphStyle('label', parent=base['Normal'], fontSize=8,
                              fontName='Helvetica-Bold', textColor=colors.HexColor(GRIS_TEXTO))
    st_valor = ParagraphStyle('valor', parent=base['Normal'], fontSize=9,
                              textColor=colors.HexColor(OSCURO))
    st_celda = ParagraphStyle('celda', parent=base['Normal'], fontSize=8,
                              textColor=colors.HexColor(OSCURO), leading=11)
    st_footer = ParagraphStyle('footer', parent=base['Normal'], fontSize=7.5,
                               textColor=colors.HexColor(GRIS_TEXTO), alignment=1)

    PAGE_W = landscape(A4)[0]
    MARGIN = 1.2 * cm
    BODY_W = PAGE_W - 2 * MARGIN

    # Cabecera: logo + título / subtítulo
    if os.path.isfile(LOGO_PATH):
        logo = Image(LOGO_PATH)
        logo._restrictSize(42 * mm, 20 * mm)
    else:
        logo = Paragraph('<b>BOLINET TEC</b>', st_titulo)
    cabecera = Table(
        [[logo, [Paragraph(titulo, st_titulo),
                 Paragraph('Departamento de Sistemas · Bolivisión', st_sub)]]],
        colWidths=[46 * mm, BODY_W - 46 * mm],
    )
    cabecera.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING', (0, 0), (-1, -1), 0),
        ('RIGHTPADDING', (0, 0), (-1, -1), 0),
    ]))
    story = [cabecera, HRFlowable(width=BODY_W, thickness=2, color=azul, spaceAfter=8)]

    # Meta en tabla clave→valor de dos columnas (estilo tecnica)
    mitad = (len(meta) + 1) // 2
    filas_meta = []
    for i in range(mitad):
        fila = [Paragraph(meta[i][0], st_label), Paragraph(meta[i][1], st_valor)]
        if i + mitad < len(meta):
            fila += [Paragraph(meta[i + mitad][0], st_label),
                     Paragraph(meta[i + mitad][1], st_valor)]
        else:
            fila += ['', '']
        filas_meta.append(fila)
    col = BODY_W / 4
    meta_tbl = Table(filas_meta, colWidths=[col * 0.7, col * 1.3, col * 0.7, col * 1.3])
    meta_tbl.setStyle(TableStyle([
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('ROWBACKGROUNDS', (0, 0), (-1, -1),
         [colors.white, colors.HexColor(GRIS_CLARO)]),
        ('LINEBELOW', (0, 0), (-1, -2), 0.3, colors.HexColor(GRIS_MEDIO)),
        ('TOPPADDING', (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
    ]))
    story += [meta_tbl, Spacer(1, 0.5 * cm)]

    data = [ENCABEZADOS] + [
        [Paragraph(str(c), st_celda) for c in fila] for fila in filas
    ]
    tabla = Table(data, colWidths=[2.2*cm, 2.4*cm, 5.5*cm, 4*cm, 6*cm, 7*cm], repeatRows=1)
    tabla.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), azul),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('FONTSIZE', (0, 0), (-1, -1), 8),
        ('GRID', (0, 0), (-1, -1), 0.4, colors.HexColor(GRIS_MEDIO)),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('ROWBACKGROUNDS', (0, 1), (-1, -1),
         [colors.white, colors.HexColor(GRIS_CLARO)]),
        ('TOPPADDING', (0, 0), (-1, -1), 4),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
    ]))
    story.append(tabla)

    story += [
        HRFlowable(width=BODY_W, thickness=0.4, color=colors.HexColor(GRIS_MEDIO),
                   spaceBefore=8, spaceAfter=4),
        Paragraph(
            f'Generado el {date.today().strftime("%d/%m/%Y")} · '
            'BOLINET TEC – Departamento de Sistemas · Bolivisión', st_footer),
    ]

    buffer = BytesIO()
    SimpleDocTemplate(
        buffer, pagesize=landscape(A4), title=titulo,
        author='BOLINET TEC – Departamento de Sistemas',
        leftMargin=MARGIN, rightMargin=MARGIN, topMargin=1*cm, bottomMargin=1*cm,
    ).build(story)
    resp = HttpResponse(buffer.getvalue(), content_type='application/pdf')
    resp['Content-Disposition'] = f'attachment; filename="{filename}.pdf"'
    return resp


def _sombrear_celda(celda, hex_sin_numeral):
    """Fondo de celda en DOCX (python-docx no lo expone directamente)."""
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn
    shd = OxmlElement('w:shd')
    shd.set(qn('w:fill'), hex_sin_numeral)
    celda._tc.get_or_add_tcPr().append(shd)


def _reporte_docx(titulo, meta, filas, filename):
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Cm, Pt, RGBColor

    azul = RGBColor(0x00, 0xA7, 0xFF)
    gris = RGBColor(0x64, 0x74, 0x8B)

    doc = Document()
    for seccion in doc.sections:
        seccion.left_margin = seccion.right_margin = Cm(1.5)

    if os.path.isfile(LOGO_PATH):
        p_logo = doc.add_paragraph()
        p_logo.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p_logo.add_run().add_picture(LOGO_PATH, width=Cm(5))

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(titulo)
    r.bold = True
    r.font.size = Pt(18)
    r.font.color.rgb = azul

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run('Departamento de Sistemas · Bolivisión')
    r.font.size = Pt(10)
    r.font.color.rgb = gris

    tabla_meta = doc.add_table(rows=0, cols=2)
    tabla_meta.style = 'Table Grid'
    for k, v in meta:
        c_label, c_valor = tabla_meta.add_row().cells
        run = c_label.paragraphs[0].add_run(k)
        run.bold = True
        run.font.color.rgb = gris
        _sombrear_celda(c_label, 'F8FAFC')
        c_valor.text = v

    doc.add_paragraph()

    tabla = doc.add_table(rows=1, cols=len(ENCABEZADOS))
    tabla.style = 'Table Grid'
    for celda, texto in zip(tabla.rows[0].cells, ENCABEZADOS):
        run = celda.paragraphs[0].add_run(texto)
        run.bold = True
        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        _sombrear_celda(celda, '00A7FF')
    for fila in filas:
        for celda, texto in zip(tabla.add_row().cells, fila):
            celda.text = str(texto)

    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(
        f'Generado el {date.today().strftime("%d/%m/%Y")} · '
        'BOLINET TEC – Departamento de Sistemas · Bolivisión'
    )
    r.font.size = Pt(8)
    r.font.color.rgb = gris

    buffer = BytesIO()
    doc.save(buffer)
    resp = HttpResponse(
        buffer.getvalue(),
        content_type='application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    )
    resp['Content-Disposition'] = f'attachment; filename="{filename}.docx"'
    return resp


@role_required(is_sistemas)
def mantenimiento_reporte(request, formato):
    titulo, meta, filas, filename = _datos_reporte(request)
    if formato == 'docx':
        return _reporte_docx(titulo, meta, filas, filename)
    return _reporte_pdf(titulo, meta, filas, filename)


# ═════════════════════════════════════════════════════════════════════
#  HISTORIAL POR EQUIPO (como detalle_equipo en tecnica)
# ═════════════════════════════════════════════════════════════════════

MODELOS_EQUIPO = ('pc', 'impresora', 'router', 'switch')

# Campos a mostrar en la ficha del equipo (se toman los que existan en el modelo).
CAMPOS_FICHA = (
    ('nombre', 'Nombre'), ('tipo', 'Tipo'), ('marca', 'Marca'),
    ('modelo', 'Modelo'), ('serie', 'N° de serie'), ('nserie', 'N° de serie'),
    ('codigo_qr', 'Código'), ('ip', 'Dirección IP'), ('mac', 'MAC'),
    ('isp', 'ISP'), ('procesador', 'Procesador'), ('so', 'Sistema operativo'),
    ('estado', 'Estado'), ('area', 'Área'), ('responsable', 'Responsable'),
    ('region', 'Región'), ('ubicacion', 'Ubicación'), ('descripcion', 'Descripción'),
)


@role_required(is_sistemas)
def equipo_historial(request, modelo, pk):
    """Ficha de un equipo + historial completo de sus mantenimientos."""
    if modelo not in MODELOS_EQUIPO:
        raise Http404
    ct = get_object_or_404(ContentType, app_label='core', model=modelo)
    equipo = get_object_or_404(ct.model_class(), pk=pk)

    mantenimientos = (
        Mantenimiento.objects
        .filter(is_deleted=False, content_type=ct, object_id=pk)
        .select_related('responsable')
        .order_by('-fecha', '-created_at')
    )

    ficha, vistos = [], set()
    for attr, label in CAMPOS_FICHA:
        valor = getattr(equipo, attr, None)
        if valor and label not in vistos:
            ficha.append((label, valor))
            vistos.add(label)

    # Bitácora de movimientos del inventario (solo PCs la tienen).
    movimientos = []
    if modelo == 'pc':
        from inventario.models import Movimiento
        movimientos = (
            Movimiento.objects.filter(equipo_id=pk)
            .select_related('componente', 'usuario')[:100]
        )

    return render(request, 'mantenimiento/equipo_historial.html', {
        'equipo': equipo,
        'tipo_equipo': modelo,
        'ficha': ficha,
        'mantenimientos': mantenimientos,
        'movimientos': movimientos,
        'total': mantenimientos.count(),
        'preventivos': mantenimientos.filter(tipo='Preventivo').count(),
        'correctivos': mantenimientos.filter(tipo='Correctivo').count(),
        'programados': mantenimientos.filter(estado='Programado').count(),
        'ultimo': mantenimientos.first(),
        'equipo_key': f'{ct.pk}:{pk}',  # para prellenar el form de nuevo mantenimiento
    })
