import json
from datetime import datetime
from io import BytesIO

from django.shortcuts import render, get_object_or_404
from django.http import HttpResponse
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from .models import ReporteDiario

@login_required
def dashboard(request):
    fecha_inicio = request.GET.get('fecha_inicio', '')
    fecha_fin = request.GET.get('fecha_fin', '')
    verificador = request.GET.get('verificador', '')

    reportes = ReporteDiario.objects.all()

    if fecha_inicio:
        reportes = reportes.filter(fecha__gte=fecha_inicio)
    if fecha_fin:
        reportes = reportes.filter(fecha__lte=fecha_fin)
    if verificador:
        reportes = reportes.filter(verificador__icontains=verificador)

    context = {
        'reportes': reportes,
        'fecha_inicio': fecha_inicio,
        'fecha_fin': fecha_fin,
        'verificador': verificador,
    }
    return render(request, 'operaciones/dashboard.html', context)

@login_required
def reporte_detalle(request, pk):
    reporte = get_object_or_404(ReporteDiario, pk=pk)
    # Parse checklist if it's stored as string or already dict depending on Django JSONField version
    checklist = reporte.checklist
    if isinstance(checklist, str):
        try:
            checklist = json.loads(checklist)
        except:
            checklist = {}
            
    checklist_list = []
    if isinstance(checklist, dict):
        for area, checks in checklist.items():
            checklist_list.append({
                'area_nombre': area.replace('_', ' ').title(),
                'equipos_apagados': checks.get('equipos_apagados', False),
                'garrafas_gas': checks.get('garrafas_gas', False),
                'luces_ambiente': checks.get('luces_ambiente', False),
                'luces_apagadas': checks.get('luces_apagadas', False),
            })
            
    context = {
        'reporte': reporte,
        'checklist_list': checklist_list
    }
    return render(request, 'operaciones/detalle.html', context)

@login_required
def reporte_pdf(request, pk):
    reporte = get_object_or_404(ReporteDiario, pk=pk)
    
    response = HttpResponse(content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="Reporte_Operaciones_{reporte.fecha}_{reporte.verificador}.pdf"'
    
    buffer = BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4, rightMargin=2*cm, leftMargin=2*cm, topMargin=2*cm, bottomMargin=2*cm)
    
    styles = getSampleStyleSheet()
    title_style = styles['Heading1']
    normal_style = styles['Normal']
    
    elements = []
    
    # Header
    elements.append(Paragraph(f"Reporte Diario de Operaciones", title_style))
    elements.append(Spacer(1, 0.5*cm))
    
    elements.append(Paragraph(f"<b>Fecha:</b> {reporte.fecha}", normal_style))
    elements.append(Paragraph(f"<b>Verificador:</b> {reporte.verificador}", normal_style))
    if reporte.dispositivo:
        elements.append(Paragraph(f"<b>Dispositivo:</b> {reporte.dispositivo}", normal_style))
    
    elements.append(Spacer(1, 0.5*cm))
    elements.append(Paragraph(f"<b>Observaciones:</b> {reporte.observaciones or 'Ninguna'}", normal_style))
    elements.append(Spacer(1, 1*cm))
    
    # Checklist table
    checklist = reporte.checklist
    if isinstance(checklist, str):
        try:
            checklist = json.loads(checklist)
        except:
            checklist = {}
            
    data = [['Área', 'Equipos Apagados', 'Garrafas Gas', 'Luces Ambiente', 'Luces Apagadas']]
    
    for area, checks in checklist.items():
        area_nombre = area.replace('_', ' ').title()
        
        row = [
            Paragraph(area_nombre, normal_style),
            "Sí" if checks.get('equipos_apagados') else "No",
            "Sí" if checks.get('garrafas_gas') else "No",
            "Sí" if checks.get('luces_ambiente') else "No",
            "Sí" if checks.get('luces_apagadas') else "No"
        ]
        data.append(row)
        
    table = Table(data, colWidths=[5*cm, 3*cm, 3*cm, 3*cm, 3*cm])
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('ALIGN', (0, 0), (0, -1), 'LEFT'),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
        ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
    ]))
    
    elements.append(table)
    
    doc.build(elements)
    
    pdf = buffer.getvalue()
    buffer.close()
    
    response.write(pdf)
    return response
