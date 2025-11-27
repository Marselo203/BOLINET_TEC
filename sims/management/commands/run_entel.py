#sims/management/commands/run_entel.py
from django.core.management.base import BaseCommand
from sims.scraperENTEL import run_scraper
from dotenv import load_dotenv, find_dotenv

load_dotenv(find_dotenv())

class Command(BaseCommand):
    help = "Ejecuta el scraper de ENTEL (UI por defecto)."

    def add_arguments(self, parser):
        parser.add_argument("--url", default=None)
        g = parser.add_mutually_exclusive_group()
        g.add_argument("--headless", dest="headless", action="store_true", help="Ejecutar sin UI")
        g.add_argument("--ui",       dest="headless", action="store_false", help="Mostrar Chrome")
        parser.set_defaults(headless=False)  # ⟵ visible por defecto

    def handle(self, *args, **opts):
        job_id = "scheduler-entel"
        title = run_scraper(url=opts["url"], headless=opts["headless"], job_id=job_id)
        self.stdout.write(self.style.SUCCESS(str(title)))
