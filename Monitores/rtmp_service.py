import os
import time
import logging
import subprocess
import requests
from pathlib import Path
from html import escape
from django.utils import timezone
import shutil
import requests
from Monitores.models import TelegramRecipient
logger = logging.getLogger(__name__)

def get_env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)
from django.utils import timezone

def _allowed_now(recipient) -> bool:
    now = timezone.localtime()
    dow = now.weekday()  # 0=lun
    allowed_days = {int(x.strip()) for x in recipient.days.split(",") if x.strip().isdigit()}
    if dow not in allowed_days:
        return False

    t = now.time()
    start = recipient.start_time
    end = recipient.end_time

    # ventana normal (ej 08:00-22:00)
    if start <= end:
        return start <= t <= end

    # ventana cruza medianoche (ej 22:00-06:00)
    return (t >= start) or (t <= end)

def verify_ffmpeg() -> str | None:
    # 1) ENV explícito
    env_path = os.environ.get("FFMPEG_PATH", "").strip()
    candidates = [env_path] if env_path else []

    # 2) PATH del proceso (lo correcto)
    which_path = shutil.which("ffmpeg")
    if which_path:
        candidates.append(which_path)

    # 3) Rutas comunes
    candidates += ["/usr/bin/ffmpeg", "/usr/local/bin/ffmpeg", "/bin/ffmpeg", "/snap/bin/ffmpeg"]

    # Logs estratégicos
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

import subprocess
import time

def check_rtmp_stream(rtmp_url: str):
    ffmpeg = verify_ffmpeg()
    if not ffmpeg:
        # Este mensaje es el que debe llegar a Telegram
        return False, "FFmpeg no encontrado (revisa FFMPEG_PATH y PATH del servicio)."

    cmd = [
        ffmpeg,
        "-hide_banner",
        "-nostats",
        "-i", rtmp_url,
        "-t", "0.5",
        "-f", "null",
        "-"
    ]

    t0 = time.time()
    try:
        logger.debug("RTMP check: ejecutando FFmpeg cmd=%s", cmd)

        result = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",   # CLAVE: evita UnicodeDecodeError
            timeout=8
        )

        dt = time.time() - t0
        stderr = (result.stderr or "")
        stderr_l = stderr.lower()

        logger.debug(
            "RTMP check: ffmpeg rc=%s dt=%.3fs stderr_head=%r",
            result.returncode,
            dt,
            stderr[:400]
        )

        # Indicadores de éxito (FFmpeg logró leer streams)
        success_indicators = [
            "input #0",
            "stream #0",
            "audio:",
            "video:",
        ]

        # Indicadores claros de error de conexión / stream caído
        error_indicators = [
            "cannot open connection",
            "i/o error",
            "error opening input",
            "connection timed out",
            "timed out",
            "failed to resolve hostname",
            "server returned",
            "404",
            "not found",
        ]

        has_success = any(s in stderr_l for s in success_indicators)
        has_error = any(e in stderr_l for e in error_indicators)

        if has_success and not has_error:
            return True, "Stream activo - FFmpeg conectó y detectó streams"

        # Caso negativo: devolvemos snippet útil (limitado)
        snippet = (stderr_l[:220] + "...") if len(stderr_l) > 220 else stderr_l
        return False, f"Stream inactivo - {snippet}"

    except FileNotFoundError:
        logger.exception(
            "RTMP check: FileNotFoundError - FFmpeg no ejecutable aunque verify_ffmpeg lo devolvió."
        )
        return False, "FFmpeg no ejecutable (permisos o ruta incorrecta)."

    except subprocess.TimeoutExpired:
        logger.warning("RTMP check: timeout FFmpeg (>8s)")
        return False, "Timeout en verificación RTMP"

    except Exception:
        logger.exception("RTMP check: error inesperado")
        return False, "Error inesperado en check_rtmp_stream (ver logs)."


def format_alert(stream_name: str, rtmp_url: str, message: str) -> str:
    return (
        f"🚨 <b>ALERTA: Stream RTMP Caído</b>\n\n"
        f"📹 <b>Stream:</b> {escape(stream_name)}\n"
        f"🔗 <b>URL:</b> {escape(rtmp_url)}\n"
        f"⏰ <b>Hora:</b> {timezone.localtime().strftime('%Y-%m-%d %H:%M:%S')}\n"
        f"📊 <b>Error:</b> {escape(message)}\n\n"
        f"⚠️ Verificar inmediatamente el stream"
    )

def format_recovery(stream_name: str, rtmp_url: str, duration: str = "") -> str:
    msg = (
        f"✅ <b>RECUPERACIÓN: Stream RTMP Activo</b>\n\n"
        f"📹 <b>Stream:</b> {escape(stream_name)}\n"
        f"🔗 <b>URL:</b> {escape(rtmp_url)}\n"
        f"⏰ <b>Hora:</b> {timezone.localtime().strftime('%Y-%m-%d %H:%M:%S')}\n"
    )
    if duration:
        msg += f"⏳ <b>Tiempo caído:</b> {escape(duration)}\n"
    
    msg += f"🎉 El stream se ha recuperado"
    return msg
