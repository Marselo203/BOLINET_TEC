# tecnica/views_pdf.py
"""
PDF export for completed Mantenimiento records.
Uses ReportLab to generate a clean, professional PDF report.
"""
import os
from io import BytesIO
from datetime import date

from django.http import HttpResponse, Http404
from django.shortcuts import get_object_or_404
from django.contrib.auth.decorators import login_required

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm, cm
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_RIGHT
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, Image, KeepTogether
)
from reportlab.platypus.flowables import HRFlowable

from .models import Mantenimiento
from tecnica.region_scope import ensure_mantenimiento_visible, user_is_visualizador

# ── Color palette ──────────────────────────────────────────────────────────
PURPLE    = colors.HexColor('#5E2D96')
PURPLE_LT = colors.HexColor('#EDE9FE')
BLUE      = colors.HexColor('#00A7FF')
GREEN     = colors.HexColor('#22C55E')
AMBER     = colors.HexColor('#F59E0B')
RED       = colors.HexColor('#EF4444')
GREY_LT   = colors.HexColor('#F8FAFC')
GREY_MID  = colors.HexColor('#E2E8F0')
GREY_TXT  = colors.HexColor('#64748B')
DARK      = colors.HexColor('#1E293B')
WHITE     = colors.white

# ── Logo path ──────────────────────────────────────────────────────────────
BASE_DIR  = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOGO_PATH = os.path.join(BASE_DIR, 'Bolivisión2025.png')


def _clean(value, fallback='—'):
    """Return a printable string, replacing None/empty with fallback."""
    if value is None:
        return fallback
    s = str(value).strip()
    return s if s else fallback


def _estado_color(estado):
    """Return a 6-char hex string (no #) for a maintenance status."""
    mapping = {
        'COMPLETADO':            '22c55e',
        'COMPLETADO_CON_RETRASO': 'f59e0b',
        'EN CURSO':              '00a7ff',
        'PENDIENTE':             '64748b',
        'EXPIRADO':              'ef4444',
    }
    return mapping.get(estado, '64748b')


def _estado_label(estado):
    labels = {
        'COMPLETADO':            'Completado',
        'COMPLETADO_CON_RETRASO': 'Completado con Retraso',
        'EN CURSO':              'En Curso',
        'PENDIENTE':             'Pendiente',
        'EXPIRADO':              'Expirado',
    }
    return labels.get(estado, estado)


def _build_styles():
    base = getSampleStyleSheet()
    styles = {
        'title': ParagraphStyle(
            'title', parent=base['Normal'],
            fontSize=18, fontName='Helvetica-Bold',
            textColor=PURPLE, spaceAfter=2,
        ),
        'subtitle': ParagraphStyle(
            'subtitle', parent=base['Normal'],
            fontSize=10, fontName='Helvetica',
            textColor=GREY_TXT, spaceAfter=0,
        ),
        'section': ParagraphStyle(
            'section', parent=base['Normal'],
            fontSize=9, fontName='Helvetica-Bold',
            textColor=PURPLE, spaceBefore=10, spaceAfter=4,
            borderPad=4, leading=13,
        ),
        'cell_label': ParagraphStyle(
            'cell_label', parent=base['Normal'],
            fontSize=8, fontName='Helvetica-Bold',
            textColor=GREY_TXT,
        ),
        'cell_value': ParagraphStyle(
            'cell_value', parent=base['Normal'],
            fontSize=9, fontName='Helvetica',
            textColor=DARK,
        ),
        'body': ParagraphStyle(
            'body', parent=base['Normal'],
            fontSize=9, fontName='Helvetica',
            textColor=DARK, leading=14,
        ),
        'footer': ParagraphStyle(
            'footer', parent=base['Normal'],
            fontSize=7.5, fontName='Helvetica',
            textColor=GREY_TXT, alignment=TA_CENTER,
        ),
        'status_badge': ParagraphStyle(
            'status_badge', parent=base['Normal'],
            fontSize=10, fontName='Helvetica-Bold',
            alignment=TA_RIGHT,
        ),
    }
    return styles


def _kv_table(data, col_widths, styles):
    """Build a two-column key→value table."""
    rows = []
    for label, value in data:
        rows.append([
            Paragraph(label, styles['cell_label']),
            Paragraph(str(value), styles['cell_value']),
        ])
    tbl = Table(rows, colWidths=col_widths)
    tbl.setStyle(TableStyle([
        ('VALIGN',     (0, 0), (-1, -1), 'TOP'),
        ('LEFTPADDING', (0, 0), (-1, -1), 4),
        ('RIGHTPADDING', (0, 0), (-1, -1), 4),
        ('TOPPADDING',  (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('ROWBACKGROUNDS', (0, 0), (-1, -1), [WHITE, GREY_LT]),
        ('LINEBELOW', (0, 0), (-1, -2), 0.3, GREY_MID),
        ('GRID', (0, 0), (-1, -1), 0, WHITE),
    ]))
    return tbl


def _section_header(text, styles):
    """Styled section header bar."""
    tbl = Table(
        [[Paragraph(f'  {text}', styles['section'])]],
        colWidths=[170 * mm]
    )
    tbl.setStyle(TableStyle([
        ('BACKGROUND',   (0, 0), (-1, -1), PURPLE_LT),
        ('LEFTPADDING',  (0, 0), (-1, -1), 6),
        ('RIGHTPADDING', (0, 0), (-1, -1), 6),
        ('TOPPADDING',   (0, 0), (-1, -1), 3),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
        ('ROUNDEDCORNERS', [4]),
    ]))
    return tbl


def _text_block(label, text, styles, page_width):
    """Full-width text block for long report fields."""
    elements = []
    elements.append(_section_header(label, styles))
    safe = _clean(text)
    elements.append(Paragraph(safe, styles['body']))
    elements.append(Spacer(1, 4))
    return elements


def generate_mantenimiento_pdf(mantenimiento):
    """
    Build and return a BytesIO buffer containing the PDF for
    the given Mantenimiento instance.
    """
    buffer = BytesIO()
    PAGE_W, PAGE_H = A4
    MARGIN = 20 * mm

    doc = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=MARGIN,
        rightMargin=MARGIN,
        topMargin=18 * mm,
        bottomMargin=20 * mm,
        title=f'Mantenimiento #{mantenimiento.id}',
        author='BOLINET TEC – Sistema de Mantenimiento',
    )

    styles   = _build_styles()
    story    = []
    BODY_W   = PAGE_W - 2 * MARGIN   # ~170mm
    HALF_W   = BODY_W / 2 - 3 * mm
    COL_LBL  = 40 * mm
    COL_VAL  = HALF_W - COL_LBL

    mant = mantenimiento
    estado_color = _estado_color(mant.estado)
    estado_label = _estado_label(mant.estado)

    # ── HEADER ROW: logo left + title/ID right ──────────────────────────
    header_rows = []

    logo_cell = ''
    if os.path.isfile(LOGO_PATH):
        try:
            img = Image(LOGO_PATH)
            img._restrictSize(45 * mm, 22 * mm)
            logo_cell = img
        except Exception:
            logo_cell = Paragraph('<b>BOLINET TEC</b>', styles['section'])
    else:
        logo_cell = Paragraph('<b>BOLINET TEC</b>', styles['section'])

    title_para = Paragraph(
        f'Reporte de Mantenimiento #{mant.id}', styles['title']
    )
    equipo_para = Paragraph(
        f'{_clean(mant.equipo.nombre)}  ·  {_clean(mant.equipo.marca)} {_clean(mant.equipo.modelo, "")}',
        styles['subtitle']
    )
    status_para = Paragraph(
        f'<font color="#{estado_color}" size="11"><b>{estado_label}</b></font>',
        styles['status_badge']
    )

    header_tbl = Table(
        [[logo_cell, [title_para, equipo_para], status_para]],
        colWidths=[48 * mm, BODY_W - 48 * mm - 38 * mm, 38 * mm]
    )
    header_tbl.setStyle(TableStyle([
        ('VALIGN',      (0, 0), (-1, -1), 'MIDDLE'),
        ('LEFTPADDING', (0, 0), (-1, -1), 0),
        ('RIGHTPADDING', (0, 0), (-1, -1), 0),
    ]))
    story.append(header_tbl)
    story.append(HRFlowable(width=BODY_W, thickness=2, color=PURPLE, spaceAfter=8))

    # ── SECTION 1 — Información del Equipo + Asignación (2 cols) ────────
    equipo_data = [
        ('Nombre',        _clean(mant.equipo.nombre)),
        ('Marca / Modelo', f'{_clean(mant.equipo.marca)} {_clean(mant.equipo.modelo, "")}'),
        ('N° de Serie',   _clean(mant.equipo.serie)),
        ('Código interno', _clean(mant.equipo.codigo)),
        ('Categoría',     _clean(mant.equipo.categoria)),
        ('Sub categoría', _clean(mant.equipo.sub_categoria)),
        ('Ubicación',     _clean(mant.equipo.ubicacion)),
        ('Ciudad/Región', _clean(mant.equipo.region)),
        ('Área',          _clean(mant.equipo.area)),
        ('Responsable',   _clean(mant.equipo.responsable)),
        ('Estado equipo', _clean(mant.equipo.estado_equipo)),
    ]

    asig_data = [
        ('Tipo',             mant.get_tipo_mantenimiento_display() if hasattr(mant, 'get_tipo_mantenimiento_display') else _clean(mant.tipo_mantenimiento)),
        ('Asignado por',     _clean(mant.usuario_jefe.get_full_name() or mant.usuario_jefe.username)),
        ('Fecha programada', mant.fecha_asignada.strftime('%d/%m/%Y') if mant.fecha_asignada else '—'),
        ('Fecha ejecutada',  mant.fecha_ejecutada.strftime('%d/%m/%Y') if mant.fecha_ejecutada else '—'),
        ('Hora inicio',      _clean(mant.hora_inicio)),
        ('Hora fin',         _clean(mant.hora_fin)),
        ('Contador H/E',     _clean(mant.contador_horas)),
        ('Estado entrega',   mant.get_estado_entrega_display() if mant.estado_entrega else '—'),
        ('Estado recepción', _clean(mant.estado_recepcion)),
        ('Completado en',    mant.completado_en.strftime('%d/%m/%Y %H:%M') if mant.completado_en else '—'),
    ]

    equipo_tbl = _kv_table(equipo_data, [COL_LBL, COL_VAL], styles)
    asig_tbl   = _kv_table(asig_data,   [COL_LBL, COL_VAL], styles)

    two_col = Table(
        [[
            [_section_header('📍 Información del Equipo', styles), equipo_tbl],
            [_section_header('📅 Datos de Asignación', styles), asig_tbl],
        ]],
        colWidths=[HALF_W + 3 * mm, HALF_W + 3 * mm],
        hAlign='LEFT'
    )
    two_col.setStyle(TableStyle([
        ('VALIGN',      (0, 0), (-1, -1), 'TOP'),
        ('LEFTPADDING', (0, 0), (-1, -1), 0),
        ('RIGHTPADDING', (0, 0), (-1, -1), 0),
        ('INNERGRID',   (0, 0), (-1, -1), 0.5, GREY_MID),
    ]))
    story.append(KeepTogether(two_col))
    story.append(Spacer(1, 6))

    # ── Técnicos asignados ───────────────────────────────────────────────
    tecnicos = list(mant.tecnicos_asignados.all())
    if tecnicos:
        tec_names = ', '.join(
            t.get_full_name() or t.username for t in tecnicos
        )
        story.append(_section_header('👷 Técnicos Asignados', styles))
        story.append(Paragraph(tec_names, styles['body']))
        story.append(Spacer(1, 4))

    # ── SECTION 2 — Reporte técnico ──────────────────────────────────────
    story.append(HRFlowable(width=BODY_W, thickness=0.5, color=GREY_MID, spaceBefore=4, spaceAfter=4))

    report_fields = [
        ('📋 Estado inicial / Problema reportado', mant.descripcion_funcionamiento),
        ('🔧 Descripción del mantenimiento',       mant.descripcion_mantenimiento),
        ('✅ Procedimientos realizados',            mant.procedimientos_realizados),
        ('🧰 Materiales e insumos utilizados',     mant.equipo_material_insumos),
        ('👁 Observaciones',                       mant.observaciones),
        ('🏁 Conclusión',                         mant.conclusion),
    ]
    if mant.resultados:
        report_fields.append(('📊 Resultados', mant.resultados))

    for lbl, txt in report_fields:
        story.extend(_text_block(lbl, txt, styles, BODY_W))

    # ── Aprobación del Jefe ──────────────────────────────────────────────
    if mant.aprobacion_jefe:
        story.append(HRFlowable(width=BODY_W, thickness=0.5, color=GREY_MID, spaceBefore=4, spaceAfter=4))
        ap_label_map = {
            'APROBADO':           'Aprobado ✔',
            'RECHAZADO':          'Rechazado ✘',
            'PENDIENTE_REVISION': 'Pendiente de revisión ⏳',
        }
        ap_color_map = {
            'APROBADO':           '22c55e',
            'RECHAZADO':          'ef4444',
            'PENDIENTE_REVISION': 'f59e0b',
        }
        ap_label = ap_label_map.get(mant.aprobacion_jefe, mant.aprobacion_jefe)
        ap_color = ap_color_map.get(mant.aprobacion_jefe, '1e293b')

        story.append(_section_header('🗂 Revisión del Jefe Técnico', styles))
        jefe_data = [
            ('Resultado', Paragraph(f'<font color="#{ap_color}"><b>{ap_label}</b></font>', styles['cell_value'])),
            ('Observaciones', Paragraph(_clean(mant.observaciones_jefe), styles['cell_value'])),
        ]
        if mant.intervalo_proximo_meses:
            jefe_data.append(('Próximo intervalo', Paragraph(f'{mant.intervalo_proximo_meses} mes(es)', styles['cell_value'])))
        jefe_tbl = Table(jefe_data, colWidths=[COL_LBL * 1.2, BODY_W - COL_LBL * 1.2])
        jefe_tbl.setStyle(TableStyle([
            ('VALIGN',        (0, 0), (-1, -1), 'TOP'),
            ('LEFTPADDING',   (0, 0), (-1, -1), 4),
            ('TOPPADDING',    (0, 0), (-1, -1), 3),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 3),
            ('ROWBACKGROUNDS', (0, 0), (-1, -1), [WHITE, GREY_LT]),
            ('LINEBELOW', (0, 0), (-1, -2), 0.3, GREY_MID),
        ]))
        story.append(jefe_tbl)
        story.append(Spacer(1, 4))

    # ── FOTOS DEL MANTENIMIENTO ──────────────────────────────────────────
    fotos = list(mant.fotos.all())
    if fotos:
        story.append(HRFlowable(width=BODY_W, thickness=0.5, color=GREY_MID, spaceBefore=4, spaceAfter=4))
        story.append(_section_header('📷 Evidencia Fotográfica', styles))
        story.append(Spacer(1, 4))
        FOTO_W = (BODY_W - 6 * mm) / min(len(fotos), 2)
        FOTO_H = 70 * mm
        foto_cells = []
        for fobj in fotos[:2]:  # max 2
            try:
                abs_path = fobj.foto.path  # absolute path on server
                img = Image(abs_path)
                img._restrictSize(FOTO_W - 4 * mm, FOTO_H)
                foto_cells.append(img)
            except Exception:
                foto_cells.append(Paragraph('[Error cargando imagen]', styles['body']))
        # If only 1 photo, pad with empty cell
        while len(foto_cells) < 2:
            foto_cells.append('')
        foto_tbl = Table([foto_cells], colWidths=[FOTO_W, FOTO_W])
        foto_tbl.setStyle(TableStyle([
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('ALIGN',  (0, 0), (-1, -1), 'CENTER'),
            ('TOPPADDING',    (0, 0), (-1, -1), 4),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 4),
        ]))
        story.append(foto_tbl)
        story.append(Spacer(1, 4))

    # ── SIGNATURE SECTION ────────────────────────────────────────────────
    story.append(HRFlowable(width=BODY_W, thickness=1, color=PURPLE, spaceBefore=10, spaceAfter=6))
    story.append(_section_header('✍ Firmas', styles))
    story.append(Spacer(1, 4))

    SIG_LINE_W = 52 * mm
    SIG_GAP    = 10 * mm

    # Build one signature block per technician (max 3 per row)
    tecnico_list = list(mant.tecnicos_asignados.all())
    if not tecnico_list:
        # Generic single block
        tecnico_list_display = [('Técnico Responsable', '')]
    else:
        tecnico_list_display = [
            (t.get_full_name() or t.username, t.username)
            for t in tecnico_list
        ]

    sig_blocks = []
    for name, username in tecnico_list_display:
        blk = Table(
            [
                [Paragraph('', styles['body'])],                # blank space for signature
                [HRFlowable(width=SIG_LINE_W, thickness=0.8, color=DARK)],
                [Paragraph(f'<b>{name}</b>', ParagraphStyle(
                    'sig_name', parent=styles['body'],
                    fontSize=8.5, alignment=TA_CENTER
                ))],
                [Paragraph(username if username else '&nbsp;', ParagraphStyle(
                    'sig_user', parent=styles['body'],
                    fontSize=7.5, textColor=GREY_TXT, alignment=TA_CENTER
                ))],
            ],
            colWidths=[SIG_LINE_W]
        )
        blk.setStyle(TableStyle([
            ('TOPPADDING',    (0, 0), (-1, -1), 1),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 1),
            ('LEFTPADDING',   (0, 0), (-1, -1), 0),
            ('RIGHTPADDING',  (0, 0), (-1, -1), 0),
        ]))
        sig_blocks.append(blk)

    # Jefe block always on the right
    jefe_name = mant.usuario_jefe.get_full_name() or mant.usuario_jefe.username
    jefe_blk = Table(
        [
            [Paragraph('', styles['body'])],
            [HRFlowable(width=SIG_LINE_W, thickness=0.8, color=DARK)],
            [Paragraph(f'<b>{jefe_name}</b>', ParagraphStyle(
                'sig_jefe', parent=styles['body'],
                fontSize=8.5, alignment=TA_CENTER
            ))],
            [Paragraph('Jefe Técnico', ParagraphStyle(
                'sig_role', parent=styles['body'],
                fontSize=7.5, textColor=PURPLE, alignment=TA_CENTER
            ))],
        ],
        colWidths=[SIG_LINE_W]
    )
    jefe_blk.setStyle(TableStyle([
        ('TOPPADDING',    (0, 0), (-1, -1), 1),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 1),
        ('LEFTPADDING',   (0, 0), (-1, -1), 0),
        ('RIGHTPADDING',  (0, 0), (-1, -1), 0),
    ]))

    # Lay out sig blocks in rows of up to 3
    CHUNK = 3
    all_blocks = sig_blocks + [jefe_blk]
    for i in range(0, len(all_blocks), CHUNK):
        chunk = all_blocks[i:i + CHUNK]
        # Pad to CHUNK with empty cells so spacing stays consistent
        total_cols = len(chunk)
        fill_w = (BODY_W - total_cols * SIG_LINE_W) / max(1, total_cols - 1) if total_cols > 1 else 0
        # Build spacer cells
        row_data   = []
        col_widths = []
        for j, blk in enumerate(chunk):
            row_data.append(blk)
            col_widths.append(SIG_LINE_W)
            if j < len(chunk) - 1:
                row_data.append('')
                col_widths.append(fill_w)
        sig_row = Table([row_data], colWidths=col_widths)
        sig_row.setStyle(TableStyle([
            ('VALIGN',        (0, 0), (-1, -1), 'BOTTOM'),
            ('LEFTPADDING',   (0, 0), (-1, -1), 0),
            ('RIGHTPADDING',  (0, 0), (-1, -1), 0),
            ('TOPPADDING',    (0, 0), (-1, -1), 0),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 0),
        ]))
        story.append(sig_row)
        story.append(Spacer(1, 12))

    # ── Footer ───────────────────────────────────────────────────────────
    story.append(HRFlowable(width=BODY_W, thickness=0.4, color=GREY_MID, spaceBefore=6, spaceAfter=4))
    footer_text = (
        f'Generado el {date.today().strftime("%d/%m/%Y")} · '
        f'Mantenimiento #{mant.id} · {_clean(mant.equipo.nombre)} · '
        f'BOLINET TEC – Sistema de Gestión de Mantenimiento'
    )
    story.append(Paragraph(footer_text, styles['footer']))

    doc.build(story)
    buffer.seek(0)
    return buffer


# ── Django view ─────────────────────────────────────────────────────────────
@login_required
def exportar_mantenimiento_pdf(request, pk):
    """Serve a PDF report for the given Mantenimiento (completed records only)."""
    from .views import is_jefe

    mant = get_object_or_404(
        Mantenimiento.objects.select_related(
            'equipo', 'equipo__ubicacion', 'equipo__region',
            'equipo__area', 'equipo__responsable',
            'usuario_jefe', 'completado_por'
        ).prefetch_related('tecnicos_asignados', 'fotos'),
        pk=pk
    )

    ensure_mantenimiento_visible(request.user, mant)
    # Same visibility rule as detalle_mantenimiento (region + role)
    if not (
        is_jefe(request.user)
        or request.user in mant.tecnicos_asignados.all()
        or user_is_visualizador(request.user)
    ):
        raise Http404

    buffer = generate_mantenimiento_pdf(mant)
    filename = f'Mantenimiento_{mant.id}_{mant.equipo.nombre.replace(" ", "_")}.pdf'
    response = HttpResponse(buffer, content_type='application/pdf')
    response['Content-Disposition'] = f'inline; filename="{filename}"'
    return response
