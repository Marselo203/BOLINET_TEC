import datetime
from django.test import TestCase
from bs4 import BeautifulSoup
from django.utils import timezone
from core.models import ConsumoStarlink
from sims.scraperAXS import extract_starlink_consumption, save_consumo_axs

class ScraperAxsTest(TestCase):
    def test_extract_consumption(self):
        # ponytail: HTML stub instead of loading file
        html = """<div class="gauge-center"><span class="consumido">68,5</span><span class="unidad">GB</span><span class="limite">de 480 GB</span></div>"""
        data = extract_starlink_consumption(html)
        self.assertEqual(data['consumo'], 68.5)
        self.assertEqual(data['unidad'], 'GB')
        self.assertEqual(data['total'], 480.0)

    def test_save_consumo_normal(self):
        # Ayer
        ConsumoStarlink.objects.create(
            fecha=timezone.now().date() - datetime.timedelta(days=1),
            hora=timezone.now().time(),
            consumo_acumulado=60.0,
            consumo_diario=5.0,
            limite=480.0
        )
        
        # Hoy
        save_consumo_axs({'consumo': 65.0, 'unidad': 'GB', 'total': 480.0})
        
        hoy = ConsumoStarlink.objects.latest('fecha')
        self.assertEqual(hoy.consumo_acumulado, 65.0)
        self.assertEqual(hoy.consumo_diario, 5.0)  # 65 - 60

    def test_save_consumo_reset(self):
        # Fin de ciclo
        ConsumoStarlink.objects.create(
            fecha=timezone.now().date() - datetime.timedelta(days=1),
            hora=timezone.now().time(),
            consumo_acumulado=400.0,
            consumo_diario=10.0,
            limite=480.0
        )
        
        # Hoy (reset a 2GB)
        save_consumo_axs({'consumo': 2.0, 'unidad': 'GB', 'total': 480.0})
        
        hoy = ConsumoStarlink.objects.latest('fecha')
        self.assertEqual(hoy.consumo_acumulado, 2.0)
        self.assertEqual(hoy.consumo_diario, 2.0)  # Reset logic
