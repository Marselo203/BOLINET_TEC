import os
import time
import logging
from html import escape

import requests
from django.utils import timezone
from django.core.cache import cache

from Monitores.models import TelegramRecipient

logger = logging.getLogger(__name__)

# =========================
# Config (ENV)
# =========================
# "No alertar por microcortes": alertar recién tras X segundos fallando continuo
RTMP_DOWN_AFTER_SECONDS = int(os.environ.get("RTMP_DOWN_AFTER_SECONDS", "45"))
RTMP_UP_AFTER_SECONDS = int(os.environ.get("RTMP_UP_AFTER_SECONDS", "15"))

RTMP_STATE_TTL = int(os.environ.get("RTMP_STATE_TTL", "86400"))  # 24h

# Reintentos de reproducción inicial y recarga
PLAY_RETRIES = 3          # Intentos de darle play antes de declarar falla
RELOAD_RETRIES = 2        # Recargas de página antes de enviar alerta
PLAY_WAIT_SECS = 8        # Espera tras dar play para verificar reproducción
RELOAD_WAIT_SECS = 15     # Espera tras recargar página

def _allowed_now(recipient) -> bool:
    now = timezone.localtime()
    dow = now.weekday()  # 0=lun
    allowed_days = {int(x.strip()) for x in recipient.days.split(",") if x.strip().isdigit()}
    if dow not in allowed_days:
        return False

    t = now.time()
    start = recipient.start_time
    end = recipient.end_time

    if start <= end:
        return start <= t <= end
    return (t >= start) or (t <= end)

def send_telegram_message(message: str) -> bool:
    if os.environ.get("TG_ENABLED", "0") != "1":
        logger.debug("TG_ENABLED=0, no se envía Telegram.")
        return False

    bot_token = os.environ.get("TG_BOT_TOKEN", "").strip()
    if not bot_token:
        logger.error("Telegram habilitado pero falta TG_BOT_TOKEN.")
        return False

    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"

    recipients = list(TelegramRecipient.objects.filter(enabled=True))
    if not recipients:
        logger.error("No hay TelegramRecipient habilitados en BD.")
        return False

    ok_any = False
    for rcp in recipients:
        if not _allowed_now(rcp):
            logger.debug("Saltando %s (%s) por horario.", rcp.name, rcp.chat_id)
            continue

        payload = {"chat_id": rcp.chat_id, "text": message, "parse_mode": "HTML"}
        try:
            resp = requests.post(url, json=payload, timeout=10)
            if resp.status_code == 200:
                ok_any = True
                logger.info("Telegram OK -> %s (%s)", rcp.name, rcp.chat_id)
            else:
                logger.error("Telegram FAIL -> %s (%s) code=%s body=%s",
                             rcp.name, rcp.chat_id, resp.status_code, resp.text[:300])
        except requests.exceptions.Timeout:
            logger.warning("Telegram TIMEOUT -> %s (%s)", rcp.name, rcp.chat_id)
        except Exception:
            logger.exception("Telegram EXCEPTION -> %s (%s)", rcp.name, rcp.chat_id)

    return ok_any


# ==========================================
# Funciones de interacción con el reproductor
# ==========================================

def click_play_button(driver) -> bool:
    """
    Intenta hacer clic en el botón de Play del reproductor.
    Prueba múltiples selectores para Radiant Media Player y ned-player.
    Retorna True si logró hacer clic en algún elemento.
    """
    play_selectors_js = """
    // 1. Intentar botón grande de play (Radiant Media Player)
    let playBtn = document.querySelector('.rmp-large-play-button')
                  || document.querySelector('.rmp-play-pause')
                  || document.querySelector('button[aria-label="Play"]')
                  || document.querySelector('button[aria-label="play"]');
    if (playBtn) { playBtn.click(); return 'rmp-button'; }

    // 2. Intentar clic en el contenedor general del player
    let container = document.getElementById('player-container')
                    || document.querySelector('.rmp-container')
                    || document.querySelector('ned-player')
                    || document.querySelector('.player-wrapper');
    if (container) { container.click(); return 'container'; }

    // 3. Intentar clic directo en video/audio
    let media = document.querySelector('video') || document.querySelector('audio');
    if (media) { media.click(); return 'media-element'; }

    // 4. Buscar en shadow DOM de ned-player
    let ned = document.querySelector('ned-player');
    if (ned && ned.shadowRoot) {
        let shadowBtn = ned.shadowRoot.querySelector('button')
                        || ned.shadowRoot.querySelector('.rmp-play-pause')
                        || ned.shadowRoot.querySelector('.rmp-large-play-button');
        if (shadowBtn) { shadowBtn.click(); return 'ned-shadow-button'; }
        let shadowMedia = ned.shadowRoot.querySelector('video') || ned.shadowRoot.querySelector('audio');
        if (shadowMedia) { shadowMedia.click(); return 'ned-shadow-media'; }
    }

    return null;
    """
    try:
        result = driver.execute_script(play_selectors_js)
        if result:
            logger.info("▶️ Clic en play via: %s", result)
            return True
        logger.warning("⚠️ No se encontró botón de play")
        return False
    except Exception as e:
        logger.error("❌ Error al hacer clic en play: %s", str(e))
        return False


def force_play_media(driver) -> bool:
    """
    Fuerza la reproducción por JavaScript: mute + play() en video/audio.
    """
    js_code = """
    // Buscar mux-video primero (reproductor principal de RQP)
    let mux = document.querySelector('mux-video');
    if (mux) {
        mux.muted = true;
        let p = mux.play();
        if (p) p.catch(e => {});
        return 'mux-video-play';
    }

    // Buscar video/audio estándar en DOM y shadow roots
    function findMedia(root) {
        let m = root.querySelector('video') || root.querySelector('audio');
        if (m) return m;
        for (let el of root.querySelectorAll('*')) {
            if (el.shadowRoot) { m = findMedia(el.shadowRoot); if (m) return m; }
        }
        return null;
    }

    let media = findMedia(document);
    if (!media) return 'no-media';

    media.muted = true;
    let playPromise = media.play();
    if (playPromise) playPromise.catch(e => {});
    return 'play-called';
    """
    try:
        result = driver.execute_script(js_code)
        logger.info("🔊 force_play_media: %s", result)
        return result == 'play-called'
    except Exception as e:
        logger.error("❌ Error en force_play_media: %s", str(e))
        return False


def check_live_indicator(driver) -> bool:
    """
    Verifica si el indicador de 'En Vivo' está activo en la interfaz.
    Busca clases como '--live' en el layout-canvas u otros indicadores.
    """
    js_code = """
    // Verificar indicador de live en layout-canvas
    let liveCanvas = document.querySelector('.layout-canvas.--live')
                     || document.querySelector('[class*="--live"]')
                     || document.querySelector('.rmp-live');
    if (liveCanvas) return 'live-indicator-found';

    // Verificar si ned-player tiene atributo de live
    let ned = document.querySelector('ned-player');
    if (ned) {
        let attrs = ned.getAttributeNames ? ned.getAttributeNames() : [];
        for (let a of attrs) {
            if (a.toLowerCase().includes('live')) return 'ned-live-attr';
        }
    }

    // Verificar texto "En Vivo" visible
    let allText = document.body.innerText || '';
    if (allText.includes('EN VIVO') || allText.includes('En Vivo') || allText.includes('LIVE')) {
        return 'live-text-found';
    }

    return null;
    """
    try:
        result = driver.execute_script(js_code)
        if result:
            logger.debug("🔴 Indicador En Vivo: %s", result)
            return True
        return False
    except Exception:
        return False


def check_playback_status(driver, last_time=None) -> tuple[bool, str, float]:
    """
    Verifica el estado real de reproducción del media element.
    Busca en todo el DOM incluyendo shadow roots.
    Retorna (is_playing, message, currentTime).
    """
    js_code = """
    // Buscar mux-video primero (reproductor principal de RQP)
    let mux = document.querySelector('mux-video');
    if (mux) {
        return {
            tagName: 'mux-video',
            paused: mux.paused,
            readyState: mux.readyState,
            currentTime: mux.currentTime,
            networkState: mux.networkState,
            muted: mux.muted,
            duration: mux.duration,
            isPlaying: (!mux.paused && mux.readyState >= 2)
        };
    }

    // Buscar video/audio estándar en DOM y shadow roots
    function findMedia(root) {
        let m = root.querySelector('video') || root.querySelector('audio');
        if (m) return m;
        for (let el of root.querySelectorAll('*')) {
            if (el.shadowRoot) { m = findMedia(el.shadowRoot); if (m) return m; }
        }
        return null;
    }

    let media = findMedia(document);
    if (!media) return null;

    return {
        tagName: media.tagName.toLowerCase(),
        paused: media.paused,
        readyState: media.readyState,
        currentTime: media.currentTime,
        networkState: media.networkState,
        muted: media.muted,
        duration: media.duration,
        isPlaying: (!media.paused && media.readyState >= 2)
    };
    """
    try:
        if not driver:
            return False, "Driver no inicializado", None

        res = driver.execute_script(js_code)
        if not res:
            return False, "No se encontró elemento media (video/audio)", None

        tag = res.get('tagName', 'unknown')
        current_time = res.get('currentTime', 0)
        ready_state = res.get('readyState', 0)
        paused = res.get('paused', True)
        is_playing = res.get('isPlaying', False)

        if paused:
            return False, f"Reproductor ({tag}) pausado", current_time

        if ready_state < 2:
            return False, f"Reproductor ({tag}) sin datos suficientes (readyState={ready_state})", current_time

        if last_time is not None:
            if current_time <= last_time:
                return False, f"Stream ({tag}) no avanza (tiempo: {current_time:.2f}s)", current_time

        return True, f"Audio OK - {tag} activo y avanzando (t={current_time:.1f}s)", current_time

    except Exception as e:
        return False, f"Error validando reproductor: {str(e)}", None


def start_playback_with_retries(driver, max_retries=PLAY_RETRIES) -> tuple[bool, str]:
    """
    Intenta iniciar la reproducción hasta max_retries veces.
    1. Hace clic en el botón de play
    2. Fuerza play() vía JS
    3. Espera y verifica que esté reproduciéndose
    Retorna (success, message).
    """
    for attempt in range(1, max_retries + 1):
        logger.info("▶️ Intento de play %d/%d", attempt, max_retries)

        # Paso 1: Clic en botón de play
        click_play_button(driver)
        time.sleep(2)

        # Paso 2: Forzar play vía JS (muted + play())
        force_play_media(driver)
        time.sleep(PLAY_WAIT_SECS)

        # Paso 3: Verificar si realmente está reproduciendo
        is_ok, msg, ct = check_playback_status(driver)
        if is_ok:
            logger.info("✅ Reproducción iniciada en intento %d: %s", attempt, msg)
            return True, msg

        logger.warning("⚠️ Intento %d falló: %s", attempt, msg)

        if attempt < max_retries:
            time.sleep(3)  # Breve pausa antes del siguiente intento

    return False, f"No se pudo iniciar reproducción tras {max_retries} intentos: {msg}"


def reload_and_retry_playback(driver, page_url, max_reloads=RELOAD_RETRIES) -> tuple[bool, str]:
    """
    Recarga la página y reintenta iniciar reproducción.
    Se usa cuando el monitoreo detecta una falla sostenida.
    Retorna (success, message).
    """
    for reload_num in range(1, max_reloads + 1):
        logger.info("🔄 Recarga de página %d/%d: %s", reload_num, max_reloads, page_url)
        try:
            driver.get(page_url)
            time.sleep(RELOAD_WAIT_SECS)
        except Exception as e:
            logger.error("❌ Error recargando página: %s", str(e))
            continue

        ok, msg = start_playback_with_retries(driver)
        if ok:
            logger.info("✅ Recuperado tras recarga %d: %s", reload_num, msg)
            return True, msg

        logger.warning("⚠️ Recarga %d no recuperó el stream: %s", reload_num, msg)

    return False, f"No se recuperó tras {max_reloads} recargas"


# ==========================================
# Monitor time-based (no spamea)
# ==========================================
def _human_duration_seconds(seconds: int) -> str:
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:02d}"


def monitor_web_audio(stream_name: str, rtmp_url: str, cache_key: str,
                      driver=None, last_time_dict=None) -> tuple[bool, str, dict]:
    """
    - DOWN solo si falla continuo > RTMP_DOWN_AFTER_SECONDS
    - RECOVERY solo si OK continuo > RTMP_UP_AFTER_SECONDS
    - Telegram solo en transiciones.
    """
    if last_time_dict is None:
        last_time_dict = {"val": None}

    state = cache.get(cache_key) or {
        "status": "UP",
        "fail_since": None,
        "ok_since": None,
        "down_since": None,
    }

    now = timezone.now()
    ok, msg, current_time = check_playback_status(driver, last_time_dict.get("val"))
    last_time_dict["val"] = current_time

    if ok:
        # Reinicia falla continua
        state["fail_since"] = None

        # Marca inicio OK continuo
        if not state["ok_since"]:
            state["ok_since"] = now.isoformat()

        # Si estaba DOWN, solo recupera tras UP_AFTER
        if state["status"] == "DOWN":
            ok_since = timezone.datetime.fromisoformat(state["ok_since"])
            if timezone.is_naive(ok_since):
                ok_since = timezone.make_aware(ok_since)
            ok_secs = int((now - ok_since).total_seconds())

            if ok_secs >= RTMP_UP_AFTER_SECONDS:
                duration = ""
                if state["down_since"]:
                    ds = timezone.datetime.fromisoformat(state["down_since"])
                    if timezone.is_naive(ds):
                        ds = timezone.make_aware(ds)
                    down_secs = int((now - ds).total_seconds())
                    duration = _human_duration_seconds(down_secs)

                send_telegram_message(format_recovery(stream_name, rtmp_url, duration))
                state["status"] = "UP"
                state["down_since"] = None

    else:
        # Reinicia OK continuo
        state["ok_since"] = None

        # Marca inicio de falla continua
        if not state["fail_since"]:
            state["fail_since"] = now.isoformat()

        # Si estaba UP, solo baja tras DOWN_AFTER
        if state["status"] == "UP":
            fail_since = timezone.datetime.fromisoformat(state["fail_since"])
            if timezone.is_naive(fail_since):
                fail_since = timezone.make_aware(fail_since)
            fail_secs = int((now - fail_since).total_seconds())

            if fail_secs >= RTMP_DOWN_AFTER_SECONDS:
                state["status"] = "DOWN"
                state["down_since"] = now.isoformat()
                send_telegram_message(format_alert(stream_name, rtmp_url, msg))

    cache.set(cache_key, state, timeout=RTMP_STATE_TTL)
    return ok, msg, state


def format_alert(stream_name: str, rtmp_url: str, message: str) -> str:
    return (
        f"🚨 <b>ALERTA: Stream RQP Caído</b>\n\n"
        f"🎧 <b>Stream:</b> RQP\n"
        f"⏰ <b>Hora:</b> {timezone.localtime().strftime('%Y-%m-%d %H:%M:%S')}\n"
        f"📊 <b>Detalle:</b> {escape(message)}\n\n"
        f"⚠️ Falla sostenida (> {RTMP_DOWN_AFTER_SECONDS}s). Verificar."
    )


def format_recovery(stream_name: str, rtmp_url: str, duration: str = "") -> str:
    msg = (
        f"✅ <b>RECUPERACIÓN: Stream RQP Activo</b>\n\n"
        f"🎧 <b>Stream:</b> RQP\n"
        f"⏰ <b>Hora:</b> {timezone.localtime().strftime('%Y-%m-%d %H:%M:%S')}\n"
    )
    if duration:
        msg += f"⏳ <b>Tiempo marcado caído:</b> {escape(duration)}\n"
    msg += f"🎉 OK sostenido (> {RTMP_UP_AFTER_SECONDS}s)."
    return msg