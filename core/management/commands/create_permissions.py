# core/management/commands/create_permissions.py
"""
Django management command to manually create permissions for all models.

Usage:
    .venv/bin/python manage.py create_permissions
"""
from django.core.management.base import BaseCommand
from django.contrib.auth.management import create_permissions
from django.apps import apps


class Command(BaseCommand):
    help = 'Crea manualmente los permisos para todos los modelos'

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS('=== Creando Permisos para Todos los Modelos ===\n'))
        
        for app_config in apps.get_app_configs():
            self.stdout.write(f'Procesando app: {app_config.label}')
            create_permissions(app_config, verbosity=2)
        
        from django.contrib.auth.models import Permission
        total = Permission.objects.count()
        
        self.stdout.write(self.style.SUCCESS(f'\n✓ Permisos creados exitosamente!'))
        self.stdout.write(f'Total de permisos en la base de datos: {total}\n')
