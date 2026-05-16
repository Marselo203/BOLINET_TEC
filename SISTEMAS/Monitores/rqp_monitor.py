# rtmp_health_api.py
from flask import Flask, jsonify
import subprocess
import time
import logging
import shutil
import requests
import threading
from datetime import datetime

app = Flask(__name__)

# Configuración básica de logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

# Configuración - MODIFICA ESTOS VALORES
RTMP_URLS = {
    "stream_principal": "rtmp://91.199.82.244/live/3035cea9-80ce-4f04-806f-a0bfb38102ea"
}

# Configuración de Telegram - RELLENA CON TUS DATOS
TELEGRAM_CONFIG = {
    "bot_token": "8577015564:AAGuXjaXUy2ul8xSpBxzs2_PCDhhp98YHcs",  # Ej: "1234567890:ABCdefGHIjkLMNoPQRstUVwxyz"
    "chat_id": "8431910495",      # Ej: "123456789" o "-1001234567890" para grupos
    "enabled": True  # Cambiar a False para desactivar notificaciones
}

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

def send_telegram_message(message):
    """Envía mensaje a través de Telegram Bot"""
    if not TELEGRAM_CONFIG["enabled"]:
        logging.warning("Notificaciones de Telegram desactivadas")
        return False
    
    try:
        url = f"https://api.telegram.org/bot{TELEGRAM_CONFIG['bot_token']}/sendMessage"
        
        payload = {
            "chat_id": TELEGRAM_CONFIG["chat_id"],
            "text": message,
            "parse_mode": "HTML"
        }
        
        response = requests.post(url, json=payload, timeout=10)
        
        if response.status_code == 200:
            logging.info("✅ Mensaje de Telegram enviado exitosamente")
            return True
        else:
            logging.error(f"❌ Error enviando Telegram: {response.status_code} - {response.text}")
            return False
            
    except Exception as e:
        logging.error(f"❌ Excepción enviando Telegram: {str(e)}")
        return False

# Configuración global
FFMPEG_PATH = "ffmpeg"  # Default fallback

def check_rtmp_stream(rtmp_url):
    """Verifica usando FFmpeg"""
    try:
        cmd = [
            FFMPEG_PATH,
            '-i', rtmp_url,
            '-t', '0.5',
            '-f', 'null',
            '-'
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
            
    except FileNotFoundError:
        return False, f"Error: No se encontró el ejecutable FFmpeg en: {FFMPEG_PATH}"
    except subprocess.TimeoutExpired:
        return False, "Timeout en verificación RTMP"
    except Exception as e:
        return False, f"Error inesperado: {str(e)}"

def monitor_stream():
    """Función que se ejecuta cada 5 segundos para verificar el stream"""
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

def verify_ffmpeg():
    """Verifica que FFmpeg esté disponible y actualiza la ruta global"""
    global FFMPEG_PATH
    
    candidates = [
        shutil.which("ffmpeg"),
        '/usr/bin/ffmpeg',
        '/usr/local/bin/ffmpeg',
        '/bin/ffmpeg'
    ]
    
    ffmpeg_path = None
    checked_paths = []

    for path in candidates:
        if not path:
            continue
        
        # Clean path
        path = str(path).strip()
        checked_paths.append(path)

        if shutil.which(path):  # Verifica si el archivo existe y es ejecutable
            ffmpeg_path = path
            break
    
    if not ffmpeg_path:
        logging.error(f"❌ FFmpeg no encontrado en el sistema ENV. Rutas verificadas: {checked_paths}")
        return False
        
    FFMPEG_PATH = ffmpeg_path
    logging.info(f"✅ FFmpeg encontrado en: {ffmpeg_path}")
    return True

def start_monitor():
    """Inicia el monitor en un hilo separado"""
    if not verify_ffmpeg():
        logging.error("No se puede iniciar el monitor - FFmpeg no disponible")
        return
    
    # Verificar configuración de Telegram
    if TELEGRAM_CONFIG["enabled"]:
        if TELEGRAM_CONFIG["bot_token"] == "8577015564:AAGuXjaXUy2ul8xSpBxzs2_PCDhhp98YHcs" or TELEGRAM_CONFIG["chat_id"] == "8431910495":
            logging.warning("⚠️ Configuración de Telegram no completada - Las notificaciones no funcionarán")
        else:
            # Test de Telegram
            test_msg = "🔔 <b>RTMP Monitor Iniciado</b>\n\nSistema de monitoreo activado correctamente."
            if send_telegram_message(test_msg):
                logging.info("✅ Configuración de Telegram verificada")
            else:
                logging.error("❌ Error en configuración de Telegram")
    
    # Iniciar hilo de monitoreo
    monitor_thread = threading.Thread(target=monitor_stream, daemon=True)
    monitor_thread.start()
    logging.info("🚀 Monitor de RTMP iniciado - Verificando cada 5 segundos")

# Endpoints de la API Flask
@app.route('/health/<stream_name>')
def health_check(stream_name):
    if stream_name in RTMP_URLS:
        is_healthy, message = check_rtmp_stream(RTMP_URLS[stream_name])
        status = 200 if is_healthy else 503
        return jsonify({
            "stream": stream_name,
            "status": "healthy" if is_healthy else "down",
            "message": message,
            "timestamp": datetime.now().isoformat()
        }), status
    else:
        return jsonify({"error": "Stream not found"}), 404

@app.route('/health')
def health_all():
    results = {}
    for name, url in RTMP_URLS.items():
        is_healthy, message = check_rtmp_stream(url)
        results[name] = {
            "status": "healthy" if is_healthy else "down",
            "message": message
        }
    
    all_healthy = all(result["status"] == "healthy" for result in results.values())
    status_code = 200 if all_healthy else 503
    
    return jsonify({
        "overall": "healthy" if all_healthy else "degraded",
        "streams": results,
        "timestamp": datetime.now().isoformat()
    }), status_code

@app.route('/status')
def system_status_endpoint():
    """Endpoint para ver el estado del sistema de monitoreo"""
    with status_lock:
        status_copy = system_status.copy()
    
    # Calcular estadísticas
    if status_copy["total_checks"] > 0:
        success_rate = (status_copy["successful_checks"] / status_copy["total_checks"]) * 100
    else:
        success_rate = 0
    
    status_copy["success_rate"] = f"{success_rate:.2f}%"
    status_copy["telegram_enabled"] = TELEGRAM_CONFIG["enabled"]
    
    return jsonify(status_copy)

@app.route('/test-notification')
def test_notification():
    """Endpoint para probar las notificaciones de Telegram"""
    test_message = (
        "🧪 <b>TEST de Notificación</b>\n\n"
        "Este es un mensaje de prueba del sistema de monitoreo RTMP.\n"
        "✅ Si recibes esto, la configuración de Telegram es correcta.\n\n"
        f"⏰ Hora: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"
    )
    
    if send_telegram_message(test_message):
        return jsonify({"status": "success", "message": "Notificación de prueba enviada"})
    else:
        return jsonify({"status": "error", "message": "Error enviando notificación"}), 500

@app.route('/')
def index():
    return """
    <html>
        <head><title>RTMP Health Monitor</title></head>
        <body>
            <h1>🎥 RTMP Health Monitor</h1>
            <p><strong>Sistema de monitoreo activo - Verificando cada 5 segundos</strong></p>
            
            <h2>Endpoints disponibles:</h2>
            <ul>
                <li><a href="/health">/health - Estado de todos los streams</a></li>
                <li><a href="/health/stream_principal">/health/stream_principal - Stream principal</a></li>
                <li><a href="/status">/status - Estado del sistema de monitoreo</a></li>
                <li><a href="/test-notification">/test-notification - Probar notificación Telegram</a></li>
            </ul>
            
            <h2>Configuración:</h2>
            <p>Telegram: {}</p>
            <p>URLs monitoreadas: {}</p>
        </body>
    </html>
    """.format(
        "✅ Activado" if TELEGRAM_CONFIG["enabled"] else "❌ Desactivado",
        ", ".join(RTMP_URLS.keys())
    )

if __name__ == '__main__':
    # Iniciar el sistema de monitoreo
    start_monitor()
    
    # Iniciar servidor Flask
    logging.info("🌐 Iniciando servidor Flask en http://0.0.0.0:5000")
    app.run(host='0.0.0.0', port=5000, debug=False, use_reloader=False)