import os
import time
import logging
from django.core.management.base import BaseCommand
from django.utils import timezone
from django.db import close_old_connections, reset_queries

from selenium import webdriver
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.firefox.service import Service

from Monitores.models import StreamStatus
from Monitores.rtmp_service import (
    monitor_web_audio,
    send_telegram_message,
    format_alert,
    format_recovery,
    start_playback_with_retries,
    reload_and_retry_playback,
    check_live_indicator,
)

logger = logging.getLogger(__name__)

def setup_firefox_driver():
    opts = Options()
    opts.add_argument("--headless")
    
    candidatos = [
        "/snap/firefox/current/usr/lib/firefox/firefox",
        "/usr/lib/firefox/firefox",
    ]
    for p in candidatos:
        if os.path.isfile(p) and os.access(p, os.X_OK):
            opts.binary_location = p
            break
    
    gecko_path = "/snap/bin/geckodriver"
    
    local_tmp = os.path.join(os.path.expanduser("~"), 'scraper_tmp')
    os.makedirs(local_tmp, exist_ok=True)
    
    env = os.environ.copy()
    env["TMPDIR"] = local_tmp
    env["HOME"] = os.environ.get("HOME", "/tmp")
    env["MOZ_HEADLESS"] = "1"
    env.pop("DISPLAY", None)
    
    service = Service(executable_path=gecko_path, env=env)
    driver = webdriver.Firefox(service=service, options=opts)
    
    # Removido uBlock porque bloquea los scripts del reproductor (cdn.getadjacent.com)
    return driver

class Command(BaseCommand):
    help = "Monitorea un RTMP (Web Selenium) y guarda estado en BD + alerta por Telegram."

    def handle(self, *args, **options):
        if os.environ.get("MONITOR_ENABLED", "1") != "1":
            self.stdout.write(self.style.WARNING("MONITOR_ENABLED=0 → Monitor desactivado."))
            return

        interval = float(os.environ.get("MONITOR_INTERVAL", "5"))

        stream_name = "stream_principal_rqp"
        rtmp_url = os.environ.get("RTMP_STREAM_PRINCIPAL", "https://www.rqp.com.bo/en-vivo/")

        status_obj, _ = StreamStatus.objects.get_or_create(
            name=stream_name,
            defaults={"rtmp_url": rtmp_url}
        )
        if status_obj.rtmp_url != rtmp_url:
            status_obj.rtmp_url = rtmp_url
            status_obj.save(update_fields=["rtmp_url"])

        self.stdout.write(self.style.SUCCESS(f"🚀 Monitor Web iniciado cada {interval}s para: {rtmp_url}"))

        # ---- Inicializar navegador ----
        driver = None
        try:
            driver = setup_firefox_driver()
            driver.set_page_load_timeout(60)
            time.sleep(5)  # Esperar que uBlock se inicialice antes de navegar
            driver.get(rtmp_url)
            logger.info("🌐 Página cargada, esperando inicialización del reproductor...")
            time.sleep(20)
        except Exception as e:
            logger.error(f"💥 Fallo al inicializar Selenium: {e}")
            return

        # ---- Iniciar reproducción con reintentos (3 intentos de play) ----
        play_ok, play_msg = start_playback_with_retries(driver, max_retries=3)
        if play_ok:
            logger.info("✅ Reproducción inicial OK: %s", play_msg)
            # Verificar indicador de En Vivo
            if check_live_indicator(driver):
                logger.info("🔴 Indicador 'En Vivo' detectado")
            else:
                logger.warning("⚠️ No se detectó indicador 'En Vivo' (puede estar oculto)")
        else:
            logger.error("❌ No se pudo iniciar reproducción: %s", play_msg)
            # Intentar recarga completa antes de rendirse
            reload_ok, reload_msg = reload_and_retry_playback(driver, rtmp_url, max_reloads=2)
            if not reload_ok:
                logger.error("💥 Imposible iniciar stream tras recargas: %s", reload_msg)

        last_time_dict = {"val": None}
        consecutive_failures = 0

        while True:
            close_old_connections() 
            reset_queries()         

            try:
                is_healthy, message, state = monitor_web_audio(
                    stream_name, 
                    rtmp_url, 
                    cache_key=f"rtmp_monitor:{stream_name}",
                    driver=driver,
                    last_time_dict=last_time_dict
                )

                status_obj.total_checks += 1
                status_obj.last_check = timezone.now()
                status_obj.is_healthy = is_healthy 
                status_obj.last_message = message
                
                if is_healthy:
                    status_obj.successful_checks += 1
                    status_obj.consecutive_failures = 0
                    consecutive_failures = 0
                else:
                    status_obj.consecutive_failures += 1
                    consecutive_failures += 1
                    logger.warning("❌ Stream INACTIVO - %s", message)

                    # Tras 3 fallos consecutivos: recargar página + reintentar play (max 2 recargas)
                    if consecutive_failures == 3:
                        logger.info("🔄 Falla sostenida (%d), recargando página y reintentando play...", consecutive_failures)
                        reload_ok, reload_msg = reload_and_retry_playback(driver, rtmp_url, max_reloads=2)
                        if reload_ok:
                            logger.info("✅ Recuperado tras recarga: %s", reload_msg)
                            consecutive_failures = 0
                            last_time_dict["val"] = None
                        else:
                            logger.error("❌ No se recuperó tras recargas: %s", reload_msg)
                            # Se deja que el sistema de cache/timer envíe la alerta de Telegram

                status_obj.save()

            except Exception as e:
                logger.exception("💥 Error en rtmp_monitor: %s", str(e))
                last_time_dict["val"] = None

            time.sleep(interval)