import os
import re
import time
import logging
from bs4 import BeautifulSoup
from django.utils import timezone
from django.db import connection
from core.models import Sims, ConsumoStarlink

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException

from sims import progress
from sims.scraper_logger import ScraperLogger, capture_screenshot

logger = logging.getLogger("scraper_axs")

def get_system_user_id():
    v = os.getenv("SCRAPER_USER_ID") or os.getenv("SYSTEM_USER_ID")
    if not v:
        return None
    try:
        n = int(v)
        return n if n > 0 else None
    except:
        return None

def extract_starlink_consumption(html_content):
    soup = BeautifulSoup(html_content, 'html.parser')
    gauge = soup.find('div', class_='gauge-center')
    if gauge:
        consumido = gauge.find('span', class_='consumido')
        unidad = gauge.find('span', class_='unidad')
        limite = gauge.find('span', class_='limite')
        
        consumo_val = consumido.get_text(strip=True) if consumido else "0"
        unidad_text = unidad.get_text(strip=True) if unidad else "GB"
        limite_text = limite.get_text(strip=True) if limite else ""
        
        m = re.search(r'\d+', limite_text)
        total_val = m.group(0) if m else "0"
        
        return {
            'consumo': float(consumo_val.replace(',', '.')),
            'unidad': unidad_text,
            'total': float(total_val),
        }
    return None

def save_consumo_axs(consumo_data, scraper_log=None):
    now_utc = timezone.now()
    now_local = timezone.localtime(now_utc)
    fecha = now_local.date()
    hora = now_local.time().replace(tzinfo=None)
    
    user_id = get_system_user_id()
    
    consumo_actual = consumo_data['consumo']
    limite = consumo_data['total']
    
    # Calcular el consumo diario restando del ultimo registro
    ultimo_registro = ConsumoStarlink.objects.order_by('-fecha', '-hora').first()
    
    consumo_diario = 0.0
    if ultimo_registro:
        diferencia = consumo_actual - ultimo_registro.consumo_acumulado
        if diferencia >= 0:
            consumo_diario = diferencia
        else:
            # Si el consumo actual es menor, significa que se reinicio el ciclo mensual
            consumo_diario = consumo_actual
    else:
        consumo_diario = consumo_actual
        
    # Guardar usando ORM (mas seguro y facil)
    nuevo_consumo = ConsumoStarlink(
        fecha=fecha,
        hora=hora,
        consumo_acumulado=consumo_actual,
        consumo_diario=consumo_diario,
        limite=limite,
        created_at=now_utc,
        updated_at=now_utc,
        created_by_id=user_id,
        updated_by_id=user_id
    )
    nuevo_consumo.save()
    
    msg = f"Guardado consumo antena Starlink: {consumo_diario:.2f} {consumo_data['unidad']} hoy. Acumulado: {consumo_actual} / {limite} {consumo_data['unidad']}."
    logger.info(msg)
    if scraper_log:
        scraper_log.log_step(f"Starlink", msg)

def run_axs(job_id=None, headless=True):
    progress.update(job_id, {"status": "running", "step": "Iniciando Scraper AXS", "progress": 0})
    scraper_log = ScraperLogger(job_id or 'unknown', 'AXS')
    driver = None
    
    try:
        # Credenciales de variables de entorno
        axs_user = os.getenv("AXS_USER")
        axs_pin = os.getenv("AXS_PIN")
        
        if not axs_user or not axs_pin:
            raise ValueError("Credenciales AXS_USER y AXS_PIN no encontradas en las variables de entorno.")

        scraper_log.log_step("Inicialización", "Iniciando proceso de recolección para AXS Starlink")
        progress.update(job_id, {"step": "Configurando navegador headless", "progress": 5})
        
        options = Options()
        if headless:
            options.add_argument('--headless')
        options.add_argument('--no-sandbox')
        options.add_argument('--disable-dev-shm-usage')
        
        candidatos = [
            "/snap/firefox/current/usr/lib/firefox/firefox",
            "/usr/lib/firefox/firefox",
        ]
        for p in candidatos:
            if os.path.isfile(p) and os.access(p, os.X_OK):
                options.binary_location = p
                logger.info(f"Found Firefox binary at: {p}")
                break
        
        local_tmp = os.path.join(os.path.expanduser("~"), 'scraper_tmp')
        os.makedirs(local_tmp, exist_ok=True)
        env = os.environ.copy()
        env["TMPDIR"] = local_tmp
        env["HOME"] = os.environ.get("HOME", "/tmp")
        if headless:
            env["MOZ_HEADLESS"] = "1"
            env.pop("DISPLAY", None)
        
        try:
            from selenium.webdriver.firefox.service import Service
            service = Service(executable_path="/snap/bin/geckodriver", log_path="/srv/django/BOLINET_TEC/logs/geckodriver_axs.log", env=env)
            driver = webdriver.Firefox(options=options, service=service)
        except Exception as e:
            # Fallback en caso de que la ruta o el log del server fallen localmente
            logger.warning(f"Usando fallback init: {e}")
            driver = webdriver.Firefox(options=options)
        driver.set_window_size(1280, 1024)
        wait = WebDriverWait(driver, 20)
        
        progress.update(job_id, {"step": "Navegando al login de AXS", "progress": 15})
        driver.get("https://misservicios.axsbolivia.com:61443/login")
        
        progress.update(job_id, {"step": "Ingresando credenciales", "progress": 30})
        
        # Username / ID Cliente
        user_input = wait.until(EC.element_to_be_clickable((By.XPATH, '//*[@id="mat-input-4"]')))
        user_input.clear()
        user_input.send_keys(axs_user)
        
        # Password / PIN
        pin_input = wait.until(EC.element_to_be_clickable((By.XPATH, '//*[@id="mat-input-5"]')))
        pin_input.clear()
        pin_input.send_keys(axs_pin)
        
        # Login button
        btn_login = wait.until(EC.element_to_be_clickable((By.XPATH, '/html/body/app-root/app-login/div/div/mat-tab-group/div/mat-tab-body[1]/div/form/button/span[4]')))
        btn_login.click()
        
        progress.update(job_id, {"step": "Esperando panel principal", "progress": 45})
        time.sleep(8) # Dar tiempo a que el login finalice y cargue el dashboard
        
        progress.update(job_id, {"step": "Navegando a Starlink", "progress": 60})
        # Starlink menu item
        starlink_menu = wait.until(EC.element_to_be_clickable((By.XPATH, '/html/body/app-root/app-shell/div/mat-sidenav-container/mat-sidenav/div/app-sidenav/mat-nav-list/a[4]')))
        starlink_menu.click()
        
        progress.update(job_id, {"step": "Esperando datos de consumo", "progress": 75})
        time.sleep(5) # Esperar a que cargue la vista de consumo
        
        # Opcional: esperar a que aparezca el gauge
        try:
            wait.until(EC.presence_of_element_located((By.CLASS_NAME, "gauge-center")))
        except TimeoutException:
            scraper_log.log_step("Aviso", "El medidor gauge-center tardo en cargar o no se encontro.", level="WARNING")
        
        html_content = driver.page_source
        
        progress.update(job_id, {"step": "Extrayendo consumo", "progress": 85})
        data = extract_starlink_consumption(html_content)
        
        if data:
            scraper_log.log_step("Datos", f"Consumo detectado: {data['consumo']} {data['unidad']} (Total: {data['total']})")
            
            save_consumo_axs(data, scraper_log)
                
            progress.update(job_id, {"step": "Completado", "progress": 100, "status": "done"})
            scraper_log.log_step("Fin", "Proceso completado exitosamente")
        else:
            raise Exception("No se pudo extraer el consumo del HTML. La estructura podria haber cambiado o los XPATHs de navegacion fallaron.")

    except Exception as e:
        logger.exception("Error en scraper AXS: %s", e)
        progress.update(job_id, {"status": "error", "error": str(e)})
        if scraper_log:
            scraper_log.log_item_error("Global", e, None)
            
            # Captura de pantalla en caso de error si estamos en modo dev
            if driver:
                try:
                    import base64
                    screenshot_b64 = driver.get_screenshot_as_base64()
                    progress.update(job_id, {"screenshot": screenshot_b64, "dev_view": True})
                except:
                    pass
    finally:
        if driver:
            driver.quit()
