import os
import time
import logging
from django.core.management.base import BaseCommand
from django.utils import timezone
from Monitores.models import StreamStatus
from Monitores.rtmp_service import (
    
    monitor_rtmp_audio,
    send_telegram_message,
    format_alert,
    format_recovery,
)

logger = logging.getLogger(__name__)

class Command(BaseCommand):
    help = "Monitorea un RTMP y guarda estado en BD + alerta por Telegram."

    def handle(self, *args, **options):
        if os.environ.get("MONITOR_ENABLED", "1") != "1":
            self.stdout.write(self.style.WARNING("MONITOR_ENABLED=0 → Monitor desactivado."))
            return

        interval = float(os.environ.get("MONITOR_INTERVAL", "5"))

        stream_name = "stream_principal"
        rtmp_url = os.environ.get("RTMP_STREAM_PRINCIPAL", "")

        if not rtmp_url:
            self.stderr.write("Falta RTMP_STREAM_PRINCIPAL en .env")
            return

        status_obj, _ = StreamStatus.objects.get_or_create(
            name=stream_name,
            defaults={"rtmp_url": rtmp_url}
        )
        if status_obj.rtmp_url != rtmp_url:
            status_obj.rtmp_url = rtmp_url
            status_obj.save(update_fields=["rtmp_url"])

        self.stdout.write(self.style.SUCCESS(f"🚀 RTMP Monitor iniciado cada {interval}s para: {rtmp_url}"))

        while True:
            try:
                # Usa la nueva lógica con cache (Redis) para evitar microcortes
                # monitor_rtmp_audio maneja alertas y recuperación internamente
                is_healthy, message, state = monitor_rtmp_audio(
                    stream_name, 
                    rtmp_url, 
                    cache_key=f"rtmp_monitor:{stream_name}"
                )

                # Actualizamos BD para el dashboard (solo reflejo del estado actual)
                status_obj.total_checks += 1
                status_obj.last_check = timezone.now()
                status_obj.is_healthy = is_healthy 
                status_obj.last_message = message
                
                # Opcional: guardar estadísticas de fallas consecutivas si se quiere mantener en BD
                # aunque la lógica real ahora vive en Redis/Cache.
                if is_healthy:
                    status_obj.successful_checks += 1
                    status_obj.consecutive_failures = 0
                    logger.info("✅ Stream ACTIVO - %s", message)
                else:
                    status_obj.consecutive_failures += 1
                    logger.warning("❌ Stream INACTIVO - %s", message)

                # Actualizamos timestamps de notificación si el monitor envió algo
                # (Esto es aproximado, ya que monitor_rtmp_audio no devuelve si envió alerta,
                # pero podemos inferirlo o simplemente actualizar last_notification si cambió el estado)
                # O mejor: confiamos en que monitor_rtmp_audio mandó la alerta.
                
                status_obj.save()

            except Exception as e:
                logger.exception("💥 Error en rtmp_monitor: %s", str(e))

            time.sleep(interval)
