#sims/management/commands/run_tigo.py
from django.core.management.base import BaseCommand
from sims.scraperTIGO import run_tigo
from dotenv import load_dotenv, find_dotenv

load_dotenv(find_dotenv())  # por si usas .env

class Command(BaseCommand):
    help = "Ejecuta el scraper de TIGO (UI por defecto)."

    def add_arguments(self, parser):
        g = parser.add_mutually_exclusive_group()
        g.add_argument("--headless", dest="headless", action="store_true", help="Ejecutar sin UI")
        g.add_argument("--ui",       dest="headless", action="store_false", help="Mostrar Chrome")
        parser.set_defaults(headless=False)  # ⟵ visible por defecto

    def handle(self, *args, **opts):
        job_id = "scheduler-tigo"
        r = run_tigo(job_id=job_id, headless=opts["headless"])
        self.stdout.write(self.style.SUCCESS(str(r)))
