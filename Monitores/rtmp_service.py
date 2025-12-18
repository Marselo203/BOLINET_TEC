import os
import time
import logging
import subprocess
import requests
from pathlib import Path
from html import escape
from django.utils import timezone

logger = logging.getLogger(__name__)

def get_env(name: str, default: str = "") -> str:
    return os.environ.get(name, default)

def verify_ffmpeg() -> str | None:
    # Prioridad: ENV -> rutas comunes
    candidates = [
        get_env("FFMPEG_PATH", ""),
        "/usr/bin/ffmpeg",
        "/usr/local/bin/ffmpeg",
        "/bin/ffmpeg",
    ]
    for p in candidates:
        if not p:
            continue
        pp = Path(p)
        if pp.is_file() and os.access(str(pp), os.X_OK):
            return str(pp)
    return None

def send_telegram_message(message: str) -> bool:
    if get_env("TG_ENABLED", "0") != "1":
        return False

    bot_token = get_env("TG_BOT_TOKEN", "")
    chat_id = get_env("TG_CHAT_ID", "")

    if not bot_token or not chat_id:
        logger.error("Telegram habilitado pero falta TG_BOT_TOKEN o TG_CHAT_ID.")
        return False

    try:
        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        payload = {"chat_id": chat_id, "text": message, "parse_mode": "HTML"}
        r = requests.post(url, json=payload, timeout=10)
        if r.status_code == 200:
            return True
        logger.error("Telegram error %s: %s", r.status_code, r.text)
        return False
    except Exception as e:
        logger.error("Telegram exception: %s", str(e))
        return False

def check_rtmp_stream(rtmp_url: str):
    ffmpeg = verify_ffmpeg()
    if not ffmpeg:
        return False, "FFmpeg no encontrado (revisa FFMPEG_PATH y PATH del servicio)."

    try:
        cmd = [
            ffmpeg,
            "-hide_banner",
            "-nostats",
            "-i", rtmp_url,
            "-t", "0.5",
            "-f", "null",
            "-"
        ]

        result = subprocess.run(
    cmd,
    capture_output=True,
    text=True,
    encoding="utf-8",
    errors="replace",   # <-- CLAVE: evita el UnicodeDecodeError
    timeout=8
)
        stderr = (result.stderr or "").lower()


        success_indicators = ["input #0", "stream #0", "audio:", "video:"]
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

        has_success = any(s in stderr for s in success_indicators)
        has_error = any(e in stderr for e in error_indicators)

        if has_success and not has_error:
            return True, "Stream activo - FFmpeg conectó y detectó streams"

        snippet = (stderr[:220] + "...") if len(stderr) > 220 else stderr
        return False, f"Stream inactivo - {snippet}"

    except subprocess.TimeoutExpired:
        return False, "Timeout en verificación RTMP"
    except Exception as e:
        return False, f"Error inesperado: {str(e)}"

def format_alert(stream_name: str, rtmp_url: str, message: str) -> str:
    return (
        f"🚨 <b>ALERTA: Stream RTMP Caído</b>\n\n"
        f"📹 <b>Stream:</b> {escape(stream_name)}\n"
        f"🔗 <b>URL:</b> {escape(rtmp_url)}\n"
        f"⏰ <b>Hora:</b> {timezone.localtime().strftime('%Y-%m-%d %H:%M:%S')}\n"
        f"📊 <b>Error:</b> {escape(message)}\n\n"
        f"⚠️ Verificar inmediatamente el stream"
    )

def format_recovery(stream_name: str, rtmp_url: str) -> str:
    return (
        f"✅ <b>RECUPERACIÓN: Stream RTMP Activo</b>\n\n"
        f"📹 <b>Stream:</b> {escape(stream_name)}\n"
        f"🔗 <b>URL:</b> {escape(rtmp_url)}\n"
        f"⏰ <b>Hora:</b> {timezone.localtime().strftime('%Y-%m-%d %H:%M:%S')}\n"
        f"🎉 El stream se ha recuperado"
    )
