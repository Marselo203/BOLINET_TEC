# pages/views.py
import logging
import threading
import uuid
import os
from datetime import timedelta

import requests
from django.conf import settings
from django.contrib.auth.decorators import login_required
from core.decorators import role_required, is_sistemas
from django.core.cache import cache
from django.db.models import Prefetch
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_POST
from django.core.files.base import ContentFile
from django.views.decorators.csrf import csrf_exempt
import json
import io
from .models import QRTemplate, QRGenerated
from .utils import generar_qr_imagen

from core.models import PC, Accesorio
from sims import progress
from sims.scraperENTEL import run_scraper
from django.utils import timezone
logger = logging.getLogger(__name__)


# =========================
#  UPTIMEROBOT HELPER
# =========================

def _get_uptimerobot_summary():
    """
    Llama a UptimeRobot (v2/getMonitors) y devuelve un resumen amigable
    para el dashboard. Cachea el resultado ~60s para no pasar el rate limit.
    """
    api_key = getattr(settings, "UPTIMEROBOT_API_KEY", "u3011488-36da749fa459a9ea5a815f0d")
    if not api_key:
        return {
            "enabled": False,
            "error": "Configura UPTIMEROBOT_API_KEY en settings.py o en tus variables de entorno.",
            "monitors": [],
            "totals": None,
        }

    cache_key = "uptimerobot_dashboard_summary"
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    url = "https://api.uptimerobot.com/v2/getMonitors"
    payload = {
        "api_key": api_key,
        "format": "json",
        # ratios de uptime para 7 y 30 días
        "custom_uptime_ratios": "7-30",
        # promedios de respuesta
        "response_times": "1",
        "response_times_average": "30",
        # uptime “all time”
        "all_time_uptime_ratio": "1",
        # con 50 monitores basta para un panel
        "limit": "50",
    }
    headers = {
        "content-type": "application/x-www-form-urlencoded",
        "cache-control": "no-cache",
    }

    try:
        resp = requests.post(url, data=payload, headers=headers, timeout=5)
        resp.raise_for_status()
        data = resp.json()
    except Exception as e:
        logger.exception("Error al llamar a UptimeRobot")
        summary = {
            "enabled": True,
            "error": "No se pudo conectar a UptimeRobot.",
            "monitors": [],
            "totals": None,
        }
        cache.set(cache_key, summary, 60)
        return summary

    if data.get("stat") != "ok":
        summary = {
            "enabled": True,
            "error": data.get("error", "Respuesta no válida de UptimeRobot."),
            "monitors": [],
            "totals": None,
        }
        cache.set(cache_key, summary, 60)
        return summary

    raw_monitors = data.get("monitors", [])

    # Map de estados según la documentación:
    # 0 - paused, 1 - not checked yet, 2 - up, 8 - seems down, 9 - down
    status_counts = {"up": 0, "down": 0, "paused": 0, "unknown": 0}
    monitors = []

    for m in raw_monitors:
        status_code = m.get("status")
        if status_code == 2:
            status_label = "up"
        elif status_code in (8, 9):
            status_label = "down"
        elif status_code in (0, 1):
            status_label = "paused"
        else:
            status_label = "unknown"

        status_counts[status_label] += 1

        # ratios personalizados 7-30 días
        ratio_7 = ratio_30 = None
        custom = (m.get("custom_uptime_ratios") or "").split("-")
        if len(custom) >= 1 and custom[0]:
            ratio_7 = custom[0]
        if len(custom) >= 2 and custom[1]:
            ratio_30 = custom[1]

        monitors.append(
            {
                "id": m.get("id"),
                "name": m.get("friendly_name"),
                "url": m.get("url"),
                "status": status_label,
                "status_code": status_code,
                "interval": m.get("interval"),
                "all_time_uptime": m.get("all_time_uptime_ratio"),
                "uptime_7": ratio_7,
                "uptime_30": ratio_30,
                "avg_response_time": m.get("average_response_time"),
            }
        )

    # Ordenar: primero caídos, luego peores uptime 30d
    def _sort_key(m):
        try:
            uptime_30 = float(m["uptime_30"]) if m["uptime_30"] not in (None, "") else 100.0
        except Exception:
            uptime_30 = 100.0
        # False < True → “down” adelante
        is_down = m["status"] != "down"
        return (is_down, uptime_30)

    monitors.sort(key=_sort_key)

    totals = {
        "count": len(raw_monitors),
        "up": status_counts["up"],
        "down": status_counts["down"],
        "paused": status_counts["paused"],
    }

    summary = {
        "enabled": True,
        "error": None,
        # mostramos sólo los primeros 5 en el panel
        "monitors": monitors[:5],
        "totals": totals,
    }

    # cache 1 minuto
    cache.set(cache_key, summary, 60)
    return summary


# =========================
#  INVENTARIO
# =========================

@role_required(is_sistemas)
def inventario(request):
    logger.info("Entré a la vista inventario con el usuario %s", request.user)
    # Prefetch de accesorios para cada PC (evita N+1)
    acc_qs = Accesorio.objects.select_related(
        "area", "region", "responsable"
    ).order_by("tipo", "marca", "modelo")

    pcs = (
        PC.objects.select_related("gpu", "area", "responsable", "region")
        .prefetch_related(Prefetch("accesorios", queryset=acc_qs))
        .order_by("area__nombre", "responsable__apellido", "nombre")
    )

    items = []
    numero = 1
    for pc in pcs:
        ciudad = getattr(pc.region, "nombre", None) or str(
            getattr(pc, "region", "") or ""
        ) or "—"
        area = getattr(pc, "area", None) or "—"
        responsable = getattr(pc, "responsable", None) or "—"
        nombre_equipo = getattr(pc, "nombre", None) or "—"
        descripcion = getattr(pc, "descripcion", None) or "—"
        red = getattr(pc, "red", None) or getattr(pc, "ip", None) or "—"
        marca = getattr(pc, "marca", None) or "—"
        modelo = getattr(pc, "modelo", None) or "—"
        serie = getattr(pc, "serie", None) or "—"
        procesador = getattr(pc, "procesador", None) or "—"

        rams = getattr(pc, "rams", None) or []
        roms = getattr(pc, "rom", None) or []
        memoria_ram = ", ".join([str(x) for x in rams]) or "—"
        capacidad_disco = ", ".join([str(x) for x in roms]) or "—"

        so = getattr(pc, "so", None) or getattr(pc, "sistema_operativo", None) or "—"
        office = getattr(pc, "office", None) or "—"
        antivirus = "Sí" if bool(getattr(pc, "antivirus", False)) else "No"

        precio = getattr(pc, "precio", None)
        if isinstance(precio, (int, float)):
            precio = f"{precio:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
        else:
            precio = precio or "—"

        categoria = getattr(pc, "categoria", None) or "PC"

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
            if hasattr(renovacion, "isoformat")
            else (str(renovacion) if renovacion else "—")
        )

        observaciones = getattr(pc, "observaciones", None) or getattr(
            pc, "historial", None
        ) or "—"

        codigo_qr = getattr(pc, "codigo_qr", None) or "—"
        disponible = "Sí" if bool(
            getattr(pc, "disponibilidad", False) or getattr(pc, "disponible", False)
        ) else "No"
        estado = getattr(pc, "estado", None) or "—"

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
                "mouses"
                if "mouse" in t
                else "teclados"
                if t in {"teclado", "keyboard"}
                else "monitores"
                if "monitor" in t
                else "impresoras"
                if "impresora" in t or "printer" in t
                else "tarjetas"
                if "tarjeta" in t or "gpu" in t or "video" in t
                else "otros"
            )
            txt = (
                f"{acc.marca or ''} {acc.modelo or ''} "
                f"{('#' + acc.serie) if acc.serie else ''}"
            ).strip() or (acc.tipo or "Accesorio")
            buckets[etiqueta].append(txt)

        try:
            if getattr(pc, "gpu", None):
                buckets["tarjetas"].append(str(pc.gpu))
        except Exception:
            pass

        acc_otros = buckets["otros"][:3]
        acc1 = acc_otros[0] if len(acc_otros) >= 1 else "—"
        acc2 = acc_otros[1] if len(acc_otros) >= 2 else "—"
        acc3 = acc_otros[2] if len(acc_otros) >= 3 else "—"

        items.append(
            {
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
            }
        )
        numero += 1

    ctx = {
        "items": items,
    }
    return render(request, "mantenimiento/inventario.html", ctx)


# =========================
#  DASHBOARD
# =========================

@role_required(is_sistemas)
def dashboard(request):
    logger.info("Entré a la vista dashboard con el usuario %s", request.user)

    u = request.user

    ctx = {
        "can_mant": u.has_perm("mantenimiento.view_*") or u.groups.filter(name__in=["Sistemas", "Jefe_de_Sistemas", "Admin"]).exists(),
        "can_sims": u.has_perm("sims.view_sims") or u.groups.filter(name__in=["Sistemas", "Jefe_de_Sistemas", "Admin"]).exists(),
        "can_inv": u.has_perm("core.view_pc") or u.groups.filter(name__in=["Sistemas", "Jefe_de_Sistemas", "Admin"]).exists(),
        "can_imp": u.has_perm("impresoras.view_tonertinta") or u.groups.filter(name__in=["Sistemas", "Jefe_de_Sistemas", "Admin"]).exists(),
        "can_tec_reg": u.groups.filter(name__in=["Tecnica", "Jefe de Técnica", "Admin"]).exists(),
        "is_staff": u.is_staff,
        "uptimerobot": _get_uptimerobot_summary(),
    }
    return render(request, "pages/dashboard.html", ctx)


# =========================
#  ERRORES / OTROS REPORTES
# =========================

def error_403(request, exception=None):
    return render(request, "403.html", status=403)


def permission_denied(request, exception):
    return render(request, "403.html", status=403)


def reportes_sims(request):
    return render(request, "sims/home.html")



def home(request):
    logger.info("Entré a la vista home con el usuario %s", request.user)
    context = {
        "uptimerobot": _get_uptimerobot_summary(),
        "can_mant": True,  # Temporal para test
        "can_sims": True,  # Temporal para test  
        "can_inv": True,   # Temporal para test
        "can_tec_reg": True, # Temporal para test
        "is_staff": True,  # Temporal para test
    }
    return render(request, "home.html", context)


@login_required
def module_hub(request):
    """Staff/user portal showing available modules based on session token."""
    logger.info("Entré a la vista module_hub con el usuario %s", request.user)
    token = getattr(request, 'user_token', None)
    if token and 'modules' in token:
        modules = token['modules']
    else:
        # Fallback: generate on the fly
        from core.auth_token import generate_user_token
        token = generate_user_token(request.user)
        modules = token.get('modules', [])
    return render(request, "module_hub.html", {"modules": modules})


def reportes_ventas(request):
    logger.info("Entré a la vista reportes_ventas con el usuario %s", request.user)
    return HttpResponse(
        "<h1>Reportes Ventas</h1><p>Acá irá tu panel de ventas.</p>"
    )


def reportes_toner(request):
    logger.info("Entré a la vista reportes_toner con el usuario %s", request.user)
    return HttpResponse(
        "<h1>Reportes Toner</h1><p>Acá irá tu panel de toner.</p>"
    )


def reportes_extra(request):
    logger.info("Entré a la vista reportes_extra con el usuario %s", request.user)
    return HttpResponse(
        "<h1>Reportes Extra</h1><p>Sección temporal. Dime el nombre final y lo cambio.</p>"
    )


# =========================
#  SCRAPER SIMS
# =========================

def _worker(job_id: str, base_url: str, headless: bool):
    try:
        progress.init(job_id, title="Scraping SIMs")
        progress.update(job_id, {"step": "Abriendo navegador…", "progress": 1})
        run_scraper(base_url, headless=headless, job_id=job_id)
        if progress.get(job_id).get("status") == "running":
            progress.set_done(job_id, title="Reporte SIMs")
    except Exception as e:
        progress.set_error(job_id, f"{e.__class__.__name__}: {e}")


@require_POST
def start(request):
    logger.info("Entré a la vista start (scraper launcher) con el usuario %s", request.user)
    job_id = str(uuid.uuid4())
    base_url = request.POST.get("base_url") or "https://micuenta.entel.bo/"
    headless = request.POST.get("headless") in ("1", "true", "True", "on")
    t = threading.Thread(
        target=_worker, args=(job_id, base_url, headless), daemon=True
    )
    t.start()
    return JsonResponse({"job_id": job_id})

# =========================
#  TELEGRAM MONITOR
# =========================

from Monitores.models import TelegramRecipient
from django import forms
from django.shortcuts import redirect

class TelegramRecipientForm(forms.ModelForm):
    class Meta:
        model = TelegramRecipient
        fields = ['name', 'chat_id', 'enabled', 'start_time', 'end_time', 'days']
        widgets = {
            'name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ej: Juan Pérez'}),
            'chat_id': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ej: 123456789'}),
            'enabled': forms.CheckboxInput(attrs={'class': 'form-check-input', 'style': 'margin-left: 10px;'}),
            'start_time': forms.TimeInput(attrs={'class': 'form-control', 'type': 'time'}),
            'end_time': forms.TimeInput(attrs={'class': 'form-control', 'type': 'time'}),
            'days': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '0,1,2,3,4,5,6'}),
        }
        labels = {
            'name': 'Nombre',
            'chat_id': 'Chat ID',
            'enabled': 'Habilitado',
            'start_time': 'Hora Inicio',
            'end_time': 'Hora Fin',
            'days': 'Días Permitidos (0=Lun, 6=Dom)',
        }

@role_required(is_sistemas)
def recipients_list(request):
    logger.info("Entré a la vista recipients_list con el usuario %s", request.user)
    # Filtrar recipients no eliminados
    recipients = TelegramRecipient.objects.filter(is_deleted=False).order_by('-enabled', 'name')
    
    if request.method == 'POST':
        form = TelegramRecipientForm(request.POST)
        if form.is_valid():
            recipient = form.save()
            logger.info("Usuario %s creó destinatario: %s (%s)", request.user, recipient.name, recipient.chat_id)
            return redirect('recipients_list')
        else:
            logger.warning("Error al crear destinatario por usuario %s: %s", request.user, form.errors)
    else:
        form = TelegramRecipientForm()
        
    return render(request, 'pages/recipients_list.html', {'recipients': recipients, 'form': form})

@role_required(is_sistemas)
def recipient_delete(request, pk):
    """Soft delete - marca el recipient como eliminado sin borrarlo de la BD"""
    logger.info("Intento de eliminar destinatario ID %s por usuario %s", pk, request.user)
    try:
        recipient = TelegramRecipient.objects.get(pk=pk, is_deleted=False)
        if request.method == 'POST':
            name = recipient.name
            recipient.is_deleted = True
            recipient.save()
            logger.info("Destinatario %s eliminado lógicamente por %s", name, request.user)
        return redirect('recipients_list')
    except TelegramRecipient.DoesNotExist:
        logger.error("Intento de eliminar destinatario inexistente ID %s por %s", pk, request.user)
        return redirect('recipients_list')

@role_required(is_sistemas)
def recipient_edit(request, pk):
    """Editar un recipient existente"""
    logger.info("Intento de editar destinatario ID %s por usuario %s", pk, request.user)
    try:
        recipient = TelegramRecipient.objects.get(pk=pk, is_deleted=False)
        if request.method == 'POST':
            form = TelegramRecipientForm(request.POST, instance=recipient)
            if form.is_valid():
                form.save()
                logger.info("Destinatario %s editado por %s", recipient.name, request.user)
                return JsonResponse({'success': True})
            else:
                logger.warning("Error al editar destinatario ID %s: %s", pk, form.errors)
                return JsonResponse({'success': False, 'errors': form.errors}, status=400)
        return JsonResponse({'success': False, 'error': 'Método no permitido'}, status=405)
    except TelegramRecipient.DoesNotExist:
        logger.error("Intento de editar destinatario inexistente ID %s", pk)
        return JsonResponse({'success': False, 'error': 'Destinatario no encontrado'}, status=404)

@role_required(is_sistemas)
def recipient_toggle(request, pk):
    """Toggle enabled/disabled del recipient"""
    logger.info("Toggle de destinatario ID %s por usuario %s", pk, request.user)
    try:
        recipient = TelegramRecipient.objects.get(pk=pk, is_deleted=False)
        if request.method == 'POST':
            recipient.enabled = not recipient.enabled
            recipient.save()
            status = "habilitado" if recipient.enabled else "deshabilitado"
            logger.info("Destinatario %s %s por %s", recipient.name, status, request.user)
            return JsonResponse({'success': True, 'enabled': recipient.enabled})
        return JsonResponse({'success': False, 'error': 'Método no permitido'}, status=405)
    except TelegramRecipient.DoesNotExist:
        logger.error("Intento de toggle en destinatario inexistente ID %s", pk)
        return JsonResponse({'success': False, 'error': 'Destinatario no encontrado'}, status=404)

@role_required(is_sistemas)
def recipient_ping(request, pk):
    """Envía un mensaje de prueba al destinatario especificado"""
    logger.info("Intento de ping a destinatario ID %s por usuario %s", pk, request.user)
    try:
        recipient = TelegramRecipient.objects.get(pk=pk)
        
        # Token harcodeado (temporal, idealmente mover a settings/env)
        BOT_TOKEN = "8577015564:AAGuXjaXUy2ul8xSpBxzs2_PCDhhp98YHcs"
        
        message = (
            f"🔔 <b>PRUEBA DE CONEXIÓN</b>\n\n"
            f"Hola {recipient.name},\n"
            f"Este es un mensaje de prueba enviado desde el Dashboard de Admin.\n\n"
            f"⏰ <b>Hora:</b> {timezone.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
            f"✅ Si recibes esto, tu configuración es correcta."
        )
        
        url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
        payload = {
            "chat_id": recipient.chat_id,
            "text": message,
            "parse_mode": "HTML"
        }
        
        try:
            resp = requests.post(url, json=payload, timeout=5)
            if resp.status_code == 200:
                logger.info("Ping enviado correctamente a %s (%s)", recipient.name, recipient.chat_id)
            else:
                logger.error("Error al enviar ping a %s: %s %s", recipient.name, resp.status_code, resp.text)
        except Exception as e:
            logger.exception("Excepción al enviar ping a %s", recipient.name)
            
        return redirect('recipients_list')
        
    except TelegramRecipient.DoesNotExist:
        logger.error("Intento de ping a destinatario inexistente ID %s", pk)
        return redirect('recipients_list')

# =========================
#  QR GENERATOR
# =========================

@role_required(is_sistemas)
def qr_generator_view(request):
    logger.info("Entré a la vista qr_generator_view con el usuario %s", request.user)
    templates = QRTemplate.objects.all().order_by('-created_at')
    return render(request, "pages/qr_generator.html", {"templates": templates})

@role_required(is_sistemas)
@require_POST
def generate_qr_api(request):
    try:
        data = json.loads(request.body)
        campos = data.get("campos", []) # List of {name, value}
        
        # Use absolute path for logo
        logo_path = os.path.join(settings.BASE_DIR, "Bolivisión2025.png")
        if not os.path.exists(logo_path):
             # Fallback or try utilitades if needed, but user said root
             # Try old path just in case
             possible_paths = [
                 logo_path,
                 os.path.join(settings.BASE_DIR, "UTILITADES", "Bolivisión2025.png")
             ]
             for p in possible_paths:
                 if os.path.exists(p):
                     logo_path = p
                     break
        
        # Build payload
        from .utils import construir_payload
        payload = construir_payload(campos)
        
        # Generate Image
        img = generar_qr_imagen(payload, logo_path=logo_path)
        
        if not img:
             return JsonResponse({"success": False, "error": "Error generando imagen"}, status=500)

        # Save to DB
        blob = io.BytesIO()
        img.save(blob, format="PNG")
        
        # Extract name for file if possible
        name_val = "QR"
        for c in campos:
            if c.get("name", "").lower() == "nombre":
                name_val = c.get("value", "QR")
                break
        
        
        file_name = f"{name_val}_{uuid.uuid4().hex[:8]}.png"
        
        # Check if updating (ID provided?) - actually user asked for regeneration in edit form
        # But this is "generate_api" which creates new usually. 
        # I'll let update_api handle updates, and this one handles new.
        # WAIT, user wants "change data and regenerate".
        
        qr_obj = QRGenerated(name=name_val, data=campos)
        qr_obj.image.save(file_name, ContentFile(blob.getvalue()))
        qr_obj.save()
        
        return JsonResponse({
            "success": True, 
            "image_url": qr_obj.image.url,
            "id": qr_obj.id
        })
        
    except Exception as e:
        logger.exception("Error generating QR")
        return JsonResponse({"success": False, "error": str(e)}, status=500)

@role_required(is_sistemas)
def qr_template_api(request):
    if request.method == "POST":
        try:
            data = json.loads(request.body)
            name = data.get("name")
            campos = data.get("campos")
            
            if not name or not campos:
                return JsonResponse({"success": False, "error": "Faltan datos"}, status=400)
                
            tpl = QRTemplate.objects.create(name=name, data=campos)
            return JsonResponse({"success": True, "id": tpl.id})
        except Exception as e:
            return JsonResponse({"success": False, "error": str(e)}, status=500)
            
    elif request.method == "GET":
        templates = QRTemplate.objects.all().order_by('-created_at')
        data = [{"id": t.id, "name": t.name, "data": t.data} for t in templates]
        return JsonResponse({"templates": data})
        
    return JsonResponse({"error": "Method not allowed"}, status=405)

@role_required(is_sistemas)
def delete_qr_template_api(request, pk):
    if request.method == "POST":
        try:
            QRTemplate.objects.get(pk=pk).delete()
            return JsonResponse({"success": True})
        except QRTemplate.DoesNotExist:
            return JsonResponse({"success": False, "error": "Template not found"}, status=404)
    return JsonResponse({"error": "Method not allowed"}, status=405)

# === QR CRUD APIs ===

@role_required(is_sistemas)
def qr_generator_view(request):
    """Main Generator Page"""
    # Fetch templates for initial dropdown
    templates = QRTemplate.objects.all().order_by('-created_at')
    
    context = {
        # Only simple serialized data if really needed, but API fetching is preferred for dynamic stuff
        "templates": templates, 
    }
    return render(request, "pages/qr_generator.html", context)

@role_required(is_sistemas)
def qr_list_view(request):
    """List Page"""
    return render(request, "pages/qr_list.html")

@role_required(is_sistemas)
def qr_template_view(request):
    """Templates Management Page"""
    return render(request, "pages/qr_templates.html")

@role_required(is_sistemas)
def qr_edit_view(request, pk):
    """Edit Page"""
    try:
        qr = QRGenerated.objects.get(pk=pk)
    except QRGenerated.DoesNotExist:
        # Redirect or show 404
        return render(request, "404.html", status=404) # Assuming 404 template or generic logic
    
    return render(request, "pages/qr_edit.html", {"qr": qr})

@role_required(is_sistemas)
def qr_list_api(request):
    """List generated QRs"""
    qrs = QRGenerated.objects.all().order_by('-created_at')
    data = []
    for q in qrs:
        data.append({
            "id": q.id,
            "name": q.name,
            "url": q.image.url if q.image else "",
            "data": q.data,
            "created": q.created_at.strftime("%Y-%m-%d %H:%M")
        })
    return JsonResponse({"qrs": data})

@role_required(is_sistemas)
@require_POST
def qr_delete_api(request, pk):
    try:
        qr = QRGenerated.objects.get(pk=pk)
        qr.delete()
        return JsonResponse({"success": True})
    except QRGenerated.DoesNotExist:
        return JsonResponse({"success": False, "error": "QR not found"}, status=404)

@role_required(is_sistemas)
@require_POST
def qr_update_api(request, pk):
    """Regenerates QR with new data"""
    try:
        qr = QRGenerated.objects.get(pk=pk)
        data = json.loads(request.body)
        campos = data.get("campos", [])
        
        # 1. Regenerate Image
        from .utils import construir_payload, generar_qr_imagen
        
        # Resolve logo path
        logo_path = os.path.join(settings.BASE_DIR, "Bolivisión2025.png")
        if not os.path.exists(logo_path):
             path2 = os.path.join(settings.BASE_DIR, "UTILITADES", "Bolivisión2025.png")
             if os.path.exists(path2):
                 logo_path = path2
        
        payload = construir_payload(campos)
        img = generar_qr_imagen(payload, logo_path=logo_path)
        
        if not img:
             return JsonResponse({"success": False, "error": "Error generando imagen"}, status=500)

        # 2. Extract new name
        name_val = "QR"
        for c in campos:
             if c.get("name", "").lower() == "nombre":
                 name_val = c.get("value", "QR")
                 break

        # 3. Save new image content
        blob = io.BytesIO()
        img.save(blob, format="PNG")
        
        file_name = f"{name_val}_{uuid.uuid4().hex[:8]}.png"
        
        # Replace image and update data
        qr.image.save(file_name, ContentFile(blob.getvalue()), save=False)
        qr.name = name_val
        qr.data = campos
        qr.save()
        
        return JsonResponse({
            "success": True, 
            "image_url": qr.image.url
        })

    except QRGenerated.DoesNotExist:
        return JsonResponse({"success": False, "error": "QR Not Found"}, status=404)
    except Exception as e:
        logger.exception("Error updating QR")
        return JsonResponse({"success": False, "error": str(e)}, status=500)
