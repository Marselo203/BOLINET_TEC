"""
generar_documentacion_pdf.py
Genera el PDF de documentación técnica del sistema BOLINET_TEC.
Uso: python generar_documentacion_pdf.py
Requiere: reportlab (incluido en requirements.txt)
"""

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.colors import HexColor, white, black
from reportlab.lib.units import cm
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, PageBreak, KeepTogether
)
from reportlab.lib.enums import TA_LEFT, TA_CENTER, TA_JUSTIFY
from reportlab.platypus.flowables import Flowable
from datetime import datetime

# ─── Paleta de colores ──────────────────────────────────────────────────────
PRIMARY    = HexColor("#1a1a2e")
SECONDARY  = HexColor("#16213e")
ACCENT     = HexColor("#0f3460")
HIGHLIGHT  = HexColor("#e94560")
LIGHT_BG   = HexColor("#f0f4f8")
TEXT_DARK  = HexColor("#1a1a2e")
TEXT_MED   = HexColor("#4a5568")
BORDER     = HexColor("#cbd5e0")
SUCCESS    = HexColor("#38a169")
WARNING    = HexColor("#d69e2e")
INFO       = HexColor("#3182ce")

OUTPUT_FILE = "BOLINET_TEC_Documentacion.pdf"

# ─── Estilos ────────────────────────────────────────────────────────────────
styles = getSampleStyleSheet()

def S(name, **kwargs):
    return ParagraphStyle(name, parent=styles["Normal"], **kwargs)

TITLE_STYLE = S("DocTitle",
    fontSize=30, textColor=white, alignment=TA_CENTER,
    fontName="Helvetica-Bold", leading=38, spaceAfter=6)

SUBTITLE_STYLE = S("DocSubtitle",
    fontSize=14, textColor=HexColor("#a0aec0"), alignment=TA_CENTER,
    fontName="Helvetica", spaceAfter=4)

H1 = S("H1",
    fontSize=18, textColor=white, fontName="Helvetica-Bold",
    leading=24, spaceBefore=4, spaceAfter=4)

H2 = S("H2",
    fontSize=13, textColor=ACCENT, fontName="Helvetica-Bold",
    leading=18, spaceBefore=12, spaceAfter=4)

H3 = S("H3",
    fontSize=11, textColor=TEXT_DARK, fontName="Helvetica-Bold",
    leading=15, spaceBefore=8, spaceAfter=3)

BODY = S("Body",
    fontSize=9.5, textColor=TEXT_MED, fontName="Helvetica",
    leading=14, spaceBefore=2, spaceAfter=2, alignment=TA_JUSTIFY)

CODE = S("Code",
    fontSize=8.5, textColor=HexColor("#2d3748"), fontName="Courier",
    leading=13, leftIndent=12, spaceBefore=3, spaceAfter=3,
    backColor=HexColor("#edf2f7"), borderPadding=(4, 6, 4, 6))

BULLET = S("Bullet",
    fontSize=9.5, textColor=TEXT_MED, fontName="Helvetica",
    leading=14, leftIndent=16, bulletIndent=6, spaceBefore=1)

# ─── Flowables personalizados ────────────────────────────────────────────────
class ColorBand(Flowable):
    """Banda de color de ancho completo."""
    def __init__(self, height, color):
        super().__init__()
        self.height = height
        self.color = color
        self.width = 0

    def wrap(self, availWidth, availHeight):
        self.width = availWidth
        return availWidth, self.height

    def draw(self):
        self.canv.setFillColor(self.color)
        self.canv.rect(0, 0, self.width, self.height, fill=1, stroke=0)


class SectionHeader(Flowable):
    """Encabezado de sección con fondo degradado simulado."""
    def __init__(self, text, color=ACCENT):
        super().__init__()
        self.text = text
        self.color = color
        self.width = 0
        self.height = 30

    def wrap(self, availWidth, availHeight):
        self.width = availWidth
        return availWidth, self.height

    def draw(self):
        c = self.canv
        c.setFillColor(self.color)
        c.roundRect(0, 0, self.width, self.height, radius=4, fill=1, stroke=0)
        c.setFillColor(white)
        c.setFont("Helvetica-Bold", 13)
        c.drawString(12, 9, self.text)


def hr(color=BORDER, width=1):
    return HRFlowable(width="100%", thickness=width, color=color, spaceAfter=6, spaceBefore=6)


def table(data, col_widths, header_color=ACCENT):
    """Genera una tabla estilizada."""
    t = Table(data, colWidths=col_widths, repeatRows=1)
    style = TableStyle([
        ("BACKGROUND",  (0,0), (-1,0), header_color),
        ("TEXTCOLOR",   (0,0), (-1,0), white),
        ("FONTNAME",    (0,0), (-1,0), "Helvetica-Bold"),
        ("FONTSIZE",    (0,0), (-1,0), 9),
        ("FONTNAME",    (0,1), (-1,-1), "Helvetica"),
        ("FONTSIZE",    (0,1), (-1,-1), 8.5),
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [white, LIGHT_BG]),
        ("GRID",        (0,0), (-1,-1), 0.5, BORDER),
        ("VALIGN",      (0,0), (-1,-1), "MIDDLE"),
        ("TOPPADDING",  (0,0), (-1,-1), 5),
        ("BOTTOMPADDING",(0,0),(-1,-1), 5),
        ("LEFTPADDING", (0,0), (-1,-1), 8),
        ("RIGHTPADDING",(0,0), (-1,-1), 8),
    ])
    t.setStyle(style)
    return t

# ─── Generador de páginas ────────────────────────────────────────────────────
def page_header_footer(canvas, doc):
    canvas.saveState()
    W, H = A4
    # Header
    canvas.setFillColor(PRIMARY)
    canvas.rect(0, H - 1.2*cm, W, 1.2*cm, fill=1, stroke=0)
    canvas.setFillColor(white)
    canvas.setFont("Helvetica-Bold", 9)
    canvas.drawString(1.5*cm, H - 0.8*cm, "BOLINET_TEC — Documentación Técnica")
    canvas.setFont("Helvetica", 8)
    canvas.drawRightString(W - 1.5*cm, H - 0.8*cm, f"Confidencial · Bolivisión")
    # Footer
    canvas.setFillColor(SECONDARY)
    canvas.rect(0, 0, W, 1*cm, fill=1, stroke=0)
    canvas.setFillColor(HexColor("#a0aec0"))
    canvas.setFont("Helvetica", 7.5)
    canvas.drawString(1.5*cm, 0.37*cm, f"Generado: {datetime.now().strftime('%d/%m/%Y %H:%M')}")
    canvas.drawCentredString(W/2, 0.37*cm, "Sistema de Gestión Interna — Bolivia")
    canvas.setFillColor(white)
    canvas.setFont("Helvetica-Bold", 8)
    canvas.drawRightString(W - 1.5*cm, 0.37*cm, f"Página {doc.page}")
    canvas.restoreState()

# ─── Portada ─────────────────────────────────────────────────────────────────
def make_cover():
    W, H = A4
    elements = []

    # Fondo portada (simulado con tabla)
    cover_bg = Table([[ "" ]], colWidths=[W - 4*cm], rowHeights=[7*cm])
    cover_bg.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,-1), PRIMARY),
        ("GRID", (0,0), (-1,-1), 0, PRIMARY),
    ]))

    elements.append(Spacer(1, 2.5*cm))

    # Logo/Título block
    title_block = Table([
        [Paragraph("BOLINET_TEC", TITLE_STYLE)],
        [Paragraph("Sistema de Gestión Interna", SUBTITLE_STYLE)],
        [Spacer(1, 0.3*cm)],
        [Paragraph("Documentación Técnica Completa", S("DS",
            fontSize=12, textColor=HexColor("#e2e8f0"),
            alignment=TA_CENTER, fontName="Helvetica"))],
    ], colWidths=[W - 4*cm])
    title_block.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,-1), PRIMARY),
        ("GRID", (0,0), (-1,-1), 0, PRIMARY),
        ("TOPPADDING", (0,0), (-1,-1), 8),
        ("BOTTOMPADDING", (0,0), (-1,-1), 8),
    ]))
    elements.append(title_block)
    elements.append(Spacer(1, 1.5*cm))

    # Info cards en portada
    info_data = [
        ["Framework", "Django 5.2.7"],
        ["Base de Datos", "PostgreSQL 14+"],
        ["Lenguaje", "Python 3.11+"],
        ["Organización", "Bolivisión"],
        ["Fecha", datetime.now().strftime("%d de %B, %Y")],
        ["Versión Doc.", "1.0"],
    ]
    card = Table(
        [[Paragraph(f"<b>{k}</b>", S("CK", fontSize=9, textColor=TEXT_MED, fontName="Helvetica-Bold")),
          Paragraph(v, S("CV", fontSize=9, textColor=TEXT_DARK, fontName="Helvetica"))]
         for k, v in info_data],
        colWidths=[5*cm, 9*cm]
    )
    card.setStyle(TableStyle([
        ("BACKGROUND", (0,0), (-1,-1), LIGHT_BG),
        ("ROWBACKGROUNDS", (0,0), (-1,-1), [white, LIGHT_BG]),
        ("GRID", (0,0), (-1,-1), 0.5, BORDER),
        ("TOPPADDING", (0,0), (-1,-1), 6),
        ("BOTTOMPADDING", (0,0), (-1,-1), 6),
        ("LEFTPADDING", (0,0), (-1,-1), 12),
    ]))
    elements.append(card)
    elements.append(PageBreak())
    return elements

# ─── Contenido del PDF ────────────────────────────────────────────────────────
def build_content():
    el = []

    # ── 1. Descripción General ──────────────────────────────────────────────
    el.append(SectionHeader("1. Descripción General del Sistema", PRIMARY))
    el.append(Spacer(1, 0.3*cm))
    el.append(Paragraph(
        "BOLINET_TEC es una plataforma web interna desarrollada con Django 5.2 y PostgreSQL "
        "para Bolivisión. Centraliza la gestión de inventario IT, mantenimientos técnicos, "
        "monitoreo de consumo de SIMs (Entel/Tigo) y streaming de señales RTMP en tiempo real.",
        BODY))
    el.append(Spacer(1, 0.2*cm))

    modulos_data = [
        ["Módulo", "URL Base", "Descripción"],
        ["Técnica", "/tecnica/", "Mantenimientos e inventario del área técnica"],
        ["SISTEMAS", "/", "Dashboard, SIMs, monitores de streaming"],
        ["SIMs", "/reportes/sims/", "Consumo de datos, scrapers Entel y Tigo"],
        ["Mantenimiento", "/mantenimiento/registros/", "Mantenimiento interno del área Sistemas"],
        ["Monitores", "/monitor/", "Monitoreo de señales RTMP en tiempo real"],
        ["Admin", "/admin/", "Panel de administración Django"],
    ]
    el.append(table(modulos_data, [3.5*cm, 4*cm, 9*cm]))
    el.append(Spacer(1, 0.5*cm))

    # ── 2. Arquitectura ────────────────────────────────────────────────────
    el.append(SectionHeader("2. Arquitectura del Proyecto", PRIMARY))
    el.append(Spacer(1, 0.3*cm))
    el.append(Paragraph(
        "El proyecto sigue la estructura estándar de Django multi-app. Cada módulo funcional "
        "es una app independiente con sus propios modelos, vistas, URLs y templates. "
        "La app <b>core</b> actúa como el motor central con modelos base, middleware y "
        "sistema de autenticación por roles.", BODY))
    el.append(Spacer(1, 0.2*cm))

    arch = [
        ["Componente", "Ubicación", "Responsabilidad"],
        ["core", "/core/", "Configuración, modelos de inventario, middleware, tokens"],
        ["tecnica", "/tecnica/", "Mantenimientos, inventario técnico, exportación PDF"],
        ["sims", "/SISTEMAS/sims/", "Scrapers Entel/Tigo, consumos, reportes"],
        ["mantenimiento", "/SISTEMAS/mantenimiento/", "Módulo de mantenimiento SISTEMAS"],
        ["pages", "/SISTEMAS/pages/", "Dashboard principal y hub de módulos"],
        ["Monitores", "/SISTEMAS/Monitores/", "Monitoreo RTMP streaming"],
    ]
    el.append(table(arch, [3*cm, 5*cm, 8.5*cm]))
    el.append(Spacer(1, 0.5*cm))

    # ── 3. Modelos de Base de Datos ────────────────────────────────────────
    el.append(SectionHeader("3. Modelos de Base de Datos", PRIMARY))
    el.append(Spacer(1, 0.3*cm))

    el.append(Paragraph("<b>3.1 Mixins de Auditoría (core)</b>", H2))
    el.append(Paragraph(
        "Todos los modelos de inventario heredan de <b>AuditFieldsMixin</b> que agrega: "
        "created_at, updated_at, created_by, updated_by. Los modelos con equipos físicos "
        "heredan de <b>TimeStampedSoftDelete</b> que añade is_deleted para borrado lógico.", BODY))

    el.append(Paragraph("<b>3.2 Modelos de Inventario IT (app: core)</b>", H2))
    inv_data = [
        ["Modelo", "Tabla BD", "Campos Clave"],
        ["PC", "pcs", "nombre, procesador, rams(JSON), rom(JSON), so, gpu, area, region, codigo_qr"],
        ["Tablet", "tablets", "nombre, marca, modelo, serie, capacidad, ram, region, codigo_qr"],
        ["Switch", "switches", "marca, modelo, serie, puertos, estado, region, codigo_qr"],
        ["Router", "routers", "marca, modelo, serie, puertos_ether, puertos_wan, antenas, region"],
        ["Accesorio", "accesorio", "tipo, marca, modelo, serie, estado, disponible, pc (FK), region"],
        ["LectorLTO", "lector_lto", "marca, modelo, serie, capacidad, velocidad, region, codigo_qr"],
        ["EnDeCoder", "en_de_coder", "nombre, marca, modelo, serie, disponibilidad, region, codigo_qr"],
        ["Impresora", "impresoras", "marca, modelo, serie, estado, area, region, codigo_qr"],
        ["Monitores", "monitores", "marca, modelo, serie, estado, region"],
        ["MemoriasRam", "memorias_ram", "marca, frecuencia, tipo, capacidad, serie, estado, region"],
        ["MemoriasRom", "memorias_rom", "marca, capacidad, tipo, serie, estado, region"],
        ["Motherboards", "motherboards", "nombre, marca, serie, estado, region"],
        ["Procesadores", "procesadores", "nombre, marca, estado, region"],
        ["TarjetaVideo", "tarjetas_videos", "marca, modelo, vram, serie, estado, region"],
        ["Sims", "sims", "instancia, plan, proveedor(FK), region(FK), id_moch/id_cam/id_cel/id_roumod"],
        ["Consumos", "consumos", "fecha, hora, id_sims(FK), unidad, consumo, activo"],
        ["Regiones", "regiones", "nombre, codigo, activo"],
        ["Area", "area", "nombre, codigo, region(FK)"],
        ["Responsables", "responsables", "nombre (completo), region(FK), cedula, cargo, area"],
        ["Proveedor", "proveedores", "nombre, activo"],
    ]
    el.append(table(inv_data, [3.5*cm, 3.5*cm, 9.5*cm]))
    el.append(Spacer(1, 0.4*cm))

    el.append(Paragraph("<b>3.3 Modelos de Técnica (app: tecnica)</b>", H2))
    tec_data = [
        ["Modelo", "Descripción"],
        ["UbicacionTecnica", "Ubicaciones físicas de equipos (nombre, locación)"],
        ["EquipoTecnica", "Equipos del área técnica: nombre, marca, modelo, serie, categoría, región, área, foto"],
        ["Mantenimiento", "Orden de trabajo: tipo (PREVENTIVO/CORRECTIVO), estado, equipo(FK), técnicos(M2M)"],
        ["MantenimientoTecnicos", "Tabla intermedia M2M: técnico asignado, estado, fechas de asignación/finalización"],
        ["FotoMantenimiento", "Fotos adjuntas al mantenimiento (hasta 2), almacenadas en media/mantenimientos/<id>/"],
    ]
    el.append(table(tec_data, [4.5*cm, 12*cm]))
    el.append(Spacer(1, 0.3*cm))

    el.append(Paragraph("<b>Estados del Mantenimiento:</b>", H3))
    estados = [
        ["Estado", "Descripción"],
        ["PENDIENTE", "Mantenimiento programado, sin iniciar"],
        ["EN CURSO", "Técnico está realizando el mantenimiento"],
        ["COMPLETADO", "Mantenimiento finalizado exitosamente"],
        ["COMPLETADO_CON_RETRASO", "Finalizado pero después de la fecha asignada"],
        ["EXPIRADO", "No se realizó en el plazo asignado"],
    ]
    el.append(table(estados, [5*cm, 11.5*cm], header_color=SUCCESS))
    el.append(Spacer(1, 0.3*cm))

    el.append(Paragraph("<b>Flujo de Aprobación del Jefe:</b>", H3))
    aprob = [
        ["Estado de Aprobación", "Descripción"],
        ["PENDIENTE_REVISION", "Técnico completó, esperando revisión del Jefe"],
        ["APROBADO", "Jefe aprobó el mantenimiento realizado"],
        ["RECHAZADO", "Jefe rechazó con observaciones"],
    ]
    el.append(table(aprob, [5*cm, 11.5*cm], header_color=WARNING))
    el.append(PageBreak())

    # ── 4. Sistema de Roles ────────────────────────────────────────────────
    el.append(SectionHeader("4. Sistema de Roles y Permisos", PRIMARY))
    el.append(Spacer(1, 0.3*cm))
    el.append(Paragraph(
        "El sistema usa los Grupos nativos de Django para controlar el acceso. "
        "Un middleware personalizado (<b>TokenMiddleware</b>) genera un token de sesión "
        "al login que contiene grupos, permisos y módulos accesibles. El token expira en 8 horas "
        "y se regenera automáticamente si cambian los grupos del usuario.", BODY))
    el.append(Spacer(1, 0.2*cm))

    roles_data = [
        ["Grupo Django", "Redirige a", "Acceso a módulos"],
        ["Jefe de Técnica", "/tecnica/jefe/dashboard/", "Módulo Técnica completo"],
        ["Técnicos", "/tecnica/tecnico/dashboard/", "Solo panel técnico y mantenimientos asignados"],
        ["Jefe_de_Sistemas", "/hub/", "Todos los módulos (Sistemas + Técnica + Admin)"],
        ["Sistemas", "/" , "Solo módulos SISTEMAS (mantenimiento, SIMs, monitores)"],
        ["Admin", "/hub/", "Sistemas + Técnica + Admin"],
        ["Staff (is_staff)", "/hub/", "Acceso completo a todos los módulos"],
    ]
    el.append(table(roles_data, [4*cm, 5*cm, 7.5*cm]))
    el.append(Spacer(1, 0.4*cm))

    el.append(Paragraph("<b>Decoradores de acceso disponibles:</b>", H3))
    el.append(Paragraph(
        "• <b>@role_required(test_func)</b> — Para vistas de función. "
        "Si el usuario está autenticado pero no tiene el rol, lo redirige a su dashboard (evita bucle de login).",
        BULLET))
    el.append(Paragraph(
        "• <b>RoleRequiredMixin</b> — Para vistas basadas en clase (CBV). "
        "Mismo comportamiento que @role_required.",
        BULLET))
    el.append(Paragraph(
        "• <b>is_sistemas(user)</b> / <b>is_tecnica(user)</b> — Funciones helper para verificar rol.",
        BULLET))
    el.append(Spacer(1, 0.5*cm))

    # ── 5. Middleware ──────────────────────────────────────────────────────
    el.append(SectionHeader("5. Middleware Personalizado", PRIMARY))
    el.append(Spacer(1, 0.3*cm))
    mw_data = [
        ["Middleware", "Función"],
        ["TokenMiddleware", "Genera/valida token de sesión con roles y módulos en cada request"],
        ["UnauthorizedRedirectMiddleware", "Redirige al dashboard propio si el usuario no tiene permiso (evita bucle)"],
        ["ForcePasswordChangeMiddleware", "Fuerza cambio de contraseña si profile.force_password_change=True"],
        ["NoCacheMiddleware", "Agrega Cache-Control: no-store para prevenir acceso por caché post-logout"],
    ]
    el.append(table(mw_data, [6*cm, 10.5*cm]))
    el.append(Spacer(1, 0.5*cm))

    # ── 6. Módulo SIMs / Scrapers ─────────────────────────────────────────
    el.append(SectionHeader("6. Módulo SIMs — Scrapers Automatizados", PRIMARY))
    el.append(Spacer(1, 0.3*cm))
    el.append(Paragraph(
        "El módulo <b>sims</b> automatiza la descarga de consumos de datos de los proveedores "
        "<b>Entel</b> y <b>Tigo</b> mediante scrapers con Selenium (Firefox headless). "
        "Los scrapers se ejecutan automáticamente a las 19:30 cada día como cron jobs.", BODY))
    el.append(Spacer(1, 0.2*cm))

    scrapers_data = [
        ["Archivo", "Proveedor", "Tecnología", "Descripción"],
        ["scraperENTEL.py", "Entel", "Selenium", "Scraper principal Entel (67KB)"],
        ["scraperTIGO.py", "Tigo", "Selenium", "Scraper principal Tigo (51KB)"],
        ["scraperENTEL_playwright.py", "Entel", "Playwright", "Variante Playwright para Entel"],
        ["scraperTIGO_playwright.py", "Tigo", "Playwright", "Variante Playwright para Tigo"],
        ["cron.py", "Ambos", "django-crontab", "Entry points: job_entel(), job_tigo()"],
        ["tasks.py", "Ambos", "—", "Tareas de gestión manual de scrapers"],
    ]
    el.append(table(scrapers_data, [4.5*cm, 2.5*cm, 2.5*cm, 7*cm]))
    el.append(Spacer(1, 0.2*cm))
    el.append(Paragraph(
        "Permisos especiales requeridos: <b>core.run_entel</b> y <b>core.run_tigo</b> "
        "(configurados en Meta de Sims).", BODY))
    el.append(Spacer(1, 0.5*cm))

    # ── 7. Instalación ─────────────────────────────────────────────────────
    el.append(SectionHeader("7. Instalación y Configuración", PRIMARY))
    el.append(Spacer(1, 0.3*cm))
    install_steps = [
        ("1. Clonar el repositorio",
         "git clone <url-repositorio>\ncd BOLINET_TEC"),
        ("2. Crear entorno virtual",
         "python3 -m venv .venv\nsource .venv/bin/activate"),
        ("3. Instalar dependencias",
         "pip install -r requirements.txt"),
        ("4. Configurar variables de entorno",
         "cp .env.example .env\n# Editar .env con los valores correctos"),
        ("5. Configurar PostgreSQL",
         'sudo -u postgres psql\nCREATE DATABASE "Bolinet";\nGRANT ALL PRIVILEGES ON DATABASE "Bolinet" TO postgres;'),
        ("6. Aplicar migraciones",
         "python manage.py migrate"),
        ("7. Crear superusuario",
         "python manage.py createsuperuser"),
        ("8. Recolectar archivos estáticos",
         "python manage.py collectstatic --noinput"),
        ("9. Activar cron jobs",
         "python manage.py crontab add"),
        ("10. Iniciar servidor",
         "python manage.py runserver 0.0.0.0:8000"),
    ]
    for title, cmd in install_steps:
        el.append(Paragraph(title, H3))
        el.append(Paragraph(cmd.replace("\n", "<br/>"), CODE))
    el.append(PageBreak())

    # ── 8. Variables de Entorno ────────────────────────────────────────────
    el.append(SectionHeader("8. Variables de Entorno (.env)", PRIMARY))
    el.append(Spacer(1, 0.3*cm))
    env_data = [
        ["Variable", "Valor por defecto", "Descripción"],
        ["DJANGO_SECRET_KEY", "(generado)", "Clave secreta Django — cambiar en producción"],
        ["DJANGO_DEBUG", "0", "0 = producción, 1 = desarrollo"],
        ["POSTGRES_DB", "Bolinet", "Nombre de la base de datos PostgreSQL"],
        ["POSTGRES_USER", "postgres", "Usuario de PostgreSQL"],
        ["POSTGRES_PASSWORD", "qwerty123", "Contraseña de PostgreSQL — cambiar en producción"],
        ["POSTGRES_HOST", "127.0.0.1", "Host de PostgreSQL"],
        ["POSTGRES_PORT", "5432", "Puerto de PostgreSQL"],
        ["UPTIMEROBOT_API_KEY", "(api key)", "API Key de UptimeRobot para monitoreo"],
        ["TELEGRAM_BOT_TOKEN", "(token)", "Token del bot de Telegram para alertas"],
    ]
    el.append(table(env_data, [5*cm, 3.5*cm, 8*cm]))
    el.append(Spacer(1, 0.5*cm))

    # ── 9. Librerías ───────────────────────────────────────────────────────
    el.append(SectionHeader("9. Librerías y Dependencias", PRIMARY))
    el.append(Spacer(1, 0.3*cm))
    libs_data = [
        ["Librería", "Versión", "Categoría", "Uso en el proyecto"],
        ["Django", "5.2.7", "Core", "Framework web principal"],
        ["djangorestframework", "3.16.1", "Core", "API REST (endpoints /api/)"],
        ["django-crontab", "0.7.1", "Core", "Tareas programadas (scrapers SIM)"],
        ["django-htmx", "1.26.0", "Core", "Peticiones AJAX/HTMX"],
        ["django-select2", "8.4.1", "Core", "Campos SELECT mejorados en formularios"],
        ["psycopg", "3.2.10", "BD", "Driver PostgreSQL async-compatible"],
        ["psycopg-binary", "3.2.10", "BD", "Binario del driver PostgreSQL"],
        ["gunicorn", "23.0.0", "Servidor", "WSGI server para producción"],
        ["whitenoise", "6.8.2", "Servidor", "Servir archivos estáticos sin Nginx"],
        ["python-dotenv", "1.1.1", "Config", "Leer variables desde .env"],
        ["reportlab", "4.4.4", "Reportes", "Generación de PDFs programáticos"],
        ["openpyxl", "3.1.5", "Reportes", "Lectura/escritura de archivos Excel"],
        ["pandas", "2.3.3", "Datos", "Análisis y manipulación de datos tabulares"],
        ["numpy", "2.2.6", "Datos", "Cálculos numéricos y arrays"],
        ["scipy", "1.16.2", "Datos", "Algoritmos científicos"],
        ["pillow", "11.3.0", "Imágenes", "Manejo de imágenes (fotos de equipos)"],
        ["opencv-python-headless", "4.12.0.88", "Imágenes", "Procesamiento de imágenes (scrapers)"],
        ["pytesseract", "0.3.13", "Imágenes", "OCR — lectura de texto en capturas"],
        ["selenium", "4.36.0", "Scrapers", "Automatización web (Entel/Tigo)"],
        ["webdriver-manager", "4.0.2", "Scrapers", "Gestión automática de WebDrivers"],
        ["qrcode", "8.2", "Utilidades", "Generación de QR para inventario"],
        ["requests", "2.32.5", "Utilidades", "Peticiones HTTP a APIs externas"],
        ["Flask", "3.1.2", "Utilidades", "Servidor auxiliar para algunos servicios"],
    ]
    el.append(table(libs_data, [4.5*cm, 2.5*cm, 2.5*cm, 7*cm]))
    el.append(Spacer(1, 0.5*cm))

    # ── 10. API REST ────────────────────────────────────────────────────────
    el.append(SectionHeader("10. API REST y Endpoints AJAX", PRIMARY))
    el.append(Spacer(1, 0.3*cm))
    api_data = [
        ["Endpoint", "Método", "Descripción"],
        ["GET /api/sims/", "GET", "Lista de SIMs paginada (DRF, 50 por página)"],
        ["GET /tecnica/api/search/ubicacion/?q=", "GET", "Búsqueda AJAX de ubicaciones"],
        ["GET /tecnica/api/search/equipo/?q=", "GET", "Búsqueda AJAX de equipos técnicos"],
        ["GET /tecnica/api/search/tecnico/?q=", "GET", "Búsqueda AJAX de técnicos"],
        ["GET /tecnica/api/search/region/?q=", "GET", "Búsqueda AJAX de regiones"],
        ["GET /tecnica/api/search/area/?q=", "GET", "Búsqueda AJAX de áreas"],
        ["GET /tecnica/api/search/responsable/?q=", "GET", "Búsqueda AJAX de responsables"],
        ["GET|POST /tecnica/api/modal/ubicacion/", "GET/POST", "Form modal para crear/editar ubicación"],
        ["GET|POST /tecnica/api/modal/region/", "GET/POST", "Form modal para crear/editar región"],
        ["GET|POST /tecnica/api/modal/area/", "GET/POST", "Form modal para crear/editar área"],
        ["GET|POST /tecnica/api/modal/responsable/", "GET/POST", "Form modal para crear/editar responsable"],
        ["GET|POST /tecnica/api/modal/equipo/", "GET/POST", "Form modal para crear/editar equipo"],
    ]
    el.append(table(api_data, [7*cm, 2*cm, 7.5*cm]))
    el.append(PageBreak())

    # ── 11. Despliegue Producción ────────────────────────────────────────────
    el.append(SectionHeader("11. Despliegue en Producción", PRIMARY))
    el.append(Spacer(1, 0.3*cm))
    el.append(Paragraph(
        "El proyecto incluye el archivo <b>bolinet-django.service</b> para systemd y "
        "usa Gunicorn como servidor WSGI. WhiteNoise sirve archivos estáticos directamente "
        "sin necesidad de Nginx para estáticos.", BODY))
    el.append(Spacer(1, 0.2*cm))

    el.append(Paragraph("Instalar servicio systemd:", H3))
    el.append(Paragraph(
        "sudo cp bolinet-django.service /etc/systemd/system/<br/>"
        "sudo systemctl daemon-reload<br/>"
        "sudo systemctl enable bolinet-django<br/>"
        "sudo systemctl start bolinet-django", CODE))

    el.append(Paragraph("Ver logs:", H3))
    el.append(Paragraph(
        "sudo journalctl -u bolinet-django -f<br/>"
        "tail -f /srv/django/BOLINET_TEC/logs/django.log", CODE))

    el.append(Paragraph("Configuración Redis (Cache):", H3))
    el.append(Paragraph(
        "El sistema usa Redis en redis://127.0.0.1:6379/1 para cache.<br/>"
        "sudo apt install redis-server<br/>"
        "sudo systemctl enable redis-server && sudo systemctl start redis-server", CODE))

    el.append(Spacer(1, 0.3*cm))
    prod_checks = [
        ["Check de producción", "Estado"],
        ["DJANGO_DEBUG=0 en .env", "Obligatorio"],
        ["SECRET_KEY segura y larga (50+ chars)", "Obligatorio"],
        ["PostgreSQL con usuario dedicado (no postgres)", "Recomendado"],
        ["Redis corriendo para cache de sesiones", "Obligatorio"],
        ["Cron jobs instalados (manage.py crontab add)", "Obligatorio para SIMs"],
        ["collectstatic ejecutado", "Obligatorio"],
        ["Logs configurados en /var/log/django-cron.log", "Recomendado"],
        ["Firewall configurado (solo puertos 80, 443, 22)", "Recomendado"],
    ]
    el.append(table(prod_checks, [10*cm, 6.5*cm]))
    el.append(Spacer(1, 0.5*cm))

    # ── 12. Flujo de Autenticación ───────────────────────────────────────────
    el.append(SectionHeader("12. Flujo Completo de Autenticación", PRIMARY))
    el.append(Spacer(1, 0.3*cm))

    flow_data = [
        ["Paso", "Descripción"],
        ["1. Login", "Usuario accede a /accounts/login/ y envía credenciales"],
        ["2. Autenticación", "Django verifica usuario/contraseña contra la BD"],
        ["3. TokenMiddleware", "Genera token de sesión con grupos, permisos y módulos accesibles"],
        ["4. Redirección", "Según el grupo: Jefe Técnica→jefe_dashboard, Técnico→tecnico_dashboard, Sistemas→/hub/"],
        ["5. Request protegido", "@role_required verifica el rol antes de ejecutar cada vista"],
        ["6. Sin permisos autenticado", "UnauthorizedRedirectMiddleware redirige al dashboard propio (no al login)"],
        ["7. Cambio forzado", "Si profile.force_password_change=True, redirige siempre a cambio de contraseña"],
        ["8. Logout", "Token eliminado de sesión, NoCacheMiddleware previene acceso por caché"],
        ["9. Sesión expirada", "Token expira a las 8 horas o si cambian los grupos del usuario"],
    ]
    el.append(table(flow_data, [3.5*cm, 13*cm]))
    el.append(Spacer(1, 0.5*cm))

    # ── 13. Estructura de Carpetas ───────────────────────────────────────────
    el.append(SectionHeader("13. Estructura Completa de Carpetas", PRIMARY))
    el.append(Spacer(1, 0.3*cm))
    estructura = (
        "BOLINET_TEC/\n"
        "├── core/               # App principal: config, modelos, middleware\n"
        "│   ├── models.py       # 22+ modelos de inventario IT\n"
        "│   ├── settings.py     # Configuración global\n"
        "│   ├── urls.py         # URLs raíz del proyecto\n"
        "│   ├── middleware.py   # TokenMiddleware, NoCacheMiddleware, etc.\n"
        "│   ├── auth_token.py   # Sistema de tokens de sesión por rol\n"
        "│   ├── decorators.py   # @role_required, RoleRequiredMixin\n"
        "│   └── admin.py        # Panel admin personalizado\n"
        "├── tecnica/            # Módulo técnica\n"
        "│   ├── models.py       # EquipoTecnica, Mantenimiento, etc.\n"
        "│   ├── views.py        # Vistas (jefe + técnico)\n"
        "│   ├── views_api.py    # Endpoints AJAX\n"
        "│   ├── views_pdf.py    # Exportación a PDF con ReportLab\n"
        "│   └── forms.py        # Formularios Django\n"
        "├── SISTEMAS/\n"
        "│   ├── sims/           # Scrapers Entel/Tigo, consumos SIM\n"
        "│   ├── mantenimiento/  # Mantenimiento área Sistemas\n"
        "│   ├── pages/          # Dashboard y hub de módulos\n"
        "│   └── Monitores/      # Monitoreo RTMP streaming\n"
        "├── templates/          # Templates HTML base globales\n"
        "├── static/             # CSS, JS, imágenes estáticos\n"
        "├── media/              # Archivos subidos por usuarios\n"
        "│   ├── equipos/        # Fotos de EquipoTecnica\n"
        "│   └── mantenimientos/ # Fotos de FotoMantenimiento\n"
        "├── logs/               # Logs del servidor\n"
        "├── .env                # Variables de entorno (NO subir a Git)\n"
        "├── requirements.txt    # Dependencias Python\n"
        "├── manage.py           # CLI de Django\n"
        "└── bolinet-django.service  # Servicio systemd"
    )
    el.append(Paragraph(estructura.replace("\n", "<br/>"), CODE))
    el.append(Spacer(1, 0.5*cm))

    # ── 14. Comandos Útiles ────────────────────────────────────────────────
    el.append(SectionHeader("14. Comandos Django Útiles", PRIMARY))
    el.append(Spacer(1, 0.3*cm))
    cmds_data = [
        ["Comando", "Descripción"],
        ["python manage.py migrate", "Aplicar migraciones pendientes a la BD"],
        ["python manage.py makemigrations", "Crear nuevas migraciones desde cambios en models.py"],
        ["python manage.py createsuperuser", "Crear usuario administrador"],
        ["python manage.py collectstatic --noinput", "Recolectar archivos estáticos para producción"],
        ["python manage.py shell", "Shell interactivo con contexto Django cargado"],
        ["python manage.py check", "Verificar errores de configuración del proyecto"],
        ["python manage.py crontab add", "Instalar cron jobs de scrapers de SIMs"],
        ["python manage.py crontab show", "Ver los cron jobs instalados"],
        ["python manage.py crontab remove", "Eliminar los cron jobs instalados"],
        ["python manage.py showmigrations", "Ver estado de todas las migraciones por app"],
    ]
    el.append(table(cmds_data, [8.5*cm, 8*cm]))
    el.append(Spacer(1, 0.5*cm))

    # ── 15. Notas para Desarrolladores ────────────────────────────────────
    el.append(SectionHeader("15. Notas Importantes para Desarrolladores", PRIMARY))
    el.append(Spacer(1, 0.3*cm))
    notas = [
        "Al agregar un nuevo módulo, registrarlo en ALL_MODULES (core/auth_token.py) "
        "y en GROUP_MODULE_MAP para controlar qué roles pueden verlo.",

        "Los modelos con equipos físicos (PC, Tablet, Switch, Router, etc.) usan soft delete. "
        "Al 'eliminar' un registro se marca is_deleted=True. Filtrar siempre con "
        "is_deleted=False en las queries.",

        "El modelo PC usa JSONField para rams, rom y software_dedicado, con índices GIN de "
        "PostgreSQL para búsquedas eficientes en campos JSON.",

        "Los scrapers de Selenium requieren Firefox headless y GeckoDriver instalados en el servidor. "
        "Verificar con: firefox --version y geckodriver --version.",

        "ReportLab ya está incluido en requirements.txt y se usa en tecnica/views_pdf.py "
        "para exportar mantenimientos a PDF.",

        "El sistema de tokens de sesión (TokenMiddleware) reemplaza el sistema por grupos en templates. "
        "Usar request.user_token en templates para acceder a datos del token.",

        "Para agregar un nuevo grupo/rol: 1) Crear el grupo en /admin/, 2) Agregar entrada en "
        "GROUP_REDIRECT_MAP y GROUP_MODULE_MAP en core/auth_token.py.",

        "Tesseract OCR debe estar instalado en el servidor para los scrapers: "
        "sudo apt install tesseract-ocr tesseract-ocr-spa",
    ]
    for i, nota in enumerate(notas, 1):
        el.append(Paragraph(f"<b>{i}.</b> {nota}", BULLET))
        el.append(Spacer(1, 0.1*cm))

    return el

# ─── Main ────────────────────────────────────────────────────────────────────
def main():
    doc = SimpleDocTemplate(
        OUTPUT_FILE,
        pagesize=A4,
        topMargin=1.6*cm,
        bottomMargin=1.5*cm,
        leftMargin=1.8*cm,
        rightMargin=1.8*cm,
    )
    story = make_cover() + build_content()
    doc.build(story, onFirstPage=page_header_footer, onLaterPages=page_header_footer)
    print(f"✅ PDF generado exitosamente: {OUTPUT_FILE}")

if __name__ == "__main__":
    main()
