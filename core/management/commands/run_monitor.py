from django.core.management.base import BaseCommand
import os
import time
import logging
import requests
import threading
from datetime import datetime
from core.models import TelegramRecipient

from selenium import webdriver
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.firefox.service import Service

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

STREAM_URL = "https://www.rqp.com.bo/en-vivo/"
STREAM_NAME = "stream_principal_rqp"
BOT_TOKEN = "8577015564:AAGuXjaXUy2ul8xSpBxzs2_PCDhhp98YHcs"

PLAY_RETRIES = 3
RELOAD_RETRIES = 2
PLAY_WAIT_SECS = 8
RELOAD_WAIT_SECS = 15

system_status = {
    "last_check": None, "current_status": None, "last_notification": None,
    "consecutive_failures": 0, "total_checks": 0, "successful_checks": 0
}
status_lock = threading.Lock()

def get_active_recipients():
    return list(TelegramRecipient.objects.filter(activo=True).values_list('chat_id', flat=True))

def send_telegram_message(message):
    chat_ids = get_active_recipients()
    if not chat_ids:
        logging.warning("⚠️ No hay destinatarios de Telegram activos.")
        return False
    success_count = 0
    url = f"https://api.telegram.org/bot{BOT_TOKEN}/sendMessage"
    for chat_id in chat_ids:
        try:
            response = requests.post(url, json={"chat_id": chat_id, "text": message, "parse_mode": "HTML"}, timeout=10)
            if response.status_code == 200:
                success_count += 1
        except Exception as e:
            logging.error(f"❌ Excepción enviando a {chat_id}: {str(e)}")
    return success_count > 0

def setup_firefox_driver():
    opts = Options()
    opts.add_argument("--headless")
    for p in ["/snap/firefox/current/usr/lib/firefox/firefox", "/usr/lib/firefox/firefox"]:
        if os.path.isfile(p) and os.access(p, os.X_OK):
            opts.binary_location = p
            break
    local_tmp = os.path.join(os.path.expanduser("~"), 'scraper_tmp')
    os.makedirs(local_tmp, exist_ok=True)
    env = os.environ.copy()
    env["TMPDIR"] = local_tmp
    env["HOME"] = os.environ.get("HOME", "/tmp")
    env["MOZ_HEADLESS"] = "1"
    env.pop("DISPLAY", None)
    service = Service(executable_path="/snap/bin/geckodriver", env=env)
    driver = webdriver.Firefox(service=service, options=opts)
    # Removido uBlock porque bloquea los scripts del reproductor (cdn.getadjacent.com)
    return driver

# ---- Funciones de interacción con el reproductor ----

def click_play_button(driver):
    js = """
    let b = document.querySelector('.rmp-large-play-button') || document.querySelector('.rmp-play-pause')
         || document.querySelector('button[aria-label="Play"]') || document.querySelector('button[aria-label="play"]');
    if (b) { b.click(); return 'rmp-button'; }
    let c = document.getElementById('player-container') || document.querySelector('.rmp-container')
         || document.querySelector('ned-player') || document.querySelector('.player-wrapper');
    if (c) { c.click(); return 'container'; }
    let m = document.querySelector('video') || document.querySelector('audio');
    if (m) { m.click(); return 'media'; }
    let ned = document.querySelector('ned-player');
    if (ned && ned.shadowRoot) {
        let sb = ned.shadowRoot.querySelector('button') || ned.shadowRoot.querySelector('.rmp-play-pause');
        if (sb) { sb.click(); return 'ned-shadow'; }
        let sm = ned.shadowRoot.querySelector('video') || ned.shadowRoot.querySelector('audio');
        if (sm) { sm.click(); return 'ned-shadow-media'; }
    }
    return null;
    """
    try:
        r = driver.execute_script(js)
        if r:
            logging.info("▶️ Clic en play via: %s", r)
            return True
        return False
    except Exception as e:
        logging.error("❌ Error clic play: %s", str(e))
        return False

def force_play_media(driver):
    js = """
    let mux = document.querySelector('mux-video');
    if (mux) { mux.muted = true; let p = mux.play(); if (p) p.catch(e=>{}); return 'mux-video-play'; }
    function find(root) {
        let m = root.querySelector('video') || root.querySelector('audio');
        if (m) return m;
        for (let el of root.querySelectorAll('*')) {
            if (el.shadowRoot) { m = find(el.shadowRoot); if (m) return m; }
        }
        return null;
    }
    let media = find(document);
    if (!media) return 'no-media';
    media.muted = true;
    media.play().catch(e => {});
    return 'play-called';
    """
    try:
        return driver.execute_script(js) == 'play-called'
    except:
        return False

def check_playback_status(driver, last_time=None):
    js = """
    let mux = document.querySelector('mux-video');
    if (mux) { return { tagName: 'mux-video', paused: mux.paused, readyState: mux.readyState, currentTime: mux.currentTime, networkState: mux.networkState }; }
    function find(root) {
        let m = root.querySelector('video') || root.querySelector('audio');
        if (m) return m;
        for (let el of root.querySelectorAll('*')) {
            if (el.shadowRoot) { m = find(el.shadowRoot); if (m) return m; }
        }
        return null;
    }
    let media = find(document);
    if (!media) return null;
    return {
        tagName: media.tagName.toLowerCase(), paused: media.paused,
        readyState: media.readyState, currentTime: media.currentTime,
        networkState: media.networkState
    };
    """
    try:
        res = driver.execute_script(js)
        if not res:
            return False, "No se encontró media", None
        tag = res.get('tagName', '?')
        ct = res.get('currentTime', 0)
        if res.get('paused', True):
            return False, f"Reproductor ({tag}) pausado", ct
        if res.get('readyState', 0) < 2:
            return False, f"Reproductor ({tag}) sin datos (readyState={res['readyState']})", ct
        if last_time is not None and ct <= last_time:
            return False, f"Stream ({tag}) no avanza (t={ct:.2f}s)", ct
        return True, f"Audio OK - {tag} activo (t={ct:.1f}s)", ct
    except Exception as e:
        return False, f"Error: {str(e)}", None

def start_playback_with_retries(driver, max_retries=PLAY_RETRIES):
    msg = "Sin intentos"
    for attempt in range(1, max_retries + 1):
        logging.info("▶️ Intento play %d/%d", attempt, max_retries)
        click_play_button(driver)
        time.sleep(2)
        force_play_media(driver)
        time.sleep(PLAY_WAIT_SECS)
        ok, msg, _ = check_playback_status(driver)
        if ok:
            logging.info("✅ Play OK intento %d: %s", attempt, msg)
            return True, msg
        logging.warning("⚠️ Intento %d falló: %s", attempt, msg)
        if attempt < max_retries:
            time.sleep(3)
    return False, f"No se pudo iniciar tras {max_retries} intentos: {msg}"

def reload_and_retry(driver, url, max_reloads=RELOAD_RETRIES):
    for r in range(1, max_reloads + 1):
        logging.info("🔄 Recarga %d/%d", r, max_reloads)
        try:
            driver.get(url)
            time.sleep(RELOAD_WAIT_SECS)
        except:
            continue
        ok, msg = start_playback_with_retries(driver)
        if ok:
            return True, msg
    return False, f"No se recuperó tras {max_reloads} recargas"

# ---- Monitor principal ----

def monitor_stream():
    logging.info("🚀 Monitor Web RTMP iniciado")
    send_telegram_message(f"🔔 <b>Monitor Web Iniciado</b>\n\nURL: {STREAM_URL}")

    driver = setup_firefox_driver()
    driver.set_page_load_timeout(60)
    time.sleep(5)  # Esperar que uBlock se inicialice
    driver.get(STREAM_URL)
    logging.info("🌐 Página cargada, esperando inicialización del reproductor...")
    time.sleep(20)

    play_ok, play_msg = start_playback_with_retries(driver)
    if not play_ok:
        logging.error("❌ Play inicial falló: %s", play_msg)
        reload_and_retry(driver, STREAM_URL)

    last_time_val = None

    while True:
        try:
            with status_lock:
                system_status["total_checks"] += 1
                system_status["last_check"] = datetime.now().isoformat()

            is_healthy, message, last_time_val = check_playback_status(driver, last_time_val)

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

                    if system_status["consecutive_failures"] == 3:
                        logging.info("🔄 3 fallos, recargando + reintentando play...")
                        ok, msg = reload_and_retry(driver, STREAM_URL)
                        if ok:
                            system_status["consecutive_failures"] = 0
                            last_time_val = None

                if previous_status is not False and not is_healthy and system_status["consecutive_failures"] == 2:
                    alert = (f"🚨 <b>ALERTA: Stream Caído</b>\n\n"
                             f"📹 <b>Canal:</b> {STREAM_NAME}\n"
                             f"🔗 <b>URL:</b> {STREAM_URL}\n"
                             f"⏰ <b>Hora:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
                             f"📊 <b>Detalle:</b> {message}\n\n"
                             f"⚠️ El video está colgado o hubo un corte.")
                    if send_telegram_message(alert):
                        system_status["last_notification"] = datetime.now().isoformat()

                elif previous_status is False and is_healthy and system_status["consecutive_failures"] == 0:
                    recovery = (f"✅ <b>RECUPERACIÓN: Stream Activo</b>\n\n"
                                f"📹 <b>Canal:</b> {STREAM_NAME}\n"
                                f"🔗 <b>URL:</b> {STREAM_URL}\n"
                                f"⏰ <b>Hora:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
                                f"🎉 El stream se ha estabilizado")
                    if send_telegram_message(recovery):
                        system_status["last_notification"] = datetime.now().isoformat()

        except Exception as e:
            logging.error(f"💥 Error: {str(e)}")
            last_time_val = None

        time.sleep(5)

class Command(BaseCommand):
    help = 'Runs the RTMP health monitor using Selenium Web'

    def handle(self, *args, **options):
        self.stdout.write(self.style.SUCCESS("Iniciando monitor web (Firefox)..."))
        try:
            monitor_stream()
        except KeyboardInterrupt:
            self.stdout.write(self.style.SUCCESS("\nMonitor detenido."))
