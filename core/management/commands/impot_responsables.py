import csv
from django.core.management.base import BaseCommand
from django.db import transaction
from core.models import Responsables, Regiones


class Command(BaseCommand):
    help = 'Importa responsables desde CSV; el nombre completo va en un solo campo "nombre".'

    def add_arguments(self, parser):
        parser.add_argument('csv_path', type=str, help='Ruta al archivo CSV')
        parser.add_argument('--dry-run', action='store_true', help='Solo muestra lo que se haría')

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
        """Elimina espacios extra."""
        return ' '.join(text.strip().split()) if text else ''

    def find_responsable(self, nombre_completo, region):
        """Coincide por nombre completo (sin distinguir mayúsculas) y región (incl. NULL)."""
        if not nombre_completo:
            return None
        qs = Responsables.objects.filter(nombre__iexact=nombre_completo)
        if region is not None:
            return qs.filter(region=region).first()
        return qs.filter(region__isnull=True).first()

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

                nombre_completo = self.normalize(full_name)
                if not nombre_completo:
                    self.stdout.write(self.style.WARNING(f'Fila {total}: nombre vacío tras normalizar, se omite'))
                    errores += 1
                    continue

                ciudad = row.get('CIUDAD', '').strip()
                region = self.get_region(ciudad)
                existente = self.find_responsable(nombre_completo, region)
                actualizado = existente is not None

                cedula = row.get('CEDULA DE IDENTIDAD', '').strip() or None
                cargo = row.get('CARGO', '').strip() or None
                area = row.get('AREA', '').strip() or None

                if dry_run:
                    accion = 'ACTUALIZAR' if actualizado else 'CREAR'
                    self.stdout.write(
                        f'[DRY RUN] {accion}: {nombre_completo} | Cédula: {cedula} | '
                        f'Cargo: {cargo} | Área: {area} | Región: {region}'
                    )
                    if actualizado:
                        actualizados += 1
                    else:
                        creados += 1
                    continue

                if actualizado:
                    existente.cedula = cedula
                    existente.region = region
                    existente.cargo = cargo
                    existente.area = area
                    existente.nombre = nombre_completo
                    existente.save()
                    self.stdout.write(self.style.SUCCESS(f'Actualizado: {nombre_completo}'))
                    actualizados += 1
                else:
                    Responsables.objects.create(
                        nombre=nombre_completo,
                        cedula=cedula,
                        region=region,
                        cargo=cargo,
                        area=area,
                    )
                    self.stdout.write(self.style.SUCCESS(f'Creado: {nombre_completo}'))
                    creados += 1

        self.stdout.write(self.style.SUCCESS(
            f'Proceso completado. Filas leídas: {total}, Creados: {creados}, '
            f'Actualizados: {actualizados}, Errores: {errores}'
        ))
