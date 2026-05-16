from django.core.management.base import BaseCommand
import os
import sys
import time
import logging
import requests
import threading
from datetime import datetime
from core.models import TelegramRecipient

from selenium import webdriver
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.firefox.service import Service

# Configuración básica de logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

# Configuración
STREAM_URL = "https://www.rqp.com.bo/en-vivo/"
STREAM_NAME = "stream_principal_rqp"

# Configuración de Telegram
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
    
    # Bypass snap restrictions and force headless environment
    local_tmp = os.path.join(os.path.expanduser("~"), 'scraper_tmp')
    os.makedirs(local_tmp, exist_ok=True)
    
    env = os.environ.copy()
    env["TMPDIR"] = local_tmp
    env["HOME"] = os.environ.get("HOME", "/tmp")
    env["MOZ_HEADLESS"] = "1"
    env.pop("DISPLAY", None)
    
    service = Service(executable_path=gecko_path, env=env)
    
    driver = webdriver.Firefox(service=service, options=opts)
    
    # Load uBlock Origin
    ublock_path = "/srv/django/BOLINET_TEC/extensions/ublock.xpi"
    if os.path.exists(ublock_path):
        driver.install_addon(os.path.abspath(ublock_path), temporary=True)
        logging.info("🛡️ uBlock Origin cargado")
    else:
        logging.warning("⚠️ No se encontró ublock.xpi en extensions/")
        
    return driver

def check_video_stability(driver, last_time=None):
    js_code = """
    function findVideo(root) {
        let video = root.querySelector('video');
        if (video) return video;
        let els = root.querySelectorAll('*');
        for (let el of els) {
            if (el.shadowRoot) {
                video = findVideo(el.shadowRoot);
                if (video) return video;
            }
        }
        return null;
    }
    
    let mux = document.querySelector('mux-video');
    if (mux && mux.paused) {
        mux.muted = true;
        mux.play().catch(e => console.log('Autoplay prevent:', e));
    }
    
    let v = findVideo(document);
    if (!v) {
        let slotVideo = document.evaluate('//slot[1]/video', document, null, XPathResult.FIRST_ORDERED_NODE_TYPE, null).singleNodeValue;
        if (slotVideo) v = slotVideo;
    }
    
    return v ? {
        paused: v.paused, 
        readyState: v.readyState, 
        currentTime: v.currentTime,
        networkState: v.networkState
    } : null;
    """
    
    try:
        res = driver.execute_script(js_code)
        if not res:
            return False, "No se encontró el reproductor de video", None
            
        current_time = res.get('currentTime', 0)
        ready_state = res.get('readyState', 0)
        paused = res.get('paused', True)
        
        # readyState >= 3 significa HAVE_FUTURE_DATA o HAVE_ENOUGH_DATA
        if paused:
            return False, "Reproductor pausado", current_time
            
        if last_time is not None:
            if current_time <= last_time:
                return False, f"El stream no avanza (tiempo actual: {current_time:.2f}s)", current_time
                
        return True, "Stream activo y avanzando", current_time
    except Exception as e:
        return False, f"Error validando reproductor: {str(e)}", None

def monitor_stream():
    """Función principal de monitoreo"""
    logging.info("🚀 Monitor Web RTMP iniciado")
    
    send_telegram_message(f"🔔 <b>Monitor Web Iniciado</b>\n\nURL: {STREAM_URL}")
    
    driver = None
    try:
        driver = setup_firefox_driver()
        driver.set_page_load_timeout(30)
        driver.get(STREAM_URL)
        logging.info("🌐 Página cargada, esperando inicialización de reproductor...")
        time.sleep(15)  # Espera inicial para el reproductor y anuncios
    except Exception as e:
        logging.error(f"💥 Fallo al inicializar Selenium: {e}")
        send_telegram_message("🚨 <b>Error fatal:</b> No se pudo abrir el navegador para monitorear.")
        return

    last_time_val = None

    while True:
        try:
            with status_lock:
                system_status["total_checks"] += 1
                system_status["last_check"] = datetime.now().isoformat()
            
            is_healthy, message, last_time_val = check_video_stability(driver, last_time_val)
            
            with status_lock:
                previous_status = system_status["current_status"]
                system_status["current_status"] = is_healthy
                
                if is_healthy:
                    system_status["successful_checks"] += 1
                    system_status["consecutive_failures"] = 0
                    logging.info(f"✅ ACTIVO - {message}")
                else:
                    system_status["consecutive_failures"] += 1
                    logging.warning(f"❌ INACTIVO - {message}")
                    
                    # Intentar recargar la página tras 3 fallos consecutivos
                    if system_status["consecutive_failures"] == 3:
                        logging.info("🔄 Recargando la página por múltiples fallos...")
                        driver.get(STREAM_URL)
                        time.sleep(15)
                        last_time_val = None
                
                # Enviar notificación si el estado cambió a inactivo y hay al menos 2 fallos
                if (previous_status is not False and not is_healthy and 
                    system_status["consecutive_failures"] == 2):
                    
                    alert_message = (
                        f"🚨 <b>ALERTA: Stream Caído</b>\n\n"
                        f"📹 <b>Canal:</b> {STREAM_NAME}\n"
                        f"🔗 <b>URL:</b> {STREAM_URL}\n"
                        f"⏰ <b>Hora:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
                        f"📊 <b>Detalle:</b> {message}\n\n"
                        f"⚠️ El video está colgado o hubo un corte."
                    )
                    
                    if send_telegram_message(alert_message):
                        system_status["last_notification"] = datetime.now().isoformat()
                        logging.info("📢 Notificación de caída enviada por Telegram")
                
                # Enviar notificación de recuperación
                elif (previous_status is False and is_healthy and 
                      system_status["consecutive_failures"] == 0):
                    
                    recovery_message = (
                        f"✅ <b>RECUPERACIÓN: Stream Activo</b>\n\n"
                        f"📹 <b>Canal:</b> {STREAM_NAME}\n"
                        f"🔗 <b>URL:</b> {STREAM_URL}\n"
                        f"⏰ <b>Hora:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
                        f"📊 <b>Estado:</b> El tiempo de reproducción vuelve a avanzar\n\n"
                        f"🎉 El stream se ha estabilizado"
                    )
                    
                    if send_telegram_message(recovery_message):
                        system_status["last_notification"] = datetime.now().isoformat()
                        logging.info("📢 Notificación de recuperación enviada por Telegram")
        
        except Exception as e:
            logging.error(f"💥 Error en ciclo de monitor_stream: {str(e)}")
            last_time_val = None
        
        # Esperar 5 segundos antes de la siguiente verificación (para ver si avanza el currentTime)
        time.sleep(5)

class Command(BaseCommand):
    help = 'Runs the RTMP health monitor using Selenium Web'

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS("Iniciando monitor web (Firefox)..."))
        try:
            monitor_stream()
        except KeyboardInterrupt:
            self.stdout.write(self.style.SUCCESS("\nMonitor detenido por el usuario."))

