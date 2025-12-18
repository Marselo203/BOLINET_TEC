import time
import subprocess
import logging
import requests
from datetime import datetime
from django.core.management.base import BaseCommand
from django.conf import settings
from core.models import TelegramRecipient

logger = logging.getLogger(__name__)

class Command(BaseCommand):
    help = 'Monitors an RTMP stream and notifies Telegram users on status change'

    def handle(self, *args, **options):
        # Configuration
        RTMP_URL = "rtmp://91.199.82.244/live/3035cea9-80ce-4f04-806f-a0bfb38102ea"
        STREAM_NAME = "stream_principal"
        CHECK_INTERVAL = 5
        
        system_status = {
            "is_healthy": None,
            "consecutive_failures": 0,
            "last_change": datetime.now(),
        }

        self.stdout.write(self.style.SUCCESS('🚀 Monitor de RTMP iniciado - Verificando cada 5 segundos'))
        
        while True:
            try:
                is_healthy, message = self.check_rtmp_stream(RTMP_URL)
                
                previous_status = system_status["is_healthy"]
                
                if is_healthy:
                    system_status["consecutive_failures"] = 0
                    if previous_status is False:
                         # RECOVERY
                        self.handle_recovery(RTMP_URL, STREAM_NAME, system_status["last_change"])
                        system_status["is_healthy"] = True
                        system_status["last_change"] = datetime.now()
                    elif previous_status is None:
                        system_status["is_healthy"] = True
                        
                    # logger.info(f"✅ Stream ACTIVO - {message}") 

                else:
                    system_status["consecutive_failures"] += 1
                    # Log every failure
                    logger.warning(f"❌ Stream INACTIVO - {message}")

                    if previous_status is not False and system_status["consecutive_failures"] >= 1:
                        # DOWN
                        self.handle_down(RTMP_URL, STREAM_NAME, message)
                        system_status["is_healthy"] = False
                        system_status["last_change"] = datetime.now()
            
            except Exception as e:
                logger.error(f"💥 Error en monitor loop: {str(e)}")
            
            time.sleep(CHECK_INTERVAL)

    def check_rtmp_stream(self, rtmp_url):
        """Verifica usando FFmpeg"""
        try:
            cmd = [
                'ffmpeg',
                '-i', rtmp_url,
                '-t', '0.5',
                '-f', 'null',
                '-'
            ]
            
            result = subprocess.run(
                cmd,
                capture_output=True,
                timeout=20  # Increased timeout
            )
            
            # Decode with error replacement to avoid crashes
            stderr = result.stderr.decode('utf-8', errors='replace').lower()
            
            success_indicators = [
                "input #0", "stream #0", "duration: n/a", "audio:", "video:", "press [q] to stop"
            ]
            error_indicators = [
                "cannot open connection", "i/o error", "error opening input",
                "error number -10049", "connection timed out"
            ]
            
            has_success = any(indicator in stderr for indicator in success_indicators)
            has_error = any(indicator in stderr for indicator in error_indicators)
            
            if has_success and not has_error:
                return True, "Stream activo"
            else:
                return False, f"Stream inactivo: {stderr[:200]}"
                
        except subprocess.TimeoutExpired:
            return False, "Timeout en verificación RTMP"
        except Exception as e:
            return False, f"Error inesperado: {str(e)}"

    def get_recipients(self):
        return TelegramRecipient.objects.filter(activo=True)

    def send_telegram_message(self, message):
        token = getattr(settings, 'TELEGRAM_BOT_TOKEN', None)
        if not token:
            logger.error("TELEGRAM_BOT_TOKEN not configured in settings")
            return

        recipients = self.get_recipients()
        if not recipients.exists():
            logger.warning("No active Telegram recipients found.")
            return

        url = f"https://api.telegram.org/bot{token}/sendMessage"
        
        for recipient in recipients:
            try:
                payload = {
                    "chat_id": recipient.chat_id,
                    "text": message,
                    "parse_mode": "HTML"
                }
                requests.post(url, json=payload, timeout=5)
            except Exception as e:
                logger.error(f"Failed to send to {recipient.nombre}: {e}")

    def handle_down(self, url, name, error_msg):
        msg = (
            f"🚨 <b>ALERTA: Stream RTMP Caído</b>\n\n"
            f"📹 <b>Stream:</b> {name}\n"
            f"🔗 <b>URL:</b> {url}\n"
            f"⏰ <b>Hora:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
            f"📊 <b>Error:</b> {error_msg}\n\n"
            f"⚠️ Verificar inmediatamente."
        )
        self.stdout.write(self.style.ERROR(f"Sending DOWN alert"))
        self.send_telegram_message(msg)

    def handle_recovery(self, url, name, downtime_start):
        duration = datetime.now() - downtime_start
        # Format duration nice string
        total_seconds = int(duration.total_seconds())
        hours, remainder = divmod(total_seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        duration_str = f"{hours}h {minutes}m {seconds}s"

        msg = (
            f"✅ <b>RECUPERACIÓN: Stream RTMP Activo</b>\n\n"
            f"📹 <b>Stream:</b> {name}\n"
            f"🔗 <b>URL:</b> {url}\n"
            f"⏰ <b>Hora:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
            f"⏱ <b>Tiempo caído:</b> {duration_str}\n\n"
            f"🎉 El stream se ha recuperado"
        )
        self.stdout.write(self.style.SUCCESS(f"Sending RECOVERY alert"))
        self.send_telegram_message(msg)
