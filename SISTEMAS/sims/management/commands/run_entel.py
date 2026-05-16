#sims/management/commands/run_entel.py
from django.core.management.base import BaseCommand
from sims.scraperENTEL import run_scraper
from dotenv import load_dotenv, find_dotenv

load_dotenv(find_dotenv())

class Command(BaseCommand):
    help = "Ejecuta el scraper de ENTEL (headless por defecto, usa --visual para modo visual con Xvfb)."

    def add_arguments(self, parser):
        parser.add_argument("--url", default=None)
        parser.add_argument(
            "--headless", 
            dest="headless", 
            action="store_true", 
            default=True,
            help="Ejecutar en modo headless (default)"
        )
        parser.add_argument(
            "--visual", 
            dest="visual_mode", 
            action="store_true", 
            default=False,
            help="Activar modo visual con Xvfb (captura screenshots para frontend)"
        )

    def handle(self, *args, **opts):
        job_id = "scheduler-entel"
        visual_mode = opts.get("visual_mode", False)
        headless = opts.get("headless", True)
        
        # If visual mode is enabled, we want Firefox visible but in Xvfb
        if visual_mode:
            self.stdout.write(self.style.WARNING("Visual mode enabled - screenshots will be sent to frontend"))
        
        title = run_scraper(
            url=opts["url"], 
            headless=headless, 
            visual_mode=visual_mode,
            job_id=job_id
        )
        self.stdout.write(self.style.SUCCESS(str(title)))

