"""
Importar movimientos de Toneres/Tintas desde un Excel.

Uso:
    python manage.py importar_movimientos /ruta/al/archivo.xlsx

El archivo debe tener dos hojas:
  - "Entradas": Fecha | N_Doc | Proveedor | Código | Categoría | Producto | Und | Comentario | Cantidad
  - "Salidas":  Fecha | N_Doc | Clientes  | Código | Categoría | Producto | Comentario | Cantidad

El comando:
  1. Crea proveedores y productos (TonerTinta) que no existan.
  2. Las áreas se mapean a áreas existentes en la DB mediante un diccionario de traducción.
     NO se crean áreas nuevas; si el nombre no está en el mapa, se registra una advertencia.
  3. Registra cada fila como un MovimientoToner (Compra o Consumo).
  4. El stock se actualiza automáticamente gracias al .save() del modelo.
"""

import os
from datetime import datetime, date

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from impresoras.models import ProveedorImp, TonerTinta, MovimientoToner
from core.models import Area


# ── Mapa: nombre en Excel  →  ID de área en la DB ───────────────────────────
# Claves en MAYÚSCULAS para comparación case-insensitive.
AREA_MAP = {
    "LAPAZ - DIGITAL-TECNICA-OPERACIONES":   19,   # GERENCIA TECNICA
    "LA PAZ - DIGITAL-TECNICA-OPERACIONES":  19,   # GERENCIA TECNICA (variante con espacio)
    "LA PAZ - CONTABILIDAD":                 54,   # CONTABILIDAD
    "LA PAZ - ADMINISTRACION COMERCIAL":     24,   # GERENCIA COMERCIAL
    "LA PAZ - COMERCIAL":                    56,   # COMERCIAL
    "LA PAZ - RECURSOS HUMANOS":             55,   # RECURSOS HUMANOS
    "LA PAZ - 5TO PISO":                     29,   # PROGRAMACION
    "LA PAZ - CONTABILIDAD MARIA CHURA":     54,   # CONTABILIDAD
    "LA PAZ - JUAN GUILLERMO PUÑA":          18,   # GERENCIA NACIONAL ADMINISTRATIVA
    "LA PAZ - EDWIN VERA":                   23,   # SISTEMAS
    "LA PAZ - JUAN FERNANDO TELLERIA":       24,   # GERENCIA COMERCIAL
    "LA PAZ - MAURICIO GUTIERREZ":           26,   # GERENCIA GENERAL
    "LA PAZ - JUAN CARLOS BARRERO":          19,   # GERENCIA TECNICA
    "LA PAZ - FOTOCOPIADORA MARCO":          55,   # RECURSOS HUMANOS
    "LA PAZ - SECRETARIA DE GERENCIA":       18,   # GERENCIA NACIONAL ADMINISTRATIVA
    "LA PAZ - PRENSA ACTUAL":                21,   # PRENSA
}


class Command(BaseCommand):
    help = "Importa movimientos de toneres/tintas desde un Excel con hojas 'Entradas' y 'Salidas'."

    def add_arguments(self, parser):
        parser.add_argument("archivo", type=str, help="Ruta al archivo .xlsx / .xlsm")
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Simula la importación sin guardar nada en la DB.",
        )

    def handle(self, *args, **options):
        ruta = options["archivo"]
        dry_run = options["dry_run"]

        if not os.path.isfile(ruta):
            raise CommandError(f"No se encontró el archivo: {ruta}")

        try:
            import openpyxl
        except ImportError:
            raise CommandError("Instala openpyxl: pip install openpyxl")

        wb = openpyxl.load_workbook(ruta, read_only=True, data_only=True)

        hojas = wb.sheetnames
        self.stdout.write(f"📂 Hojas encontradas: {hojas}")

        # ── Cachés para evitar consultas repetidas ───────────────────
        cache_proveedores = {}
        cache_toners = {}
        cache_areas = {}          # clave: ID de área en DB
        areas_no_mapeadas = set() # para reportar al final

        # ── Pre-cargar todas las áreas usadas por el mapa ────────────
        ids_necesarios = set(AREA_MAP.values())
        for area in Area.objects.filter(id_area__in=ids_necesarios):
            cache_areas[area.id_area] = area
        self.stdout.write(f"   Áreas pre-cargadas desde DB: {len(cache_areas)}")

        # ── Helpers ──────────────────────────────────────────────────

        def get_or_create_proveedor(nombre):
            nombre = (nombre or "").strip()
            if not nombre:
                return None
            key = nombre.upper()
            if key not in cache_proveedores:
                obj, created = ProveedorImp.objects.get_or_create(
                    nombre__iexact=nombre,
                    defaults={"nombre": nombre},
                )
                cache_proveedores[key] = obj
                if created:
                    self.stdout.write(f"  ✚ Proveedor CREADO: {nombre}")
            return cache_proveedores[key]

        def get_or_create_toner(codigo, categoria, nombre_pro):
            codigo = (codigo or "").strip()
            categoria = (categoria or "").strip().upper()
            nombre_pro = (nombre_pro or "").strip()
            if not codigo:
                return None

            # Normalizar categoría
            if categoria in ("TONER", "TÓNER"):
                categoria = "Toner"
            elif categoria in ("TINTA",):
                categoria = "Tinta"
            else:
                categoria = "Toner"  # default

            key = codigo.upper()
            if key not in cache_toners:
                obj, created = TonerTinta.objects.get_or_create(
                    codigo__iexact=codigo,
                    defaults={
                        "codigo": codigo,
                        "categoria": categoria,
                        "nombre_pro": nombre_pro or codigo,
                        "cantidad": 0,
                    },
                )
                cache_toners[key] = obj
                if created:
                    self.stdout.write(
                        f"  ✚ Toner/Tinta CREADO: [{categoria}] {nombre_pro} ({codigo})"
                    )
            return cache_toners[key]

        def get_area(nombre_excel):
            """
            Resuelve el nombre del Excel a un objeto Area existente usando AREA_MAP.
            No crea áreas nuevas. Devuelve None y registra advertencia si no está mapeado.
            """
            nombre_excel = (nombre_excel or "").strip()
            if not nombre_excel:
                return None

            area_id = AREA_MAP.get(nombre_excel.upper())
            if area_id is None:
                if nombre_excel.upper() not in areas_no_mapeadas:
                    self.stderr.write(
                        f"   ⚠ Área sin mapeo: '{nombre_excel}' — se usará NULL."
                    )
                    areas_no_mapeadas.add(nombre_excel.upper())
                return None

            area = cache_areas.get(area_id)
            if area is None:
                # Por si el ID no existe en la DB (improbable pero seguro)
                self.stderr.write(
                    f"   ⚠ Área ID {area_id} no encontrada en DB para '{nombre_excel}'."
                )
            return area

        def parse_fecha(val):
            if isinstance(val, (datetime, date)):
                return val if isinstance(val, date) else val.date()
            if isinstance(val, str):
                val = val.strip()
                for fmt in ("%d/%m/%Y", "%Y-%m-%d", "%m/%d/%Y", "%d-%m-%Y"):
                    try:
                        return datetime.strptime(val, fmt).date()
                    except ValueError:
                        continue
            return None

        def parse_int(val):
            if val is None:
                return 0
            try:
                return int(float(val))
            except (ValueError, TypeError):
                return 0

        # ── Procesar ENTRADAS ────────────────────────────────────────
        entradas_ok = 0
        entradas_err = 0
        if "Entradas" in hojas:
            ws = wb["Entradas"]
            self.stdout.write(self.style.SUCCESS("\n📥 Procesando hoja 'Entradas'..."))
            rows = list(ws.iter_rows(min_row=2, values_only=True))
            self.stdout.write(f"   {len(rows)} filas encontradas")

            for i, row in enumerate(rows, start=2):
                if not row or len(row) < 10:
                    continue
                try:
                    # None | Fecha | N_Doc | Proveedor | Código | Categoría | Producto | Und | Comentario | Cantidad
                    fecha_val  = row[1]
                    n_doc      = row[2]
                    prov_nombre= row[3]
                    codigo     = row[4]
                    categoria  = row[5]
                    producto   = row[6]
                    und        = row[7]
                    comentario = row[8]
                    cantidad   = row[9]

                    if fecha_val is None and codigo is None:
                        continue  # fila vacía

                    fecha = parse_fecha(fecha_val)
                    if not fecha:
                        self.stderr.write(
                            f"   ⚠ Fila {i}: fecha inválida '{fecha_val}', saltada."
                        )
                        entradas_err += 1
                        continue

                    cant = parse_int(cantidad)
                    if cant <= 0:
                        self.stderr.write(
                            f"   ⚠ Fila {i}: cantidad inválida '{cantidad}', saltada."
                        )
                        entradas_err += 1
                        continue

                    toner = get_or_create_toner(codigo, categoria, producto)
                    if not toner:
                        self.stderr.write(f"   ⚠ Fila {i}: código vacío, saltada.")
                        entradas_err += 1
                        continue

                    proveedor = get_or_create_proveedor(prov_nombre)

                    if not dry_run:
                        MovimientoToner.objects.create(
                            fecha=fecha,
                            n_doc=str(n_doc or "").strip() or None,
                            tipo="Compra",
                            toner_tinta=toner,
                            cantidad=cant,
                            unidad=(str(und or "").strip() or "Und"),
                            comentario=(str(comentario or "").strip() or None),
                            proveedor=proveedor,
                        )
                    entradas_ok += 1

                except Exception as e:
                    self.stderr.write(f"   ✗ Fila {i}: {e}")
                    entradas_err += 1

            self.stdout.write(
                self.style.SUCCESS(
                    f"   ✔ Entradas: {entradas_ok} importadas, {entradas_err} errores"
                )
            )
        else:
            self.stdout.write(self.style.WARNING("⚠ No se encontró la hoja 'Entradas'."))

        # ── Procesar SALIDAS ─────────────────────────────────────────
        salidas_ok = 0
        salidas_err = 0
        if "Salidas" in hojas:
            ws = wb["Salidas"]
            self.stdout.write(self.style.SUCCESS("\n📤 Procesando hoja 'Salidas'..."))
            rows = list(ws.iter_rows(min_row=2, values_only=True))
            self.stdout.write(f"   {len(rows)} filas encontradas")

            for i, row in enumerate(rows, start=2):
                if not row or len(row) < 9:
                    continue
                try:
                    # None | Fecha | N_Doc | Clientes | Código | Categoría | Producto | Comentario | Cantidad
                    fecha_val  = row[1]
                    n_doc      = row[2]
                    cliente    = row[3]
                    codigo     = row[4]
                    categoria  = row[5]
                    producto   = row[6]
                    comentario = row[7]
                    cantidad   = row[8]

                    if fecha_val is None and codigo is None:
                        continue  # fila vacía

                    fecha = parse_fecha(fecha_val)
                    if not fecha:
                        self.stderr.write(
                            f"   ⚠ Fila {i}: fecha inválida '{fecha_val}', saltada."
                        )
                        salidas_err += 1
                        continue

                    cant = parse_int(cantidad)
                    if cant <= 0:
                        self.stderr.write(
                            f"   ⚠ Fila {i}: cantidad inválida '{cantidad}', saltada."
                        )
                        salidas_err += 1
                        continue

                    toner = get_or_create_toner(codigo, categoria, producto)
                    if not toner:
                        self.stderr.write(f"   ⚠ Fila {i}: código vacío, saltada.")
                        salidas_err += 1
                        continue

                    area = get_area(cliente)

                    if not dry_run:
                        MovimientoToner.objects.create(
                            fecha=fecha,
                            n_doc=str(n_doc or "").strip() or None,
                            tipo="Consumo",
                            toner_tinta=toner,
                            cantidad=cant,
                            unidad="Und",
                            comentario=(str(comentario or "").strip() or None),
                            area=area,
                        )
                    salidas_ok += 1

                except Exception as e:
                    self.stderr.write(f"   ✗ Fila {i}: {e}")
                    salidas_err += 1

            self.stdout.write(
                self.style.SUCCESS(
                    f"   ✔ Salidas: {salidas_ok} importadas, {salidas_err} errores"
                )
            )
        else:
            self.stdout.write(self.style.WARNING("⚠ No se encontró la hoja 'Salidas'."))

        wb.close()

        # ── Resumen ──────────────────────────────────────────────────
        self.stdout.write("\n" + "═" * 50)
        modo = "🧪 SIMULACIÓN (--dry-run)" if dry_run else "✅ IMPORTACIÓN REAL"
        self.stdout.write(self.style.SUCCESS(f"{modo}"))
        self.stdout.write(f"  Entradas:  {entradas_ok} OK / {entradas_err} errores")
        self.stdout.write(f"  Salidas:   {salidas_ok} OK / {salidas_err} errores")
        self.stdout.write(f"  Proveedores en caché: {len(cache_proveedores)}")
        self.stdout.write(f"  Toneres en caché:     {len(cache_toners)}")
        self.stdout.write(f"  Áreas resueltas:      {len(cache_areas)}")
        if areas_no_mapeadas:
            self.stdout.write(
                self.style.WARNING(
                    f"  ⚠ Áreas sin mapeo ({len(areas_no_mapeadas)}): "
                    + ", ".join(sorted(areas_no_mapeadas))
                )
            )
        self.stdout.write("═" * 50)