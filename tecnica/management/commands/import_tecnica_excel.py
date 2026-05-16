# tecnica/management/commands/import_tecnica_excel.py

from __future__ import annotations

import unicodedata
from decimal import Decimal, InvalidOperation

import pandas as pd
from django.apps import apps
from django.core.management.base import BaseCommand
from django.db import IntegrityError, transaction
from django.db.models import BooleanField, CharField, TextField
from django.utils.text import slugify


def _norm_col(s: str) -> str:
    """
    Normaliza nombres de columnas: sin acentos, minúsculas, espacios->_, etc.
    Ej: 'Sub Categoría' -> 'sub_categoria'
    """
    s = (s or "").strip()
    s = unicodedata.normalize("NFKD", s)
    s = "".join(ch for ch in s if not unicodedata.combining(ch))
    s = s.lower().replace(" ", "_")
    s = s.replace("__", "_")
    return s


def _clean_str(v) -> str | None:
    if v is None:
        return None
    # pandas NaN
    try:
        if pd.isna(v):
            return None
    except Exception:
        pass

    s = str(v).strip()
    if not s or s in {"-", "—", "N/A", "NA", "nan"}:
        return None
    return s


def _safe_trunc(s: str | None, max_len: int) -> str | None:
    if s is None:
        return None
    s = s.strip()
    if len(s) <= max_len:
        return s
    return s[: max_len - 1].rstrip()


def _find_model_by_name(model_name: str):
    """
    Busca un modelo por nombre de clase (sin importar app_label).
    Evita que tengas que hardcodear imports.
    """
    target = model_name.lower()
    for m in apps.get_models():
        if m.__name__.lower() == target:
            return m
    raise LookupError(f"No se encontró el modelo '{model_name}' en INSTALLED_APPS.")


def _infer_text_field(model) -> str:
    """
    Intenta encontrar un campo de texto razonable (nombre/name/descripcion/titulo).
    """
    preferred = ("nombre", "name", "titulo", "title", "descripcion", "description")
    fields = {f.name: f for f in model._meta.get_fields() if hasattr(f, "attname")}
    for k in preferred:
        f = fields.get(k)
        if f and isinstance(f, (CharField, TextField)):
            return k
    # fallback: primer CharField/TextField editable
    for f in fields.values():
        if isinstance(f, (CharField, TextField)) and getattr(f, "editable", True):
            return f.name
    raise LookupError(
        f"No pude inferir un campo de texto para {model.__name__}. "
        f"Agrega/usa un campo tipo 'nombre' o ajusta _infer_text_field()."
    )


def _generate_unique_codigo(model, base_value: str) -> str:
    """
    Genera un codigo (unique) a partir de un nombre.
    Ej: 'Santa Cruz' -> 'SANTA_CRUZ', si existe -> 'SANTA_CRUZ_2', etc.
    """
    f = model._meta.get_field("codigo")
    max_len = getattr(f, "max_length", 50) or 50

    base = slugify(base_value).replace("-", "_").upper()
    if not base:
        base = "REG"

    base = base[:max_len]
    candidate = base
    i = 2
    while model.objects.filter(codigo=candidate).exists():
        suffix = f"_{i}"
        candidate = (base[: max_len - len(suffix)] + suffix)
        i += 1
    return candidate


def _get_or_create_text(model, value: str | None):
    """
    Crea/obtiene registros para catálogos (UbicacionTecnica, Regiones, Area, Responsables)
    resolviendo:
      - activo NOT NULL (default True si existe)
      - codigo UNIQUE (autogenerado si no viene)
      - evita '' duplicado para codigo
      - búsqueda case-insensitive por el campo textual
    """
    value = _clean_str(value)
    if not value:
        return None

    field = _infer_text_field(model)

    # Si ya existe por nombre (case-insensitive), devolverlo y evitar crear duplicados
    existing = model.objects.filter(**{f"{field}__iexact": value}).first()
    if existing:
        return existing

    # Defaults automáticos para campos típicamente requeridos
    defaults: dict[str, object] = {}

    # activo / is_active / active -> True si es NOT NULL
    for fname in ("activo", "is_active", "active"):
        try:
            f = model._meta.get_field(fname)
        except Exception:
            continue
        if isinstance(f, BooleanField) and not getattr(f, "null", False):
            defaults[fname] = True

    # codigo unique -> generar uno (si el modelo lo tiene)
    try:
        codigo_field = model._meta.get_field("codigo")
        if getattr(codigo_field, "unique", False):
            defaults["codigo"] = _generate_unique_codigo(model, value)
    except Exception:
        pass

    # Crear con manejo de colisiones de código por savepoint/IntegrityError
    try:
        return model.objects.create(**{field: value}, **defaults)
    except IntegrityError:
        # En carrera/colisión, reintentar regenerando codigo si aplica
        if "codigo" in defaults:
            defaults["codigo"] = _generate_unique_codigo(model, value)
            return model.objects.create(**{field: value}, **defaults)
        raise


class Command(BaseCommand):
    help = "Importa inventario técnica desde Excel hacia EquipoTecnica (Django ORM)."

    def add_arguments(self, parser):
        parser.add_argument("xlsx_path", type=str, help="Ruta del archivo .xlsx")
        parser.add_argument("--sheet", type=str, default="Sheet 1",
                            help="Nombre de hoja o índice (default: 'Sheet 1')")
        parser.add_argument("--dry-run", action="store_true",
                            help="Simula la importación (NO guarda en BD)")
        parser.add_argument("--limit", type=int, default=0,
                            help="Limita filas a procesar (0 = sin límite)")
        parser.add_argument("--only-create", action="store_true",
                            help="Solo crea si no existe; no actualiza existentes")
        parser.add_argument("--key", type=str, default="codigo",
                            help="Campo llave para matching (default: codigo). Usar: codigo o serie, etc.")

    def handle(self, *args, **opts):
        xlsx_path = opts["xlsx_path"]
        sheet = opts["sheet"]
        dry_run = bool(opts["dry_run"])
        limit = int(opts["limit"] or 0)
        only_create = bool(opts["only_create"])
        key_field = (opts["key"] or "codigo").strip()

        # Modelos (por nombre, sin imports rígidos)
        EquipoTecnica = _find_model_by_name("EquipoTecnica")
        UbicacionTecnica = _find_model_by_name("UbicacionTecnica")
        Regiones = _find_model_by_name("Regiones")
        Area = _find_model_by_name("Area")
        Responsables = _find_model_by_name("Responsables")

        # Leer Excel
        df = pd.read_excel(xlsx_path, sheet_name=sheet, dtype=str, engine="openpyxl")
        df.columns = [_norm_col(c) for c in df.columns]

        # Esperadas (según tu Excel)
        if "ubicacion" not in df.columns:
            raise ValueError("No existe la columna 'Ubicación' en el Excel (normalizada como 'ubicacion').")
        if "codigo" not in df.columns:
            raise ValueError("No existe la columna 'Código' en el Excel (normalizada como 'codigo').")

        # Forward fill para ubicacion (por celdas combinadas)
        df["ubicacion"] = df["ubicacion"].ffill()

        if limit > 0:
            df = df.head(limit)

        # Preparar existencia de campo precio si algún día existe
        equipo_field_names = {f.name for f in EquipoTecnica._meta.get_fields() if hasattr(f, "name")}
        has_precio = any(n in equipo_field_names for n in ("precio", "precio_bs"))

        created_count = 0
        updated_count = 0
        skipped_count = 0
        errors = 0

        @transaction.atomic
        def _run():
            nonlocal created_count, updated_count, skipped_count, errors

            for idx, row in df.iterrows():
                try:
                    # Savepoint por fila: si una fila falla, no rompe toda la transacción
                    with transaction.atomic():
                        ubicacion_txt = _clean_str(row.get("ubicacion"))
                        codigo = _clean_str(row.get("codigo"))

                        if not codigo:
                            skipped_count += 1
                            continue

                        categoria = _clean_str(row.get("categoria"))
                        sub_categoria = _clean_str(row.get("sub_categoria"))
                        ciudad = _clean_str(row.get("ciudad"))
                        area_txt = _clean_str(row.get("area"))
                        descripcion = _clean_str(row.get("descripcion"))
                        estado = _clean_str(row.get("estado"))
                        marca = _clean_str(row.get("marca"))
                        modelo = _clean_str(row.get("modelo"))
                        serie = _clean_str(row.get("serie"))
                        responsable_txt = _clean_str(row.get("responsable"))

                        # FKs (catálogos)
                        ubicacion_obj = _get_or_create_text(UbicacionTecnica, ubicacion_txt)
                        region_obj = _get_or_create_text(Regiones, ciudad)
                        area_obj = _get_or_create_text(Area, area_txt)
                        responsable_obj = _get_or_create_text(Responsables, responsable_txt)

                        # nombre: tu modelo lo exige (max_length=150). En el Excel no hay "nombre".
                        # Solución: usar "Categoria - SubCategoria" como nombre corto.
                        if categoria and sub_categoria:
                            nombre = f"{categoria} - {sub_categoria}"
                        elif categoria:
                            nombre = categoria
                        elif sub_categoria:
                            nombre = sub_categoria
                        else:
                            nombre = codigo

                        nombre = _safe_trunc(nombre, 150)

                        defaults = {
                            "nombre": nombre,
                            "ubicacion": ubicacion_obj,  # requerido
                            "marca": marca,
                            "modelo": modelo,
                            "serie": serie,
                            "codigo": codigo,
                            "categoria": categoria,
                            "sub_categoria": sub_categoria,
                            "region": region_obj,
                            "area": area_obj,
                            "descripcion": descripcion,
                            "estado_equipo": estado,
                            "responsable": responsable_obj,
                        }

                        # Si en tu modelo en el futuro agregas precio, lo setea automáticamente
                        if has_precio:
                            precio_raw = _clean_str(row.get("precio_bs"))
                            if precio_raw:
                                try:
                                    precio_val = Decimal(precio_raw.replace(",", "").strip())
                                except (InvalidOperation, AttributeError):
                                    precio_val = None
                                if precio_val is not None:
                                    if "precio_bs" in equipo_field_names:
                                        defaults["precio_bs"] = precio_val
                                    else:
                                        defaults["precio"] = precio_val

                        # Matching por llave
                        if key_field not in defaults and key_field != "codigo":
                            if key_field == "serie":
                                lookup = {"serie": serie}
                            else:
                                lookup = {key_field: _clean_str(row.get(key_field))}
                        else:
                            lookup = {key_field: codigo} if key_field == "codigo" else {key_field: defaults.get(key_field)}

                        # Si llave es nula, fallback a codigo
                        if not list(lookup.values())[0]:
                            lookup = {"codigo": codigo}

                        if only_create:
                            obj = EquipoTecnica.objects.filter(**lookup).first()
                            if obj:
                                skipped_count += 1
                                continue
                            EquipoTecnica.objects.create(**defaults)
                            created_count += 1
                        else:
                            obj = EquipoTecnica.objects.filter(**lookup).first()
                            if obj:
                                for k, v in defaults.items():
                                    setattr(obj, k, v)
                                obj.save()
                                updated_count += 1
                            else:
                                EquipoTecnica.objects.create(**defaults)
                                created_count += 1

                except Exception as e:
                    errors += 1
                    self.stderr.write(f"[Fila {idx}] ERROR: {e}")

            if dry_run:
                # Forzar rollback
                raise RuntimeError("DRY_RUN_ROLLBACK")

        try:
            _run()
        except RuntimeError as e:
            if str(e) != "DRY_RUN_ROLLBACK":
                raise

        self.stdout.write(
            self.style.SUCCESS(
                f"Importación finalizada. creados={created_count}, actualizados={updated_count}, "
                f"omitidos={skipped_count}, errores={errors}, dry_run={dry_run}"
            )
        )
