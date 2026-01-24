import os
import time
import logging
from django.core.management.base import BaseCommand
from django.utils import timezone
from Monitores.models import StreamStatus
from Monitores.rtmp_service import (
    check_rtmp_stream,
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
                is_healthy, message = check_rtmp_stream(rtmp_url)

                previous = status_obj.is_healthy

                status_obj.total_checks += 1
                status_obj.last_check = timezone.now()
                status_obj.is_healthy = is_healthy
                status_obj.last_message = message

                if is_healthy:
                    status_obj.successful_checks += 1
                    status_obj.consecutive_failures = 0
                    logger.info("✅ Stream ACTIVO - %s", message)
                else:
                    status_obj.consecutive_failures += 1
                    logger.warning("❌ Stream INACTIVO - %s", message)

                status_obj.save()

                # caída (solo primera falla)
                # Si estaba OK (previous=True) o previous=None, y ahora falla.
                # Validamos que 'previous' no fuera False (ya estaba caído)
                # O confiamos en consecutive_failures == 1 que se resetea al subir.
                if (not is_healthy and status_obj.consecutive_failures == 1):
                    if send_telegram_message(format_alert(stream_name, rtmp_url, message)):
                        status_obj.last_notification = timezone.now()
                        status_obj.save(update_fields=["last_notification"])

                # recuperación
                if (previous is False and is_healthy and status_obj.consecutive_failures == 0):
                    duration_str = ""
                    if status_obj.last_notification:
                        diff = timezone.now() - status_obj.last_notification
                        # Formato simple: "X h Y min"
                        total_seconds = int(diff.total_seconds())
                        hours = total_seconds // 3600
                        minutes = (total_seconds % 3600) // 60
                        seconds = total_seconds % 60
                        
                        parts = []
                        if hours > 0: parts.append(f"{hours}h")
                        if minutes > 0: parts.append(f"{minutes}m")
                        if seconds > 0 or not parts: parts.append(f"{seconds}s")
                        duration_str = " ".join(parts)

                    if send_telegram_message(format_recovery(stream_name, rtmp_url, duration_str)):
                        status_obj.last_notification = timezone.now()
                        status_obj.save(update_fields=["last_notification"])

            except Exception as e:
                logger.exception("💥 Error en rtmp_monitor: %s", str(e))

            time.sleep(interval)
