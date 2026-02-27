# mantenimiento/views.py
import base64
from datetime import timedelta

from django.shortcuts import render
from django.db.models import Prefetch
from django.contrib.auth.decorators import login_required
from core.decorators import role_required, is_sistemas

from core.models import PC, Accesorio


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
        .order_by("area__nombre", "responsable__apellido", "nombre")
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
