from django.apps import AppConfig
from django.db.models.signals import post_migrate
from django.core.management import call_command

class SimsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "sims"
