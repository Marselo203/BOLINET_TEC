from django.core.management.base import BaseCommand
import subprocess
import time
import logging
import shutil
import requests
import threading
from datetime import datetime
from core.models import TelegramRecipient

# Configuración básica de logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

# Configuración - MODIFICA ESTOS VALORES
RTMP_URLS = {
    "stream_principal": "rtmp://91.199.82.244/live/3035cea9-80ce-4f04-806f-a0bfb38102ea"
}

# Configuración de Telegram (Bot Token hardcoded como en el script original, pero chat_ids dinámicos)
BOT_TOKEN = "8577015564:AAGuXjaXUy2ul8xSpBxzs2_PCDhhp98YHcs"

# Estado global del sistema
system_status = {
    "last_check": None,
    "current_status": None,
    "last_notification": None,
    "consecutive_failures": 0,
    "total_checks": 0,
    "successful_checks": 0
}

# Lock para threads
status_lock = threading.Lock()

def get_active_recipients():
    """Obtiene la lista de chat_ids activos desde la base de datos"""
    return list(TelegramRecipient.objects.filter(activo=True).values_list('chat_id', flat=True))

def send_telegram_message(message):
    """Envía mensaje a todos los destinatarios activos"""
    chat_ids = get_active_recipients()
    
    if not chat_ids:
        logging.warning("⚠️ No hay destinatarios de Telegram activos configurados.")
        return False
        
    success_count = 0
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    
    for chat_id in chat_ids:
        try:
            payload = {
                "chat_id": chat_id,
                "text": message,
                "parse_mode": "HTML"
            }
            
            response = requests.post(url, json=payload, timeout=10)
            
            if response.status_code == 200:
                logging.info(f"✅ Mensaje enviado a {chat_id}")
                success_count += 1
            else:
                logging.error(f"❌ Error enviando a {chat_id}: {response.status_code} - {response.text}")
                
        except Exception as e:
            logging.error(f"❌ Excepción enviando a {chat_id}: {str(e)}")
            
    return success_count > 0

def check_rtmp_stream(rtmp_url):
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
            text=True,
            timeout=8
        )
        
        stderr = result.stderr.lower()
        
        # Indicadores de éxito
        success_indicators = [
            "input #0",
            "stream #0", 
            "duration: n/a",
            "audio:",
            "video:",
            "press [q] to stop"
        ]
        
        # Indicadores de error
        error_indicators = [
            "cannot open connection",
            "i/o error", 
            "error opening input",
            "error number -10049",
            "connection timed out"
        ]
        
        has_success = any(indicator in stderr for indicator in success_indicators)
        has_error = any(indicator in stderr for indicator in error_indicators)
        
        if has_success and not has_error:
            return True, "Stream activo - FFmpeg conectado correctamente"
        else:
            return False, f"Stream inactivo - Salida FFmpeg: {stderr[:200]}"
            
    except subprocess.TimeoutExpired:
        return False, "Timeout en verificación RTMP"
    except Exception as e:
        return False, f"Error inesperado: {str(e)}"

def monitor_stream():
    """Función principal de monitoreo"""
    logging.info("🚀 Monitor RTMP iniciado")
    
    # Mensaje de inicio
    send_telegram_message("🔔 <b>Monitor RTMP Iniciado</b>\n\nEl sistema ha comenzado a monitorear los streams.")
    
    while True:
        try:
            with status_lock:
                system_status["total_checks"] += 1
                system_status["last_check"] = datetime.now().isoformat()
            
            # Verificar el stream principal
            stream_name = "stream_principal"
            rtmp_url = RTMP_URLS[stream_name]
            
            is_healthy, message = check_rtmp_stream(rtmp_url)
            
            with status_lock:
                previous_status = system_status["current_status"]
                system_status["current_status"] = is_healthy
                
                if is_healthy:
                    system_status["successful_checks"] += 1
                    system_status["consecutive_failures"] = 0
                    logging.info(f"✅ Stream ACTIVO - {message}")
                else:
                    system_status["consecutive_failures"] += 1
                    logging.warning(f"❌ Stream INACTIVO - {message}")
                
                # Enviar notificación si el estado cambió a inactivo
                if (previous_status is not True and not is_healthy and 
                    system_status["consecutive_failures"] == 1):
                    
                    alert_message = (
                        f"🚨 <b>ALERTA: Stream RTMP Caído</b>\n\n"
                        f"📹 <b>Stream:</b> {stream_name}\n"
                        f"🔗 <b>URL:</b> {rtmp_url}\n"
                        f"⏰ <b>Hora:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
                        f"📊 <b>Error:</b> {message}\n\n"
                        f"⚠️ Verificar inmediatamente el stream"
                    )
                    
                    if send_telegram_message(alert_message):
                        system_status["last_notification"] = datetime.now().isoformat()
                        logging.info("📢 Notificación de caída enviada por Telegram")
                
                # Enviar notificación de recuperación
                elif (previous_status is False and is_healthy and 
                      system_status["consecutive_failures"] == 0):
                    
                    recovery_message = (
                        f"✅ <b>RECUPERACIÓN: Stream RTMP Activo</b>\n\n"
                        f"📹 <b>Stream:</b> {stream_name}\n"
                        f"🔗 <b>URL:</b> {rtmp_url}\n"
                        f"⏰ <b>Hora:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
                        f"📊 <b>Estado:</b> Stream funcionando correctamente\n\n"
                        f"🎉 El stream se ha recuperado"
                    )
                    
                    if send_telegram_message(recovery_message):
                        system_status["last_notification"] = datetime.now().isoformat()
                        logging.info("📢 Notificación de recuperación enviada por Telegram")
        
        except Exception as e:
            logging.error(f"💥 Error en monitor_stream: {str(e)}")
        
        # Esperar 5 segundos antes de la siguiente verificación
        time.sleep(5)

class Command(BaseCommand):
    help = 'Runs the RTMP health monitor'

    def handle(self, *args, **options):
        if not shutil.which("ffmpeg"):
            self.stdout.write(self.style.ERROR("❌ FFmpeg no encontrado en el sistema. Instálalo para continuar."))
            return

        self.stdout.write(self.style.SUCCESS("Iniciando monitor..."))
        try:
            monitor_stream()
        except KeyboardInterrupt:
            self.stdout.write(self.style.SUCCESS("\nMonitor detenido por el usuario."))
