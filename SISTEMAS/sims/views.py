import threading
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
    from openpyxl.styles import Alignment, Font, Border, Side
    from openpyxl.utils import get_column_letter
    from openpyxl.styles import Alignment
    from django.http import HttpResponse
    from collections import defaultdict
    proveedor_str= request.GET.get("proveedor")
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
    

       

    # Obtener el mes en español
    meses_espanol = [
        "Enero","Febrero","Marzo","Abril","Mayo","Junio",
        "Julio","Agosto","Septiembre","Octubre","Noviembre","Diciembre"
    ]
    mes_nombre = meses_espanol[mes - 1]
    sims_qs = Sims.objects.filter(region_id=region_id)
    if proveedor_str:  # Filtrar por proveedor si se seleccionó
        sims_qs = sims_qs.filter(proveedor_id=proveedor_str)
    # Filtrar SIMs y consumos    
    consumos = Consumos.objects.select_related("id_sims").filter(fecha__month=mes, id_sims__region_id=region_id)
    if proveedor_str:
        consumos = consumos.filter(id_sims__proveedor_id=proveedor_str)    
    anio = consumos.first().fecha.year if consumos.exists() else 2025
    num_dias = calendar.monthrange(anio, mes)[1]
    # Agrupar consumos por SIM y día
    consumos_grouped = []
    for sim in sims_qs:
        consumos_sim = consumos.filter(id_sims=sim)  # sim es instancia de Sims

 # sim es instancia de Sims

        day_groups = {}
        consumos_list = []
        ilimitado = False
        unidad = None

        for c in consumos_sim:
            # Tomar el consumo más reciente por día
            fecha = c.fecha
            if fecha not in day_groups or c.hora > day_groups[fecha].hora:
                day_groups[fecha] = c

            if c.consumo == "ILIMITADO":
                ilimitado = True
            else:
                try:
                    consumos_list.append(float(c.consumo))
                    if not unidad:
                        unidad = c.unidad
                except ValueError:
                    consumos_list.append(0)

        # Calcular total consumo
        total_consumo = "ILIMITADO" if ilimitado else (abs(consumos_list[0] - consumos_list[-1]) if consumos_list else 0)
        if isinstance(total_consumo, (int, float)):
            total_consumo = round(total_consumo, 2)

        if day_groups:
            consumos_grouped.append({
                "sim": sim,
                "day_groups": day_groups,
                "total_consumo": total_consumo,
                "unidad": unidad if unidad else "No asignado"
            })

    # Crear Excel
    wb = openpyxl.Workbook()
    ws = wb.active

# Obtener la región como instancia
    region_obj = Regiones.objects.filter(region_id=region_id).first()
    region_nombre = region_obj.nombre if region_obj else f"ID {region_id}"

# Título
    ws.title = f"Reportes SIMs - {region_nombre}"
    ws.merge_cells('A1:L1')
    ws['A1'] = f"Consumos SIM - {region_nombre} - Mes {mes_nombre}"
    ws['A1'].alignment = Alignment(horizontal='center', vertical='center')
    ws['A1'].font = Font(bold=True, size=14)

    item_counter = 1

# Encabezado
    columns = ["Item","Ubicación", "Instancia", "Plan", "Proveedor"] + [f"{mes_nombre[:3]} {d:02d}" for d in range(1, num_dias + 1)] + ["Total", "Unidad"]
    ws.append(columns)

# Aplicar estilo al encabezado
    header_font = Font(bold=True)
    thin_border = Border(
        left=Side(style='thin'),
        right=Side(style='thin'),
        top=Side(style='thin'),
        bottom=Side(style='thin')
    )
    for col_num, column_title in enumerate(columns, 1):
        cell = ws.cell(row=2, column=col_num)  # La fila 2 es el encabezado
        cell.font = header_font
        cell.alignment = Alignment(horizontal='center', vertical='center')
        cell.border = thin_border

# Llenar filas
    for item in consumos_grouped:
        sim = item["sim"]
        row = [
        item_counter,
        sim.get_id_disp(),
        sim.instancia,
        sim.plan,
        sim.proveedor.nombre if sim.proveedor else "No asignado"
        ]
        for d in range(1, num_dias + 1):
            fecha = date(anio, mes, d)
            c = item["day_groups"].get(fecha)
            row.append(c.consumo if c else "")
        row.append(item["total_consumo"])
        row.append(item["unidad"])
        ws.append(row)
        item_counter += 1

# Aplicar bordes y ajuste automático
    for row in ws.iter_rows(min_row=3, max_row=ws.max_row, min_col=1, max_col=len(columns)):
        for cell in row:
            cell.border = thin_border
            cell.alignment = Alignment(horizontal='center', vertical='center')

# Ajustar ancho de columna automáticamente
    for i, col in enumerate(ws.columns, 1):
        max_length = 0
        column = get_column_letter(i)
        for cell in col:
            if cell.value:
                max_length = max(max_length, len(str(cell.value)))
        adjusted_width = (max_length + 2)
        ws.column_dimensions[column].width = adjusted_width

# Preparar respuesta
    response = HttpResponse(content_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
    response['Content-Disposition'] = f'attachment; filename="reportes_sims_{region_nombre}_{mes_nombre}.xlsx"'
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
    if cache.get(LOCK_KEY_ENTEL):
        return JsonResponse({"error": "Scraper ENTEL en curso."}, status=409)
    cache.set(LOCK_KEY_ENTEL, True, 3600)

    headless = request.POST.get("headless", "1") == "1"
    job_id = uuid.uuid4()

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
    if cache.get(LOCK_KEY_TIGO):
        return JsonResponse({"error": "Scraper TIGO en curso."}, status=409)
    cache.set(LOCK_KEY_TIGO, True, 3600)

    headless = request.POST.get("headless", "1") == "1"
    job_id = uuid.uuid4()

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
        title = run_scraper_entel(headless=headless, job_id=jid)  # scrapers también actualizan progress
        progress.set_done(jid, title=str(title))
    except Exception as e:
        progress.set_error(jid, str(e))


# Función para el scraper de TIGO en segundo plano
def _bg_worker_tigo(job_id: uuid.UUID, headless: bool):
    jid = str(job_id)
    progress.update(jid, {"step": "TIGO: iniciando…", "progress": 0})
    try:
        title = run_scraper_tigo(job_id=jid, headless=headless)
        progress.set_done(jid, title=str(title))
    except Exception as e:
        progress.set_error(jid, str(e))
