import os
import re
import time
import logging
import subprocess
import shutil
from pathlib import Path
from html import escape

import requests
from django.utils import timezone
from django.core.cache import cache

from Monitores.models import TelegramRecipient

logger = logging.getLogger(__name__)

# =========================
# Config (ENV)
# =========================
RTMP_CHECK_T = float(os.environ.get("RTMP_CHECK_T", "4.0"))                 # segundos que FFmpeg intenta decodificar
RTMP_FFMPEG_TIMEOUT = float(os.environ.get("RTMP_FFMPEG_TIMEOUT", "20"))     # timeout total del subprocess
RTMP_FFPROBE_TIMEOUT = float(os.environ.get("RTMP_FFPROBE_TIMEOUT", "10"))   # timeout para ffprobe

# “No alertar por microcortes”: alertar recién tras X segundos fallando continuo
RTMP_DOWN_AFTER_SECONDS = int(os.environ.get("RTMP_DOWN_AFTER_SECONDS", "45"))
RTMP_UP_AFTER_SECONDS = int(os.environ.get("RTMP_UP_AFTER_SECONDS", "15"))

# Reintento rápido (reduce falsos por jitter)
RTMP_RETRY_DELAY = float(os.environ.get("RTMP_RETRY_DELAY", "0.8"))
RTMP_RETRIES = int(os.environ.get("RTMP_RETRIES", "1"))  # 1 = total 2 intentos

RTMP_STATE_TTL = int(os.environ.get("RTMP_STATE_TTL", "86400"))  # 24h

def get_env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)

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

def verify_ffmpeg() -> str | None:
    env_path = os.environ.get("FFMPEG_PATH", "").strip()
    candidates = [env_path] if env_path else []

    which_path = shutil.which("ffmpeg")
    if which_path:
        candidates.append(which_path)

    candidates += ["/usr/bin/ffmpeg", "/usr/local/bin/ffmpeg", "/bin/ffmpeg", "/snap/bin/ffmpeg"]

    logger.debug("FFmpeg candidates=%s", candidates)
    logger.debug("ENV FFMPEG_PATH=%s", env_path)
    logger.debug("ENV PATH=%s", os.environ.get("PATH"))

    for p in candidates:
        if not p:
            continue
        pp = Path(p)
        if pp.is_file() and os.access(str(pp), os.X_OK):
            logger.info("FFmpeg OK: %s", str(pp))
            return str(pp)

    logger.error("FFmpeg NO encontrado. Revisa PATH/FFMPEG_PATH del servicio.")
    return None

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
# Funciones de verificación mejoradas
# ==========================================
def _parse_progress(stdout: str) -> tuple[int, int]:
    """
    Devuelve (out_time_ms, total_size). total_size puede ser 0 con null mux, out_time_ms es lo importante.
    Captura la ÚLTIMA ocurrencia ya que FFmpeg emite múltiples líneas de progreso.
    """
    # Buscar todas las ocurrencias y tomar la última
    all_times = re.findall(r"out_time_ms=(\d+)", stdout or "")
    all_sizes = re.findall(r"total_size=(\d+)", stdout or "")
    
    out_time_ms = int(all_times[-1]) if all_times else 0
    total_size = int(all_sizes[-1]) if all_sizes else 0
    return out_time_ms, total_size

def check_rtmp_with_ffprobe(rtmp_url: str) -> tuple[bool, str]:
    """
    Verificar con ffprobe antes de intentar decodificar.
    Detecta si hay pistas de audio disponibles en el stream.
    """
    ffmpeg_path = verify_ffmpeg()
    if not ffmpeg_path:
        return False, "FFmpeg no encontrado"
    
    # Encontrar ffprobe (normalmente está en el mismo directorio que ffmpeg)
    ffmpeg_dir = Path(ffmpeg_path).parent
    ffprobe_candidates = [
        str(ffmpeg_dir / "ffprobe"),
        str(ffmpeg_dir / "ffprobe.exe"),
        "ffprobe",
        "/usr/bin/ffprobe",
        "/usr/local/bin/ffprobe",
    ]
    
    ffprobe = None
    for candidate in ffprobe_candidates:
        if candidate.endswith(".exe") and not os.path.exists(candidate):
            continue
        which_path = shutil.which(candidate) if not os.path.isabs(candidate) else candidate
        if which_path and os.path.exists(which_path) and os.access(which_path, os.X_OK):
            ffprobe = which_path
            break
    
    if not ffprobe:
        logger.warning("FFprobe no encontrado, continuando sin verificación previa")
        return True, "FFprobe no disponible, se saltará verificación previa"
    
    cmd = [
        ffprobe,
        "-v", "error",
        "-select_streams", "a",  # Solo verificar streams de audio
        "-show_entries", "stream=codec_type,codec_name,sample_rate,channels",
        "-of", "default=noprint_wrappers=1",
        "-rw_timeout", "5000000",  # 5 segundos en microsegundos (timeout de lectura/escritura para RTMP)
        rtmp_url
    ]
    
    try:
        logger.debug("FFprobe check: cmd=%s", cmd)
        t0 = time.time()
        
        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=RTMP_FFPROBE_TIMEOUT,
        )
        
        dt = time.time() - t0
        
        if result.returncode == 0:
            # Buscar streams de audio en la salida
            if "codec_type=audio" in result.stdout:
                # Extraer detalles del audio
                audio_info = []
                if "codec_name=" in result.stdout:
                    codec_match = re.search(r"codec_name=([^\s]+)", result.stdout)
                    if codec_match:
                        audio_info.append(f"codec: {codec_match.group(1)}")
                
                if "sample_rate=" in result.stdout:
                    sr_match = re.search(r"sample_rate=([^\s]+)", result.stdout)
                    if sr_match:
                        audio_info.append(f"{sr_match.group(1)}Hz")
                
                if "channels=" in result.stdout:
                    ch_match = re.search(r"channels=([^\s]+)", result.stdout)
                    if ch_match:
                        audio_info.append(f"{ch_match.group(1)}ch")
                
                info_str = f" ({', '.join(audio_info)})" if audio_info else ""
                logger.debug("FFprobe OK: audio detectado%s en %.2fs", info_str, dt)
                return True, f"Audio detectado con ffprobe{info_str}"
            else:
                logger.warning("FFprobe: no se encontraron streams de audio")
                return False, "No hay streams de audio (ffprobe)"
        else:
            error_msg = (result.stderr or result.stdout or "Error desconocido")[:200]
            logger.warning("FFprobe FAIL: rc=%d, error=%s", result.returncode, error_msg)
            return False, f"FFprobe error: {error_msg}"
            
    except subprocess.TimeoutExpired:
        logger.warning("FFprobe timeout (>%.1fs)", RTMP_FFPROBE_TIMEOUT)
        return False, "Timeout en verificación ffprobe"
    except Exception as e:
        logger.exception("FFprobe EXCEPTION: %s", str(e))
        return False, f"Excepción ffprobe: {str(e)}"

def check_rtmp_audio_once(rtmp_url: str) -> tuple[bool, str]:
    """
    Intento único de decodificar audio con FFmpeg.
    """
    ffmpeg = verify_ffmpeg()
    if not ffmpeg:
        return False, "FFmpeg no encontrado (revisa FFMPEG_PATH y PATH del servicio)."

    # Comando optimizado para detección de audio
    cmd = [
        ffmpeg,
        "-hide_banner",
        "-nostats",
        "-loglevel", "warning",
        
        # Parámetros para mejor detección en streams RTMP
        "-probesize", "32M",
        "-analyzeduration", "10M",
        "-rw_timeout", "5000000",  # 5 segundos timeout para RTMP
        
        "-i", rtmp_url,
        
        # Intentar todas las pistas de audio disponibles
        "-vn",  # No video
        "-map", "0:a?",  # Cualquier pista de audio
        
        # Decodificar a formato conocido para asegurar procesamiento
        "-c:a", "pcm_s16le",
        
        # Tiempo de verificación
        "-t", str(RTMP_CHECK_T),
        "-f", "null", "-",
        
        # Salida de progreso
        "-progress", "pipe:1",
    ]

    t0 = time.time()
    try:
        logger.debug("RTMP/audio decode check: cmd=%s", cmd)

        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=RTMP_FFMPEG_TIMEOUT,
        )

        dt = time.time() - t0
        out = result.stdout or ""
        err = (result.stderr or "").lower()
        
        # Parsear progreso
        out_time_ms, total_size = _parse_progress(out)
        
        # También verificar si hay frames procesados (alternativa)
        frames_match = re.search(r"frame=\s*(\d+)", out)
        frames = int(frames_match.group(1)) if frames_match else 0
        
        # Buscar pistas de audio en la salida de error
        has_audio_stream = "audio:" in err or "stream #0:a" in err
        
        logger.debug(
            "RTMP/audio decode: rc=%s dt=%.2fs frames=%d out_time_ms=%s has_audio_stream=%s",
            result.returncode, dt, frames, out_time_ms, has_audio_stream
        )
        
        # Criterios de éxito (cualquiera de estos):
        # 1. Avanzó en el tiempo de salida
        # 2. Procesó frames de audio
        # 3. FFmpeg reportó streams de audio (incluso si no avanzó por silencio)
        success = (
            out_time_ms > 0 or 
            frames > 0 or 
            (result.returncode == 0 and has_audio_stream)
        )
        
        if success:
            # Determinar mensaje detallado
            if out_time_ms > 0:
                detail = f"Audio OK (decodificó {out_time_ms/1000:.1f}s)"
            elif frames > 0:
                detail = f"Audio OK (procesó {frames} frames)"
            else:
                detail = "Audio OK (stream detectado pero posiblemente silencioso)"
            return True, detail
        else:
            # Fallo - extraer información de error
            error_snippet = (err[:250] + "...") if len(err) > 250 else err
            if not error_snippet:
                error_snippet = out[:250] if out else "Sin detalles"
            return False, f"Audio FAIL (rc={result.returncode}) - {error_snippet}"

    except subprocess.TimeoutExpired:
        logger.warning("RTMP/audio decode: timeout (>%.1fs)", RTMP_FFMPEG_TIMEOUT)
        return False, "Timeout en decodificación de audio"
    except FileNotFoundError:
        logger.exception("RTMP/audio decode: FFmpeg no ejecutable")
        return False, "FFmpeg no ejecutable (permisos o ruta incorrecta)."
    except Exception:
        logger.exception("RTMP/audio decode: error inesperado")
        return False, "Error inesperado en decodificación de audio"

def check_rtmp_audio_enhanced(rtmp_url: str) -> tuple[bool, str]:
    """
    Verificación en dos pasos:
    1. Primero con ffprobe para detectar si hay streams de audio
    2. Luego intentar decodificar con ffmpeg
    """
    # Paso 1: Verificar con ffprobe
    probe_ok, probe_msg = check_rtmp_with_ffprobe(rtmp_url)
    
    # Si ffprobe no está disponible, continuamos con ffmpeg directamente
    if not probe_ok and "FFprobe no disponible" not in probe_msg and "no encontrado" not in probe_msg:
        logger.warning("FFprobe falló: %s", probe_msg)
        # Continuamos con ffmpeg por si acaso
    
    # Paso 2: Intentar decodificar con ffmpeg
    decode_ok, decode_msg = check_rtmp_audio_once(rtmp_url)
    
    if decode_ok:
        # Combinar mensajes si ambos tuvieron éxito
        if probe_ok and "FFprobe no disponible" not in probe_msg:
            return True, f"{probe_msg} | {decode_msg}"
        return True, decode_msg
    else:
        # Si ffprobe detectó audio pero ffmpeg no pudo decodificar
        if probe_ok and "FFprobe no disponible" not in probe_msg:
            return False, f"Stream detectado pero no decodificable: {decode_msg}"
        return False, decode_msg

def check_rtmp_audio(rtmp_url: str) -> tuple[bool, str]:
    """
    Versión principal con reintentos.
    Usa la verificación mejorada de dos pasos.
    """
    # Intento principal
    ok, msg = check_rtmp_audio_enhanced(rtmp_url)
    if ok:
        return True, msg

    # Reintentos rápidos si falla
    for attempt in range(RTMP_RETRIES):
        logger.debug("RTMP/audio: reintento %d/%d", attempt + 1, RTMP_RETRIES)
        time.sleep(RTMP_RETRY_DELAY)
        ok2, msg2 = check_rtmp_audio_enhanced(rtmp_url)
        if ok2:
            logger.debug("RTMP/audio: recuperó en reintento %d", attempt + 1)
            return True, f"Audio OK (reintento {attempt + 1} confirmó) | {msg2}"
        msg = msg2  # Conservar último fallo
    
    return False, msg

# ==========================================
# Monitor time-based (no spamea)
# ==========================================
def _human_duration_seconds(seconds: int) -> str:
    h = seconds // 3600
    m = (seconds % 3600) // 60
    s = seconds % 60
    return f"{h:02d}:{m:02d}:{s:02d}"

def monitor_rtmp_audio(stream_name: str, rtmp_url: str, cache_key: str) -> tuple[bool, str, dict]:
    """
    - DOWN solo si falla continuo > RTMP_DOWN_AFTER_SECONDS
    - RECOVERY solo si OK continuo > RTMP_UP_AFTER_SECONDS
    - Telegram solo en transiciones.
    """
    state = cache.get(cache_key) or {
        "status": "UP",               # UP/DOWN
        "fail_since": None,           # iso datetime del inicio de falla continua
        "ok_since": None,             # iso datetime del inicio de OK continuo
        "down_since": None,           # iso datetime desde que se marcó DOWN (para duración)
    }

    now = timezone.now()
    ok, msg = check_rtmp_audio(rtmp_url)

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
        f"🚨 <b>ALERTA: Stream RTMP Caído</b>\n\n"
        f"🎧 <b>Stream:</b> {escape(stream_name)}\n"
        f"🔗 <b>URL:</b> {escape(rtmp_url)}\n"
        f"⏰ <b>Hora:</b> {timezone.localtime().strftime('%Y-%m-%d %H:%M:%S')}\n"
        f"📊 <b>Detalle:</b> {escape(message)}\n\n"
        f"⚠️ Falla sostenida (> {RTMP_DOWN_AFTER_SECONDS}s). Verificar."
    )

def format_recovery(stream_name: str, rtmp_url: str, duration: str = "") -> str:
    msg = (
        f"✅ <b>RECUPERACIÓN: Stream RTMP Activo</b>\n\n"
        f"🎧 <b>Stream:</b> {escape(stream_name)}\n"
        f"🔗 <b>URL:</b> {escape(rtmp_url)}\n"
        f"⏰ <b>Hora:</b> {timezone.localtime().strftime('%Y-%m-d %H:%M:%S')}\n"
    )
    if duration:
        msg += f"⏳ <b>Tiempo marcado caído:</b> {escape(duration)}\n"
    msg += f"🎉 OK sostenido (> {RTMP_UP_AFTER_SECONDS}s)."
    return msg