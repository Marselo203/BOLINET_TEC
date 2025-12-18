# pages/views.py
import logging
import threading
import uuid
from datetime import timedelta

import requests
from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.db.models import Prefetch
from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_POST

from core.models import PC, Accesorio
from sims import progress
from sims.scraperENTEL import run_scraper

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

@login_required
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

@login_required
def dashboard(request):
    logger.info("Entré a la vista dashboard con el usuario %s", request.user)

    u = request.user

    ctx = {
        "can_mant": u.has_perm("mantenimiento.view_*") or u.groups.filter(name__in=["Sistemas", "Admin"]).exists(),
        "can_sims": u.has_perm("sims.view_sims") or u.groups.filter(name__in=["Sistemas", "Admin"]).exists(),
        "can_inv": u.has_perm("core.view_pc") or u.groups.filter(name__in=["Sistemas", "Admin"]).exists(),
        "can_tec_reg": u.groups.filter(name__in=["Tecnica", "Admin"]).exists(),
        "is_staff": u.is_staff,
        "uptimerobot": _get_uptimerobot_summary(),  # <-- Esto es clave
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

from core.models import TelegramRecipient
from django import forms
from django.shortcuts import redirect

class TelegramRecipientForm(forms.ModelForm):
    class Meta:
        model = TelegramRecipient
        fields = ['nombre', 'chat_id', 'activo']
        widgets = {
            'nombre': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ej: Juan Pérez'}),
            'chat_id': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Ej: 123456789'}),
            'activo': forms.CheckboxInput(attrs={'class': 'form-check-input'})
        }

@login_required
def recipients_list(request):
    logger.info("Entré a la vista recipients_list con el usuario %s", request.user)
    recipients = TelegramRecipient.objects.all().order_by('-activo', 'nombre')
    
    if request.method == 'POST':
        form = TelegramRecipientForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('recipients_list')
    else:
        form = TelegramRecipientForm()
        
    return render(request, 'pages/recipients_list.html', {'recipients': recipients, 'form': form})

@login_required
def recipient_delete(request, pk):
    logger.info("Entré a la vista recipient_delete con el usuario %s", request.user)
    recipient = TelegramRecipient.objects.get(pk=pk)
    if request.method == 'POST':
        recipient.delete()
    return redirect('recipients_list')
