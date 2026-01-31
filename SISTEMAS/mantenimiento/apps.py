from django.apps import AppConfig
from django.db.models.signals import post_migrate
from django.core.management import call_command

class MantenimientoConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "mantenimiento"

    def ready(self):
        post_migrate.connect(self.run_migrations)

    def run_migrations(self, sender, **kwargs):
        call_command('migrate', verbosity=0, interactive=False)
