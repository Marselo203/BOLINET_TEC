import threading
import time
import uuid
import logging

from django.http import JsonResponse, Http404, HttpResponse
from django.shortcuts import render
from django.core.cache import cache
import openpyxl
import openpyxl
from openpyxl.styles import Alignment
from openpyxl.utils import get_column_letter
from django.http import HttpResponse
from core.models import Sims, Consumos, Regiones
from sims.scraperENTEL import run_scraper as run_scraper_entel
from sims.scraperTIGO import run_tigo as run_scraper_tigo
from sims.scraperENTEL_playwright import run_entel_playwright
from sims.scraperTIGO_playwright import run_tigo_playwright
from sims import progress
from openpyxl.utils import get_column_letter
from calendar import month_name
from core.models import Proveedor, DispositivoTecnica
from django.db.models import Max
from datetime import datetime
from datetime import date
from collections import defaultdict
import calendar
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from sims import tasks
from django.views.decorators.csrf import ensure_csrf_cookie
from django.contrib.auth.decorators import login_required, permission_required
from core.decorators import role_required, is_sistemas
from django.views.decorators.csrf import csrf_exempt 
CACHE_KEY = lambda jid: f"sims:job:{jid}"

LOCK_KEY_ENTEL = "sims:lock:entel"
LOCK_KEY_TIGO  = "sims:lock:tigo"

# Un run se considera "colgado" si su progreso no se actualiza en este tiempo.
# El scraper reporta al menos cada pocos segundos (pasos/screenshots), así que
# este umbral distingue un run vivo de uno muerto (p.ej. el server se reinició
# a mitad y el hilo murió sin liberar el lock).
LOCK_STALE_AFTER = 180  # segundos


def _scraper_busy(lock_key):
    """
    True solo si hay un run REALMENTE en curso para este lock.
    Auto-libera locks huérfanos (runs que murieron sin ejecutar su finally).
    """
    held = cache.get(lock_key)
    if not held:
        return False
    data = progress.get(str(held))
    if data.get("status") == "running" and (time.time() - data.get("updated_at", 0)) < LOCK_STALE_AFTER:
        return True
    cache.delete(lock_key)  # lock colgado o run ya terminado → liberar
    return False

from sims.logging_config import get_logger

# Loggers
logger = logging.getLogger(__name__) # Keep standard logger for debugging
security_logger = get_logger("sims_security", "sims_security.log")



@ensure_csrf_cookie
def sims_home(request):
    return render(request, "sims/home.html")
@role_required(is_sistemas)
@permission_required("sims.run_entel", raise_exception=True)
@csrf_exempt
def start_entel(request):
    logger.info("Entré a la vista start_entel con el usuario %s", request.user)
    security_logger.info(f"User {request.user} started ENTEL task (engine: {request.POST.get('engine', 'selenium')})")

    headless = request.POST.get('headless') in ('1', 'true', 'True', 'on', 'yes')
    engine = request.POST.get('engine', 'selenium')  # 'selenium' or 'playwright'
    job_id = tasks.start_entel(headless=headless, engine=engine, actor="ui" if request.user.is_authenticated else "ui-anon")
    return JsonResponse({"job_id": job_id, "engine": engine})
@role_required(is_sistemas)
@permission_required("sims.run_tigo", raise_exception=True)
@csrf_exempt
def start_tigo(request):
    logger.info("Entré a la vista start_tigo con el usuario %s", request.user)
    security_logger.info(f"User {request.user} started TIGO task (engine: {request.POST.get('engine', 'selenium')})")

    headless = request.POST.get('headless') in ('1', 'true', 'True', 'on', 'yes')
    engine = request.POST.get('engine', 'selenium')  # 'selenium' or 'playwright'
    job_id = tasks.start_tigo(headless=headless, engine=engine, actor="ui" if request.user.is_authenticated else "ui-anon")
    return JsonResponse({"job_id": job_id, "engine": engine})
@role_required(is_sistemas)
def sims_home(request):
    logger.info("Entré a la vista sims_home con el usuario %s", request.user)
    security_logger.info(f"User {request.user} accessed SIMs Home")

    return render(request, "sims/home.html")
# Función para exportar los reportes a Excel
@role_required(is_sistemas)
def export_to_excel(request):
    logger.info("Entré a la vista export_to_excel con el usuario %s", request.user)
    security_logger.info(f"User {request.user} exported SIM report (Region: {request.GET.get('region')})")

    from datetime import date
    import openpyxl
    from openpyxl.styles import Alignment, Font, Border, Side, PatternFill
    from openpyxl.utils import get_column_letter
    from django.http import HttpResponse
    from collections import defaultdict

    proveedor_str = request.GET.get("proveedor")
    mes_str = request.GET.get("mes")
    region_id = request.GET.get("region")

    if not region_id:
        return HttpResponse("Falta el parámetro de región", status=400)

    if not mes_str:
        mes = datetime.now().month
    else:
        try:
            mes = int(mes_str)
            if mes < 1 or mes > 12:
                return HttpResponse("Mes inválido", status=400)
        except ValueError:
            return HttpResponse("Mes inválido", status=400)

    meses_espanol = [
        "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
        "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"
    ]
    mes_nombre = meses_espanol[mes - 1]

    # ── Consultas ─────────────────────────────────────────────────
    sims_qs = Sims.objects.select_related(
        "proveedor", "region", "id_moch", "id_cam", "id_cel", "id_roumod"
    ).filter(region_id=region_id)
    if proveedor_str:
        sims_qs = sims_qs.filter(proveedor_id=proveedor_str)

    consumos_qs = Consumos.objects.select_related("id_sims").filter(
        fecha__month=mes, id_sims__region_id=region_id
    )
    if proveedor_str:
        consumos_qs = consumos_qs.filter(id_sims__proveedor_id=proveedor_str)

    anio = consumos_qs.first().fecha.year if consumos_qs.exists() else datetime.now().year
    num_dias = calendar.monthrange(anio, mes)[1]

    # Helper: tipo de dispositivo
    def get_tipo_disp(sim):
        if sim.id_moch_id:
            return "Mochila UM"
        elif sim.id_cam_id:
            return "Cámara"
        elif sim.id_cel_id:
            return "Celular"
        elif sim.id_roumod_id:
            return "Roumod"
        return "No asignado"

    # ── Agrupar consumos por SIM, día y unidad (MB / BS) ─────────
    consumos_grouped = []
    for sim in sims_qs:
        consumos_sim = consumos_qs.filter(id_sims=sim)

        # day_groups: {fecha: {"MB": consumo_obj, "BS": consumo_obj}}
        day_groups = defaultdict(dict)
        for c in consumos_sim:
            unidad_key = (c.unidad or "MB").upper()
            prev = day_groups[c.fecha].get(unidad_key)
            if prev is None or c.hora > prev.hora:
                day_groups[c.fecha][unidad_key] = c

        if not day_groups:
            continue

        # Calcular totales separados por unidad
        def calc_total(unidad_key):
            vals = []
            ilim = False
            for fecha_data in day_groups.values():
                c = fecha_data.get(unidad_key)
                if c:
                    if c.consumo == "ILIMITADO":
                        ilim = True
                    else:
                        try:
                            vals.append(float(c.consumo))
                        except ValueError:
                            pass
            if ilim:
                return "ILIMITADO"
            if len(vals) >= 2:
                return round(abs(vals[0] - vals[-1]), 2)
            if vals:
                return round(vals[0], 2)
            return ""

        consumos_grouped.append({
            "sim": sim,
            "day_groups": dict(day_groups),
            "total_mb": calc_total("MB"),
            "total_bs": calc_total("BS"),
            "ubicacion": sim.get_id_disp(),
            "tipo_disp": get_tipo_disp(sim),
        })

    # Ordenar por ubicación, luego por proveedor dentro de cada grupo
    consumos_grouped.sort(key=lambda x: (
        x["ubicacion"] or "",
        x["sim"].proveedor.nombre if x["sim"].proveedor else "",
        x["sim"].instancia or ""
    ))

    # ── Crear workbook ────────────────────────────────────────────
    wb = openpyxl.Workbook()
    ws = wb.active

    region_obj = Regiones.objects.filter(region_id=region_id).first()
    region_nombre = region_obj.nombre if region_obj else f"ID {region_id}"
    ws.title = f"SIMs {region_nombre}"[:31]

    # Estilos
    thin = Side(style="thin")
    medium = Side(style="medium")
    thin_border   = Border(left=thin, right=thin, top=thin, bottom=thin)
    medium_border = Border(left=medium, right=medium, top=medium, bottom=medium)

    FILL_TITLE  = PatternFill("solid", fgColor="1F3864")
    FILL_HEAD1  = PatternFill("solid", fgColor="2E75B6")
    FILL_HEAD2  = PatternFill("solid", fgColor="4472C4")
    FILL_HEAD3  = PatternFill("solid", fgColor="D9E1F2")
    FILL_SEP    = PatternFill("solid", fgColor="E2EFDA")
    FILL_TOTAL  = PatternFill("solid", fgColor="FFF2CC")
    FILL_ODD    = PatternFill("solid", fgColor="FFFFFF")
    FILL_EVEN   = PatternFill("solid", fgColor="EEF4FF")

    fw_bold  = Font(bold=True, color="FFFFFF", size=11)
    fd_bold  = Font(bold=True, color="1F3864", size=10)
    f_sep    = Font(bold=True, color="375623", size=10)
    f_normal = Font(size=9)
    f_total  = Font(bold=True, size=9)

    center = Alignment(horizontal="center", vertical="center", wrap_text=True)
    left_a = Alignment(horizontal="left",   vertical="center", wrap_text=True)

    # Columnas de información de la SIM
    INFO_COLS = ["Item", "Ubicación", "Instancia", "Código SIM", "Plan", "Proveedor"]
    NUM_INFO  = len(INFO_COLS)  # 6
    total_cols = NUM_INFO + (num_dias * 2) + 2
    last_col   = get_column_letter(total_cols)
    total_start = NUM_INFO + (num_dias * 2) + 1

    # ── Fila 1: Título ────────────────────────────────────────────
    ws.merge_cells(f"A1:{last_col}1")
    c = ws["A1"]
    c.value     = f"Reporte de Consumos SIM  |  {region_nombre}  |  {mes_nombre} {anio}"
    c.font      = Font(bold=True, color="FFFFFF", size=14)
    c.fill      = FILL_TITLE
    c.alignment = center
    ws.row_dimensions[1].height = 28

    # ── Fila 2: Grupos de cabecera ───────────────────────────────
    ws.merge_cells(f"A2:{get_column_letter(NUM_INFO)}2")
    c = ws.cell(row=2, column=1, value="Datos de la SIM")
    c.fill = FILL_HEAD1; c.font = fw_bold; c.alignment = center; c.border = thin_border

    day_start_col = NUM_INFO + 1
    day_end_col   = NUM_INFO + (num_dias * 2)
    ws.merge_cells(f"{get_column_letter(day_start_col)}2:{get_column_letter(day_end_col)}2")
    c = ws.cell(row=2, column=day_start_col,
                value=f"Consumos por Día — {mes_nombre} {anio}")
    c.fill = FILL_HEAD1; c.font = fw_bold; c.alignment = center; c.border = thin_border

    ws.merge_cells(f"{get_column_letter(total_start)}2:{get_column_letter(total_start+1)}2")
    c = ws.cell(row=2, column=total_start, value="Totales del Mes")
    c.fill = FILL_HEAD1; c.font = fw_bold; c.alignment = center; c.border = thin_border
    ws.row_dimensions[2].height = 22

    # ── Fila 3: Número de día (merge MB+BS) ─────────────────────
    for col_i in range(1, NUM_INFO + 1):
        ws.cell(row=3, column=col_i).fill   = FILL_HEAD2
        ws.cell(row=3, column=col_i).border = thin_border

    for d in range(1, num_dias + 1):
        col_mb = NUM_INFO + (d - 1) * 2 + 1
        col_bs = col_mb + 1
        ws.merge_cells(f"{get_column_letter(col_mb)}3:{get_column_letter(col_bs)}3")
        c = ws.cell(row=3, column=col_mb, value=f"{mes_nombre[:3]} {d:02d}")
        c.fill = FILL_HEAD2; c.font = fw_bold; c.alignment = center; c.border = thin_border

    c = ws.cell(row=3, column=total_start,   value="Total MB")
    c.fill = FILL_HEAD2; c.font = fw_bold; c.alignment = center; c.border = thin_border
    c = ws.cell(row=3, column=total_start+1, value="Total BS")
    c.fill = FILL_HEAD2; c.font = fw_bold; c.alignment = center; c.border = thin_border
    ws.row_dimensions[3].height = 20

    # ── Fila 4: Sub-cabeceras MB / BS y nombres de info ──────────
    for col_i, name in enumerate(INFO_COLS, 1):
        c = ws.cell(row=4, column=col_i, value=name)
        c.fill = FILL_HEAD3; c.font = fd_bold; c.alignment = center; c.border = thin_border

    for d in range(1, num_dias + 1):
        col_mb = NUM_INFO + (d - 1) * 2 + 1
        col_bs = col_mb + 1
        for col_i, label in [(col_mb, "MB"), (col_bs, "BS")]:
            c = ws.cell(row=4, column=col_i, value=label)
            c.fill = FILL_HEAD3; c.font = fd_bold; c.alignment = center; c.border = thin_border

    for col_i, label in [(total_start, "MB"), (total_start+1, "BS")]:
        c = ws.cell(row=4, column=col_i, value=label)
        c.fill = FILL_HEAD3; c.font = fd_bold; c.alignment = center; c.border = thin_border
    ws.row_dimensions[4].height = 18

    # Helper: formatear consumo a máximo 2 decimales
    def fmt_consumo(raw):
        if not raw or raw == "ILIMITADO":
            return raw if raw else ""
        try:
            return round(float(raw), 2)
        except (ValueError, TypeError):
            return raw

    # ── Filas de datos ────────────────────────────────────────────
    current_row       = 5
    item_counter      = 1
    data_row_idx      = 0
    current_ubicacion = None
    ubic_start_row    = None          # fila inicio del grupo de ubicación
    ubic_merge_ranges = []            # [(start_row, end_row)] para merge col B

    for item in consumos_grouped:
        sim       = item["sim"]
        ubicacion = item["ubicacion"]

        # Rastrear rangos de ubicación para merge posterior
        if ubicacion != current_ubicacion:
            if current_ubicacion is not None and ubic_start_row is not None:
                ubic_merge_ranges.append((ubic_start_row, current_row - 1))
            current_ubicacion = ubicacion
            ubic_start_row    = current_row

        fill_row = FILL_ODD if data_row_idx % 2 == 0 else FILL_EVEN

        # Datos de la SIM
        info_vals = [
            item_counter,
            ubicacion,
            sim.instancia or "",
            sim.sim_codigo or "",
            sim.plan or "",
            sim.proveedor.nombre if sim.proveedor else "No asignado",
        ]
        for col_i, val in enumerate(info_vals, 1):
            c = ws.cell(row=current_row, column=col_i, value=val)
            c.fill = fill_row; c.font = f_normal
            c.alignment = center; c.border = thin_border

        # Columnas de días: MB y BS separadas
        for d in range(1, num_dias + 1):
            fecha    = date(anio, mes, d)
            day_data = item["day_groups"].get(fecha, {})
            col_mb   = NUM_INFO + (d - 1) * 2 + 1
            col_bs   = col_mb + 1

            for col_i, key in [(col_mb, "MB"), (col_bs, "BS")]:
                c_obj = day_data.get(key)
                val   = fmt_consumo(c_obj.consumo) if c_obj else ""
                c = ws.cell(row=current_row, column=col_i, value=val)
                c.fill = fill_row; c.font = f_normal
                c.alignment = center; c.border = thin_border

        # Totales
        for col_i, val in [(total_start, item["total_mb"]),
                           (total_start+1, item["total_bs"])]:
            c = ws.cell(row=current_row, column=col_i, value=fmt_consumo(val))
            c.fill = FILL_TOTAL; c.font = f_total
            c.alignment = center; c.border = thin_border

        ws.row_dimensions[current_row].height = 16
        current_row  += 1
        item_counter += 1
        data_row_idx += 1

    # Cerrar último grupo de ubicación
    if current_ubicacion is not None and ubic_start_row is not None:
        ubic_merge_ranges.append((ubic_start_row, current_row - 1))

    # ── Combinar celdas de Ubicación (columna B) por grupo ────────
    for r_start, r_end in ubic_merge_ranges:
        if r_end > r_start:
            ws.merge_cells(f"B{r_start}:B{r_end}")
            merged_cell = ws.cell(row=r_start, column=2)
            merged_cell.alignment = Alignment(
                horizontal="center", vertical="center", wrap_text=True
            )
            merged_cell.fill = FILL_SEP
            merged_cell.font = f_sep
            merged_cell.border = medium_border

    # ── Anchos de columna: auto-ajustar al contenido ──────────────
    for col_cells in ws.columns:
        max_len = 0
        col_letter = get_column_letter(col_cells[0].column)
        for cell in col_cells:
            if cell.value is not None:
                max_len = max(max_len, len(str(cell.value)))
        ws.column_dimensions[col_letter].width = max(max_len + 2, 4)

    # Inmovilizar paneles en fila 5, columna I
    ws.freeze_panes = "I5"

    # ── Respuesta HTTP ────────────────────────────────────────────
    response = HttpResponse(
        content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )
    response["Content-Disposition"] = (
        f'attachment; filename="reportes_sims_{region_nombre}_{mes_nombre}_{anio}.xlsx"'
    )
    wb.save(response)
    return response
def time_to_seconds(t):
    return t.hour * 3600 + t.minute * 60 + t.second
  
# Reporte de SIMs con filtros
@role_required(is_sistemas)
def reportes_sims(request):
    logger.info("Entré a la vista reportes_sims con el usuario %s", request.user)
    security_logger.info(f"User {request.user} accessed SIM Reports")

    sims_qs = Sims.objects.select_related("region").all()
    consumos = Consumos.objects.select_related("id_sims")

    # Filtrar por parámetros
    region_id = request.GET.get("region")
    plan = request.GET.get("plan")
    proveedor = request.GET.get("proveedor")
    ubicacion = request.GET.get("ubicacion")
    mes = request.GET.get("mes")
    anio = request.GET.get("anio")
    print(f"Filtros: {region_id}, {proveedor}, {ubicacion}, {mes}, {anio}")
    if region_id:
        consumos = consumos.filter(id_sims__region_id=region_id)

    if proveedor:
        consumos = consumos.filter(id_sims__proveedor_id=proveedor)

    # Validar mes
    if mes:
        try:
            mes = int(mes)
            if mes < 1 or mes > 12:
                mes = datetime.now().month  # Usar el mes actual si el valor es inválido
        except ValueError:
            mes = datetime.now().month  # Usar el mes actual si mes no es un número válido
    else:
        mes = datetime.now().month  # Si no se pasa mes, usar el mes actual

    # Validar año
    if anio:
        try:
            anio = int(anio)
        except ValueError:
            anio = datetime.now().year  # Usar el año actual si el valor no es válido
    else:
        anio = datetime.now().year  # Si no se pasa año, usar el año actual

    # Filtrar consumos por mes y año
    if mes:
        consumos = consumos.filter(fecha__month=mes)
    if anio:
        consumos = consumos.filter(fecha__year=anio)

    # Agrupar consumos por SIM y obtener el más reciente por día
    consumos_grouped = []
    for sim in sims_qs:
        consumos_sim = consumos.filter(id_sims=sim)
        day_groups = {}
        total_consumo = 0  # Inicializamos el total de consumo para cada SIM
        consumos_list = []  # Lista para almacenar los consumos de cada SIM
        unidad = None
        ilimitado = False  # Variable para marcar si hay algún consumo ilimitado

        print(f"Procesando SIM: {sim.sim_codigo} - {sim.instancia}")

    # Iterar sobre los consumos del SIM
        for consumo in consumos_sim:
            if consumo.consumo != "ILIMITADO":
                try:
                    consumos_list.append(float(consumo.consumo))
                    if not unidad:
                        unidad = consumo.unidad  # Asignar la unidad del primer consumo numérico
                except ValueError:
                    consumos_list.append(0)  # Si no es numérico, agregar 0
            else:
                ilimitado = True  # Marcar como ilimitado si encontramos algún consumo ilimitado

    # Verificar si el SIM tiene datos completos
        if not sim.sim_codigo:  # Si no tiene sim_codigo, no mostrar "No asignado"
            print(f"SIM {sim.id_sims} no tiene sim_codigo, dejando vacío")

    # Procesar los consumos y agregar a los días
        for consumo in consumos_sim:
            fecha = consumo.fecha
            consumo_hora = time_to_seconds(consumo.hora)

            print(f"  Consumo: {consumo.consumo}, Fecha: {consumo.fecha}, Hora: {consumo.hora}")

            if fecha not in day_groups:
                day_groups[fecha] = consumo
                print(f"    Agregado consumo para {fecha}")
            else:
                if consumo.hora > day_groups[fecha].hora:
                    day_groups[fecha] = consumo  # Actualizar con el consumo más reciente
                    print(f"    Actualizado consumo para {fecha}")

    # Calcular el consumo total: restar el primer y el último valor de la lista
        if consumos_list:
            if ilimitado:
                total_consumo = "ILIMITADO"  # Si hay algún consumo ilimitado, el total es "ILIMITADO"
                unidad = "MB"  # Establecer la unidad a "ILIMITADO"
            else:
            # Calcular la resta entre el primer y el último consumo
                primer_consumo = consumos_list[0]
                ultimo_consumo = consumos_list[-1]
                total_consumo = primer_consumo - ultimo_consumo  # Restar primer y último valor

        # Asegurarse de que el total de consumo sea el valor absoluto
            total_consumo = abs(total_consumo)
            total_consumo = round(total_consumo, 2)

    # Si hay consumos, agregar al listado
        if day_groups:
            consumos_grouped.append({
            "sim": sim,
            "day_groups": day_groups,
            "total_consumo": total_consumo,
            "unidad": unidad
         })
    # Si no hay datos de consumos, añadir un mensaje
    if not consumos_grouped:
        consumos_grouped = [{"sim": None, "day_groups": "No hay datos de consumos"}]

    # Verifica los consumos agrupados
    print("Consumores agrupados por SIM:")
    for sim_group in consumos_grouped:
        print(f"SIM: {sim_group['sim'].sim_codigo if sim_group['sim'] and sim_group['sim'].sim_codigo else 'No sim_codigo'}")
        if isinstance(sim_group['day_groups'], str):  # Verifica si es el mensaje de 'No hay datos'
            print(f"  {sim_group['day_groups']}")
        else:
            for fecha, consumo in sim_group['day_groups'].items():
                print(f"  Fecha: {fecha} - Consumo: {consumo.consumo} | Unidad: {consumo.unidad}")

    # Obtener los nombres de los meses en español
    meses_espanol = [
        "Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio",
        "Julio", "Agosto", "Septiembre", "Octubre", "Noviembre", "Diciembre"
    ]
    mes_nombre = meses_espanol[mes - 1]  # El mes es 1 basado, por lo que restamos 1

    años = Consumos.objects.values('fecha__year').distinct().order_by('fecha__year')

    filtros = {
        "region": region_id,
        "plan": plan,
        "proveedor": proveedor,
        "ubicacion": ubicacion,
        "mes": mes,
        "anio": anio
    }
    consumos_grouped = sorted(consumos_grouped, key=lambda x: x['sim'].get_id_disp() if x['sim'] else '')

    # Calcular el número de días del mes seleccionado
    _, num_days = calendar.monthrange(anio, mes)
    dias_del_mes = [date(anio, mes, day) for day in range(1, num_days + 1)]
    ubicaciones_contadas = {}

# Contar cuántas veces aparece cada id_disp en las instancias
    ubicaciones_contadas = defaultdict(int)
    for item in consumos_grouped:
        sim = item.get("sim")
        if sim:
            id_disp = sim.get_id_disp()
            if id_disp:  # evita Nones/vacíos
                ubicaciones_contadas[id_disp] += 1
    context = {
        "sims": sims_qs,
        "consumos_grouped": consumos_grouped,
        "regiones": Regiones.objects.all(),
        "proveedores": Proveedor.objects.all(),
        "ubicaciones": DispositivoTecnica.objects.all(),
        "filtros": filtros,
        "meses_espanol": meses_espanol,
        "mes_nombre": mes_nombre,
        "dias_del_mes": dias_del_mes,
        "años": años ,
        "ubicaciones_contadas": ubicaciones_contadas  
    }

    print(consumos_grouped)
    return render(request, "sims/reportes.html", context)

# Iniciar scrapers para ENTEL

def sims_start_entel(request):
    logger.info("Entré a la vista sims_start_entel con el usuario %s", request.user)
    if request.method != "POST":
        return JsonResponse({"error": "Método no permitido"}, status=405)
    if _scraper_busy(LOCK_KEY_ENTEL):
        return JsonResponse({"error": "Scraper ENTEL en curso."}, status=409)

    headless = request.POST.get("headless", "1") == "1"
    job_id = uuid.uuid4()
    cache.set(LOCK_KEY_ENTEL, str(job_id), 3600)
    progress.update(str(job_id), {"status": "running", "step": "ENTEL: en cola…", "progress": 0})

    def _runner():
        try:
            _bg_worker_entel(job_id, headless)
        finally:
            cache.delete(LOCK_KEY_ENTEL)

    threading.Thread(target=_runner, daemon=True).start()
    return JsonResponse({"job_id": str(job_id)})


# Iniciar scrapers para TIGO
def sims_start_tigo(request):
    logger.info("Entré a la vista sims_start_tigo con el usuario %s", request.user)
    if request.method != "POST":
        return JsonResponse({"error": "Método no permitido"}, status=405)
    if _scraper_busy(LOCK_KEY_TIGO):
        return JsonResponse({"error": "Scraper TIGO en curso."}, status=409)

    headless = request.POST.get("headless", "1") == "1"
    job_id = uuid.uuid4()
    cache.set(LOCK_KEY_TIGO, str(job_id), 3600)
    progress.update(str(job_id), {"status": "running", "step": "TIGO: en cola…", "progress": 0})

    def _runner():
        try:
            _bg_worker_tigo(job_id, headless)
        finally:
            cache.delete(LOCK_KEY_TIGO)

    threading.Thread(target=_runner, daemon=True).start()
    return JsonResponse({"job_id": str(job_id)})


# Progreso del scraper
def sims_progress(request, job_id: uuid.UUID):
    data = progress.get(str(job_id))  # <-- ahora viene de cache vía progress.py
    if not data:
        return JsonResponse({"status": "unknown"}, status=404)
    return JsonResponse(data)


# Descargar archivo (no implementado)
@role_required(is_sistemas)
def sims_download(request, job_id: uuid.UUID):
    raise Http404("Esta versión no genera archivos para descargar.")


# Función para el scraper de ENTEL en segundo plano
def _bg_worker_entel(job_id: uuid.UUID, headless: bool):
    jid = str(job_id)
    progress.update(jid, {"step": "ENTEL: iniciando…", "progress": 0})
    try:
        title = run_scraper_entel(headless=headless, job_id=jid)  # dev view = screenshots (DEBUG)
        progress.set_done(jid, title=str(title))
    except Exception as e:
        progress.set_error(jid, str(e))


# Función para el scraper de TIGO en segundo plano
def _bg_worker_tigo(job_id: uuid.UUID, headless: bool):
    jid = str(job_id)
    progress.update(jid, {"step": "TIGO: iniciando…", "progress": 0})
    try:
        title = run_scraper_tigo(job_id=jid, headless=headless)  # dev view = screenshots (DEBUG)
        progress.set_done(jid, title=str(title))
    except Exception as e:
        progress.set_error(jid, str(e))


# ═════════════════════════════════════════════════════════════════════
#  CRUD de líneas SIM (gestiona qué líneas scrapea ENTEL/TIGO vía `activo`)
# ═════════════════════════════════════════════════════════════════════
from django.shortcuts import get_object_or_404, redirect
from django.contrib import messages
from django.db import IntegrityError, transaction
from sims.forms import SimsForm, DISPOSITIVO_TIPOS, dispositivo_form_class, SubUbicacionFormSet


# tipo de dispositivo -> campo FK en Sims que debe estar asignado
SIM_DISPOSITIVO_FK = {
    "mochila": "id_moch",
    "camara": "id_cam",
    "celular": "id_cel",
    "roumod": "id_roumod",
}


@role_required(is_sistemas)
def sims_list(request):
    qs = Sims.objects.select_related(
        "proveedor", "region", "id_moch", "id_cam", "id_cel", "id_roumod",
        "sububicacion", "sububicacion__dispositivo",
    )

    q = request.GET.get("q", "").strip()
    if q:
        from django.db.models import Q
        qs = qs.filter(Q(instancia__icontains=q) | Q(sim_codigo__icontains=q) | Q(plan__icontains=q))

    proveedor = request.GET.get("proveedor")
    if proveedor:
        qs = qs.filter(proveedor_id=proveedor)

    region = request.GET.get("region")
    if region:
        qs = qs.filter(region_id=region)

    plan = request.GET.get("plan")
    if plan:
        qs = qs.filter(plan=plan)

    dispositivo = request.GET.get("dispositivo")
    if dispositivo == "none":
        qs = qs.filter(**{f"{fk}__isnull": True for fk in SIM_DISPOSITIVO_FK.values()})
    elif dispositivo in SIM_DISPOSITIVO_FK:
        qs = qs.filter(**{f"{SIM_DISPOSITIVO_FK[dispositivo]}__isnull": False})

    estado = request.GET.get("activo")
    if estado in ("1", "0"):
        qs = qs.filter(activo=(estado == "1"))

    qs = qs.order_by("proveedor__nombre", "instancia")

    planes = (
        Sims.objects.exclude(plan__isnull=True).exclude(plan="")
        .values_list("plan", flat=True).distinct().order_by("plan")
    )
    return render(request, "sims/sims_list.html", {
        "items": qs,
        "proveedores": Proveedor.objects.all(),
        "regiones": Regiones.objects.all(),
        "planes": planes,
        "total": qs.count(),
        "activas": qs.filter(activo=True).count(),
        "filtro_q": q,
        "filtro_proveedor": proveedor or "",
        "filtro_region": region or "",
        "filtro_plan": plan or "",
        "filtro_dispositivo": dispositivo or "",
        "filtro_activo": estado or "",
    })


@role_required(is_sistemas)
def sims_create(request):
    if request.method == "POST":
        form = SimsForm(request.POST)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.created_by = request.user
            obj.updated_by = request.user
            obj.save()
            messages.success(request, "Línea SIM creada correctamente.")
            return redirect("sims:sims_list")
        messages.error(request, "Corrige los errores del formulario.")
    else:
        form = SimsForm()
    return render(request, "sims/sims_form.html", {
        "form": form, "titulo": "Nueva línea SIM", "action": "Crear",
    })


@role_required(is_sistemas)
def sims_update(request, pk):
    obj = get_object_or_404(Sims, pk=pk)
    if request.method == "POST":
        form = SimsForm(request.POST, instance=obj)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.updated_by = request.user
            obj.save()
            messages.success(request, "Línea SIM actualizada.")
            return redirect("sims:sims_list")
        messages.error(request, "Corrige los errores del formulario.")
    else:
        form = SimsForm(instance=obj)
    return render(request, "sims/sims_form.html", {
        "form": form, "titulo": f"Editar línea SIM #{obj.pk}", "action": "Guardar",
    })


@role_required(is_sistemas)
def sims_delete(request, pk):
    obj = get_object_or_404(Sims, pk=pk)
    if request.method == "POST":
        # Sims no tiene borrado lógico. Si tiene consumos registrados, el FK
        # (DO_NOTHING) impide el borrado: en ese caso la desactivamos para
        # conservar el histórico y sacarla del scraper.
        # El FK de consumos es deferido: el borrado falla recién al hacer commit,
        # cuando obj.delete() ya dejó obj.pk=None. Por eso la desactivación usa
        # un UPDATE por pk (la fila sigue existiendo tras el rollback), nunca obj.save().
        try:
            with transaction.atomic():
                obj.delete()
            messages.success(request, "Línea SIM eliminada.")
        except IntegrityError:
            Sims.objects.filter(pk=pk).update(activo=False, updated_by=request.user)
            messages.warning(
                request,
                "La línea tiene consumos registrados: se desactivó en lugar de "
                "eliminarla (ya no se scrapea, pero conserva su histórico).",
            )
        return redirect("sims:sims_list")
    return render(request, "mantenimiento/confirm_delete.html", {
        "obj": obj, "tipo": "Línea SIM", "cancel_url": "sims:sims_list",
    })


# ═════════════════════════════════════════════════════════════════════
#  CRUD de dispositivos (Mochilas UM, Cámaras, Celulares, Roumods)
# ═════════════════════════════════════════════════════════════════════
@role_required(is_sistemas)
def dispositivos_list(request):
    tipo_filtro = request.GET.get("tipo")
    region = request.GET.get("region")
    q = request.GET.get("q", "").strip()

    items = []
    for slug, (model, label, _extra) in DISPOSITIVO_TIPOS.items():
        if tipo_filtro and tipo_filtro != slug:
            continue
        qs = model.objects.select_related("region").prefetch_related("sububicaciones")
        if region:
            qs = qs.filter(region_id=region)
        if q:
            qs = qs.filter(nombre__icontains=q)
        for d in qs:
            items.append({"slug": slug, "label": label, "obj": d})

    items.sort(key=lambda x: (x["label"], (x["obj"].nombre or "")))
    return render(request, "sims/dispositivos_list.html", {
        "items": items,
        "tipos": DISPOSITIVO_TIPOS,
        "regiones": Regiones.objects.all(),
        "filtro_tipo": tipo_filtro or "",
        "filtro_region": region or "",
        "filtro_q": q,
        "total": len(items),
    })


@role_required(is_sistemas)
def dispositivo_create(request, tipo):
    if tipo not in DISPOSITIVO_TIPOS:
        raise Http404("Tipo de dispositivo desconocido.")
    label = DISPOSITIVO_TIPOS[tipo][1]
    FormClass = dispositivo_form_class(tipo)
    if request.method == "POST":
        form = FormClass(request.POST)
        formset = SubUbicacionFormSet(request.POST)
        if form.is_valid() and formset.is_valid():
            obj = form.save()
            formset.instance = obj
            formset.save()
            messages.success(request, f"{label} creado correctamente.")
            return redirect("sims:dispositivos_list")
        messages.error(request, "Corrige los errores del formulario.")
    else:
        form = FormClass()
        formset = SubUbicacionFormSet()
    return render(request, "sims/dispositivo_form.html", {
        "form": form, "formset": formset, "titulo": f"Nuevo {label}", "action": "Crear",
    })


@role_required(is_sistemas)
def dispositivo_update(request, tipo, pk):
    if tipo not in DISPOSITIVO_TIPOS:
        raise Http404("Tipo de dispositivo desconocido.")
    model, label, _extra = DISPOSITIVO_TIPOS[tipo]
    obj = get_object_or_404(model, pk=pk)
    FormClass = dispositivo_form_class(tipo)
    if request.method == "POST":
        form = FormClass(request.POST, instance=obj)
        formset = SubUbicacionFormSet(request.POST, instance=obj)
        if form.is_valid() and formset.is_valid():
            form.save()
            formset.save()
            messages.success(request, f"{label} actualizado.")
            return redirect("sims:dispositivos_list")
        messages.error(request, "Corrige los errores del formulario.")
    else:
        form = FormClass(instance=obj)
        formset = SubUbicacionFormSet(instance=obj)
    return render(request, "sims/dispositivo_form.html", {
        "form": form, "formset": formset, "titulo": f"Editar {label} #{obj.pk}", "action": "Guardar",
    })


@role_required(is_sistemas)
def dispositivo_delete(request, tipo, pk):
    if tipo not in DISPOSITIVO_TIPOS:
        raise Http404("Tipo de dispositivo desconocido.")
    model, label, _extra = DISPOSITIVO_TIPOS[tipo]
    obj = get_object_or_404(model, pk=pk)
    if request.method == "POST":
        # Si una SIM lo referencia el borrado falla recién en el commit (FK deferido),
        # con obj.pk ya en None: desactivamos con UPDATE por pk. `activo` vive en la
        # tabla base (herencia), así que el update apunta a DispositivoTecnica.
        try:
            with transaction.atomic():
                obj.delete()
            messages.success(request, f"{label} eliminado.")
        except IntegrityError:
            DispositivoTecnica.objects.filter(pk=pk).update(activo=False)
            messages.warning(
                request,
                "El dispositivo está asignado a una SIM: se desactivó en lugar "
                "de eliminarlo.",
            )
        return redirect("sims:dispositivos_list")
    return render(request, "mantenimiento/confirm_delete.html", {
        "obj": obj, "tipo": label, "cancel_url": "sims:dispositivos_list",
    })

@csrf_exempt
def start_axs(request):
    logger.info("Entré a la vista start_axs con el usuario %s", request.user)
    security_logger.info(f"User {request.user} started AXS task")

    headless = request.POST.get('headless') in ('1', 'true', 'True', 'on', 'yes')
    job_id = tasks.start_axs(headless=headless, actor="ui" if request.user.is_authenticated else "ui-anon")
    return JsonResponse({"job_id": job_id})

def sims_start_axs(request):
    logger.info("Entré a la vista sims_start_axs con el usuario %s", request.user)
    if request.method != "POST":
        return JsonResponse({"error": "Método no permitido"}, status=405)
    headless = request.POST.get("headless", "true") == "true"
    
    # Inicia la tarea y obtiene el job_id
    job_id = tasks.start_axs(headless=headless, actor="ui" if request.user.is_authenticated else "ui-anon")
    
    # Retorna un JSON con el estado de inicio
    return JsonResponse({
        "status": "started",
        "job_id": job_id
    })
