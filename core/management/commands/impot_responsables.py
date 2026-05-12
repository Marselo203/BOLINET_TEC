import csv
from django.core.management.base import BaseCommand
from django.db import transaction
from core.models import Responsables, Regiones

class Command(BaseCommand):
    help = 'Importa responsables desde CSV usando nombre+apellido como clave'

    def add_arguments(self, parser):
        parser.add_argument('csv_path', type=str, help='Ruta al archivo CSV')
        parser.add_argument('--dry-run', action='store_true', help='Solo muestra lo que se haría')

    def split_nombre_apellido(self, full_name):
        parts = full_name.strip().split()
        if not parts:
            return '', ''
        if len(parts) == 1:
            return parts[0], ''
        if len(parts) == 2:
            return parts[0], parts[1]
        # >=3 palabras: primeras dos = apellido, resto = nombre
        apellido = ' '.join(parts[:2])
        nombre = ' '.join(parts[2:])
        return apellido, nombre

    def get_region(self, ciudad):
        if not ciudad:
            return None
        ciudad_clean = ciudad.strip().upper()
        abbr_map = {
            'CB': 'COCHABAMBA', 'LP': 'LA PAZ', 'SC': 'SANTA CRUZ',
            'OR': 'ORURO', 'PT': 'POTOSI', 'TJ': 'TARIJA',
            'CH': 'CHUQUISACA', 'BE': 'BENI', 'PN': 'PANDO',
        }
        if ciudad_clean in abbr_map:
            nombre_buscar = abbr_map[ciudad_clean]
        else:
            nombre_buscar = ciudad_clean
        try:
            return Regiones.objects.get(nombre__iexact=nombre_buscar)
        except Regiones.DoesNotExist:
            try:
                return Regiones.objects.get(codigo__iexact=nombre_buscar)
            except Regiones.DoesNotExist:
                self.stdout.write(self.style.WARNING(f'No se encontró región para ciudad: {ciudad}'))
                return None

    def normalize(self, text):
        """Elimina espacios extra y pasa a minúsculas para comparación."""
        return ' '.join(text.strip().split()).lower() if text else ''

    @transaction.atomic
    def handle(self, *args, **options):
        csv_path = options['csv_path']
        dry_run = options['dry_run']

        with open(csv_path, newline='', encoding='utf-8') as f:
            reader = csv.DictReader(f)
            total = 0
            creados = 0
            actualizados = 0
            errores = 0

            for row in reader:
                total += 1
                full_name = row.get('APELLIDOS Y NOMBRES', '').strip()
                if not full_name:
                    self.stdout.write(self.style.WARNING(f'Fila {total}: nombre vacío, se omite'))
                    errores += 1
                    continue

                # Separar apellido y nombre según regla definida
                apellido_raw, nombre_raw = self.split_nombre_apellido(full_name)
                if not apellido_raw and not nombre_raw:
                    self.stdout.write(self.style.WARNING(f'Fila {total}: no se pudo extraer nombre/apellido, se omite'))
                    errores += 1
                    continue

                # Normalizar para comparación (case-insensitive, espacios normalizados)
                nombre_norm = self.normalize(nombre_raw)
                apellido_norm = self.normalize(apellido_raw)

                # Buscar por nombre y apellido normalizados
                try:
                    existente = Responsables.objects.get(
                        nombre__iexact=nombre_raw,
                        apellido__iexact=apellido_raw
                    )
                    actualizado = True
                except Responsables.DoesNotExist:
                    existente = None
                    actualizado = False

                # Datos de la fila
                cedula = row.get('CEDULA DE IDENTIDAD', '').strip() or None
                ciudad = row.get('CIUDAD', '').strip()
                region = self.get_region(ciudad)
                cargo = row.get('CARGO', '').strip() or None
                area = row.get('AREA', '').strip() or None

                if dry_run:
                    accion = "ACTUALIZAR" if actualizado else "CREAR"
                    self.stdout.write(f'[DRY RUN] {accion}: {nombre_raw} {apellido_raw} | Cédula: {cedula} | Cargo: {cargo} | Área: {area} | Región: {region}')
                    if actualizado:
                        actualizados += 1
                    else:
                        creados += 1
                    continue

                # Ejecutar creación o actualización
                if actualizado:
                    # Actualizar todos los campos (excepto nombre/apellido que son la clave)
                    existente.cedula = cedula
                    existente.region = region
                    existente.cargo = cargo
                    existente.area = area
                    existente.save()
                    self.stdout.write(self.style.SUCCESS(f'Actualizado: {nombre_raw} {apellido_raw}'))
                    actualizados += 1
                else:
                    Responsables.objects.create(
                        nombre=nombre_raw,
                        apellido=apellido_raw,
                        cedula=cedula,
                        region=region,
                        cargo=cargo,
                        area=area,
                    )
                    self.stdout.write(self.style.SUCCESS(f'Creado: {nombre_raw} {apellido_raw}'))
                    creados += 1

        self.stdout.write(self.style.SUCCESS(
            f'Proceso completado. Filas leídas: {total}, Creados: {creados}, Actualizados: {actualizados}, Errores: {errores}'
        ))