#sims/management/commands/run_tigo.py
from django.core.management.base import BaseCommand
from sims.scraperTIGO import run_tigo
from dotenv import load_dotenv, find_dotenv

load_dotenv(find_dotenv())  # por si usas .env

class Command(BaseCommand):
    help = "Ejecuta el scraper de TIGO (headless por defecto, usa --visual para modo visual con Xvfb)."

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
        job_id = "scheduler-tigo"
        visual_mode = opts.get("visual_mode", False)
        headless = opts.get("headless", True)
        
        if visual_mode:
            self.stdout.write(self.style.WARNING("Visual mode enabled - screenshots will be sent to frontend"))
        
        r = run_tigo(job_id=job_id, headless=headless, visual_mode=visual_mode)
        self.stdout.write(self.style.SUCCESS(str(r)))

