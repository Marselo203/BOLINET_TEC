# sims/scraperENTEL.py
# -*- coding: utf-8 -*-
import io
import time
import re
from pathlib import Path
import os
import base64
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.firefox.service import Service

from typing import Optional, Tuple, List
from selenium.common.exceptions import (
    ElementClickInterceptedException,
    StaleElementReferenceException,
    TimeoutException,
    NoSuchElementException,
)
import logging

from selenium.webdriver.common.keys import Keys
from sims import progress
from sims.scraper_logger import ScraperLogger, capture_screenshot, capture_page_source
import traceback
import json
import copy
from dateutil import parser as dtparser
from selenium.webdriver.firefox.service import Service
from selenium.webdriver.firefox.options import Options
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import numpy as np
from PIL import Image, ImageOps
import cv2  # opencv-python-headless
import pytesseract
import django
from core.models import Sims
from selenium.webdriver.common.by import By
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.support.ui import WebDriverWait
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.firefox.options import Options as FirefoxOptions
from selenium.webdriver.support.ui import WebDriverWait, Select
from selenium.webdriver.support import expected_conditions as EC
import math
from django.db import connection, transaction
from django.utils import timezone
from datetime import datetime, timedelta
# sims/scraper.py (agrega import y constantes)
from urllib.parse import urlparse  # <= nuevo
from django.conf import settings

# Xvfb support for visual mode
try:
    from pyvirtualdisplay import Display
    XVFB_AVAILABLE = True
except ImportError:
    Display = None
    XVFB_AVAILABLE = False
    logger = logging.getLogger(__name__)
    logger.warning("pyvirtualdisplay not available. Visual mode will be disabled.")

pytesseract.pytesseract.tesseract_cmd = "/usr/bin/tesseract"
DEFAULT_ENTEL_URL = "https://micuenta.entel.bo/"
ENTEL_ALLOWED_HOSTS = {"micuenta.entel.bo", "www.micuenta.entel.bo"}
# sims/scraper.py (añade cerca del top)
ENTEL_URL_DEFAULT = os.getenv("ENTEL_URL", "https://micuenta.entel.bo/")
SELENIUM_REMOTE_URL = os.getenv("SELENIUM_REMOTE_URL", "http://selenium-hub:4444/wd/hub")

from sims.logging_config import get_logger

MEDIA_DIR = Path(settings.MEDIA_ROOT) / "sims"
MEDIA_DIR.mkdir(parents=True, exist_ok=True)

# Use centralized logger for ENTEL
logger = get_logger("scraper_entel", "scraper_entel.log")


def _resolve_entel_url(raw: Optional[str]) -> str:
    """
    Devuelve una URL válida de ENTEL. Prioridad:
      1) 'raw' si apunta a host permitido
      2) ENTEL_URL (env var)
      3) DEFAULT_ENTEL_URL
    """
    cand = (raw or os.getenv("ENTEL_URL") or DEFAULT_ENTEL_URL).strip()
    try:
        host = urlparse(cand).hostname or ""
        if host not in ENTEL_ALLOWED_HOSTS:
            return DEFAULT_ENTEL_URL
        # normaliza slash final
        if not cand.endswith("/"):
            cand += "/"
        return cand
    except Exception:
        return DEFAULT_ENTEL_URL

# ========== VISUAL MODE: Screenshot Helpers ==========
_last_screenshot_time = 0.0  # Throttle screenshots

def _capture_and_send_screenshot(driver: WebDriver, job_id: Optional[str], step_name: str, force: bool = False):
    """
    Capture screenshot from driver, compress, and send to frontend via progress.
    
    Args:
        driver: Selenium WebDriver instance
        job_id: Job ID for progress tracking
        step_name: Descriptive name of current step
        force: If True, bypass throttling
    """
    global _last_screenshot_time
    
    if not job_id:
        return
    
    # Throttle: max 1 screenshot per second (unless forced)
    now = time.time()
    if not force and (now - _last_screenshot_time) < 1.0:
        return
    
    try:
        # Capture screenshot as PNG bytes
        png_bytes = driver.get_screenshot_as_png()
        
        # Compress and resize using PIL
        img = Image.open(io.BytesIO(png_bytes))
        
        # Resize to max 1280x720 (preserve aspect ratio)
        img.thumbnail((1280, 720), Image.Resampling.LANCZOS)
        
        # Convert to JPEG with compression
        buffer = io.BytesIO()
        img.convert('RGB').save(buffer, format='JPEG', quality=75, optimize=True)
        jpeg_bytes = buffer.getvalue()
        
        # Encode to base64
        screenshot_b64 = base64.b64encode(jpeg_bytes).decode('utf-8')
        
        # Send via progress WebSocket
        progress.update(job_id, {
            "screenshot": screenshot_b64,
            "screenshot_step": step_name,
            "screenshot_size": len(jpeg_bytes)
        })
        
        _last_screenshot_time = now
        logger.debug(f"Screenshot captured for step '{step_name}' ({len(jpeg_bytes)} bytes)")
        
    except Exception as e:
        logger.warning(f"Failed to capture/send screenshot for '{step_name}': {e}")


def _insert_consumo(id_sims: int, unidad: str, consumo: str, fecha_exp=None):
    now = datetime.now()
    fecha = now.date()
    hora = now.time()

    unidad = (unidad or "MB").upper()
    if unidad not in ("MB", "BS"):
        unidad = "MB"

    consumo_txt = str(consumo) if consumo is not None else ""

    sql = """
        INSERT INTO consumos (fecha, hora, id_sims, unidad, consumo, activo, created_at, updated_at)
        VALUES (%s, %s, %s, %s, %s, TRUE, %s, %s)
    """
    params = [fecha, hora, int(id_sims), unidad, consumo_txt, now, now]
    logger.info("INSERT consumos params=%s", params)

    try:
        with transaction.atomic():
            with connection.cursor() as cur:
                cur.execute(sql, params)
                logger.info("INSERT consumos rowcount=%s", getattr(cur, "rowcount", None))
    except Exception as e:
        logger.exception("Fallo INSERT en consumos: %s", e)
        raise
def _wait(driver, timeout=8):
    return WebDriverWait(
        driver, timeout,
        poll_frequency=0.12,
        ignored_exceptions=(StaleElementReferenceException, ElementClickInterceptedException)
    )
def read_plan_text_fast(driver: WebDriver, instancia: str) -> str:
    tr = find_row_for_instancia_fast(driver, instancia)
    if not tr:
        return ''
    try:
        td3 = tr.find_element(By.XPATH, './td[3]')
        txt = (td3.text or '').strip()
        if txt:
            return txt
        # fallback: busca GIGAPLAN en la fila
        if tr.text and 'GIGAPLAN' in tr.text.upper():
            return 'GIGAPLAN'
    except Exception:
        pass
    return ''

def _report(job_id, **payload):
    if job_id:
        progress.update(job_id, payload)
def _digits_xpath(text_expr: str) -> str:
    # deja solo 0-9 del texto del nodo
    return f"translate({text_expr}, ' +-.()[]abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ', '')"

def find_row_for_instancia_fast(driver: WebDriver, instancia: str, rows_xpath='//*[@id=\"subTable\"]/tr'):
    target = re.sub(r'\D+', '', instancia or '')
    if not target:
        return None
    # Busca tr cuyo ANY td contenga target como sufijo o match completo en su versión "sólo dígitos"
    xp = f"{rows_xpath}[.//td[contains({_digits_xpath('normalize-space(.)')}, '{target}')]]"
    try:
        return _wait(driver, 6).until(EC.presence_of_element_located((By.XPATH, xp)))
    except Exception:
        return None

def _digits(s: str) -> str:
    """Solo dígitos; útil para comparar MSISDN con/si prefijos, espacios o guiones."""
    return re.sub(r'\D+', '', s or '')

    # Si el menú está en un iframe, intentar fallback
    def _try_click_in_iframes():
        frames = driver.find_elements(By.TAG_NAME, 'iframe')
        for fr in frames:
            try:
                driver.switch_to.default_content()
                driver.switch_to.frame(fr)
                WebDriverWait(driver, 3).until(
                    EC.presence_of_element_located((By.XPATH, menu_container))
                )
                return True
            except Exception:
                continue
        driver.switch_to.default_content()
        return False

    # Verifica si el contenedor existe en este contexto; si no, prueba iframes
    try:
        driver.find_element(By.XPATH, menu_container)
    except Exception:
        if not _try_click_in_iframes():
            raise TimeoutException("No se encontró subscriberSideMenu (ni en iframes)")

    # Abre el li[4] si está colapsado
    try:
        parent = driver.find_element(By.XPATH, parent_li)
        toggle = driver.find_element(By.XPATH, parent_toggle)
        driver.execute_script("arguments[0].scrollIntoView({block:'center'});", toggle)
        # Si hay aria-expanded / class 'collapsed', clic para expandir
        expanded = (toggle.get_attribute("aria-expanded") or "").lower()
        classes = toggle.get_attribute("class") or ""
        if expanded in ("false", "") or "collapsed" in classes:
            try:
                toggle.click()
            except Exception:
                driver.execute_script("arguments[0].click();", toggle)
        # Espera a que exista el UL interno
        WebDriverWait(driver, 6).until(
            EC.presence_of_element_located((By.XPATH, parent_li + "/ul"))
        )
    except Exception:
        # Si falla, prueba abrir con JS directamente
        try:
            t = driver.find_element(By.XPATH, parent_toggle)
            driver.execute_script("arguments[0].click();", t)
            WebDriverWait(driver, 6).until(
                EC.presence_of_element_located((By.XPATH, parent_li + "/ul"))
            )
        except Exception as e:
            raise TimeoutException(f"No pude expandir el li[4]: {e}")

    # Click a la opción concreta (span) con scroll + JS si hace falta
    target_candidates = [
        item_xpath,
        # alternativas por texto (por si cambia el índice)
        "//ul[ancestor::li[@id='subscriberSideMenu' or @id='subscriberSideMenu' or @*]]//a[span[contains(.,'Balance') or contains(.,'Saldo') or contains(.,'Detalle')]]/span",
        "//a/span[contains(normalize-space(),'Balance') or contains(normalize-space(),'Saldo') or contains(normalize-space(),'Detalle')]",
    ]
    last_err = None
    for xp in target_candidates:
        try:
            el = WebDriverWait(driver, 4).until(
                EC.element_to_be_clickable((By.XPATH, xp))
            )
            driver.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
            time.sleep(0.1)
            try:
                el.click()
            except Exception:
                driver.execute_script("arguments[0].click();", el)
            time.sleep(0.8)
            return
        except Exception as e:
            last_err = e
            # intenta lo mismo dentro de iframes, por si cambió el contexto tras expandir
            if _try_click_in_iframes():
                try:
                    el = WebDriverWait(driver, 3).until(
                        EC.element_to_be_clickable((By.XPATH, xp))
                    )
                    driver.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
                    try:
                        el.click()
                    except Exception:
                        driver.execute_script("arguments[0].click();", el)
                    time.sleep(0.8)
                    driver.switch_to.default_content()
                    return
                except Exception as e2:
                    last_err = e2
                    driver.switch_to.default_content()
                    continue
            driver.switch_to.default_content()
            continue
    raise TimeoutException(f"No pude hacer click en el submenú de balance: {last_err}")
def find_row_for_instancia_robust(driver: WebDriver, instancia: str, rows_xpath: str = '//*[@id="subTable"]/tr'):
    """
    Busca la <tr> que contiene 'instancia' usando comparación por dígitos.
    Acepta coincidencia completa o sufijo (p.ej., celda '+591 72037532' vs '72037532').
    """
    target = _digits(instancia)
    if not target:
        return None
    rows = driver.find_elements(By.XPATH, rows_xpath)
    for tr in rows:
        tds = tr.find_elements(By.XPATH, './td')
        for td in tds:
            d = _digits(td.text)
            if not d:
                continue
            if d == target or d.endswith(target) or target.endswith(d):
                return tr
    return None
def wait_rows_stable(driver: WebDriver, rows_xpath: str, timeout: int = 8, stable_ms: int = 350):
    end = time.time() + timeout
    last_cnt, last_change = -1, time.time()
    while time.time() < end:
        rows = driver.find_elements(By.XPATH, rows_xpath)
        cnt = len(rows)
        if cnt > 0:
            if cnt != last_cnt:
                last_cnt = cnt
                last_change = time.time()
            else:
                if (time.time() - last_change) * 1000 >= stable_ms:
                    return cnt
        # micro espera acorde al poll del wait factory
        time.sleep(0.12)
    raise TimeoutException("wait_rows_stable: subtabla no se estabilizó")

def read_plan_text_hybrid(driver: WebDriver, instancia: str, timeout: int = 12) -> str:
    """
    1) Espera filas + loader oculto
    2) Polling de td[3] de la 1ª fila
    3) Si sigue vacío, lee td[3] de la fila que matchea la instancia (comparando dígitos)
    4) Fallback: si alguna celda dice 'GIGAPLAN', devuelve 'GIGAPLAN'
    """
    ROWS_XP = '//*[@id="subTable"]/tr'
    CELL3_FIRST = '//*[@id="subTable"]/tr[1]/td[3]'

    wait_loader_gone(driver)
    try:
        wait_rows_stable(driver, ROWS_XP, timeout=timeout, stable_ms=600)
    except TimeoutException:
        # último intento: presencia simple
        wait_rows_present = WebDriverWait(driver, timeout).until(
            EC.presence_of_element_located((By.XPATH, ROWS_XP))
        )

    end = time.time() + timeout

    # 2) primer intento: td[3] 1ª fila
    while time.time() < end:
        try:
            cell = driver.find_element(By.XPATH, CELL3_FIRST)
            val = (cell.text or '').strip()
            if val:
                return val
        except Exception:
            pass
        

    # 3) fila por instancia
    tr = find_row_for_instancia_robust(driver, instancia, rows_xpath=ROWS_XP)
    if tr is not None:
        try:
            val = tr.find_element(By.XPATH, './td[3]').text.strip()
            if val:
                return val
            # 4) fallback: buscar 'GIGAPLAN' en cualquier celda de esa fila
            for td in tr.find_elements(By.XPATH, './td'):
                if 'GIGAPLAN' in (td.text or '').upper():
                    return 'GIGAPLAN'
        except Exception:
            pass

    # 4) fallback final: 1ª fila, buscar GIGAPLAN en cualquier td
    try:
        for td in driver.find_elements(By.XPATH, '//*[@id="subTable"]/tr[1]/td'):
            if 'GIGAPLAN' in (td.text or '').upper():
                return 'GIGAPLAN'
    except Exception:
        pass

    return ''
def safe_click_xpath(driver: WebDriver, xpath: str, timeout: int = 20, retries: int = 3, pause_after: float = 2.0):
    last_err = None
    for _ in range(retries):
        try:
            el = _wait_clickable(driver, xpath, timeout=timeout)
            driver.execute_script("arguments[0].scrollIntoView({block:'center', inline:'center'});", el)
            time.sleep(0.1)
            el.click()
            if pause_after: time.sleep(pause_after)
            return
        except ElementClickInterceptedException as e:
            last_err = e
            try:
                el = _wait_present(driver, xpath, timeout=2)
                driver.execute_script("arguments[0].click();", el)
                if pause_after: time.sleep(pause_after)
                return
            except Exception as e2:
                last_err = e2
                time.sleep(0.3)
        except StaleElementReferenceException as e:
            last_err = e
            
    raise last_err or RuntimeError(f"safe_click_xpath: no se pudo clickear {xpath}")
def safe_click_element(driver: WebDriver, el, retries: int = 3, pause_after: float = 2.0):
    last_err = None
    for _ in range(retries):
        try:
            driver.execute_script("arguments[0].scrollIntoView({block:'center',inline:'center'});", el)
            time.sleep(0.1)
            el.click()
            if pause_after: time.sleep(pause_after)
            return
        except ElementClickInterceptedException as e:
            last_err = e
            try:
                driver.execute_script("arguments[0].click();", el)
                if pause_after: time.sleep(pause_after)
                return
            except Exception as e2:
                last_err = e2
                time.sleep(0.3)
        except StaleElementReferenceException as e:
            last_err = e
            time.sleep(0.2)
    raise last_err or RuntimeError("safe_click_element: no se pudo clickear")
def _jsonable(v):
    """Normaliza a tipos JSON (str/int/float/bool/None)."""
    # evita numpy types, datetimes, etc.
    try:
        import numpy as np
        if isinstance(v, (np.integer,)):
            return int(v)
        if isinstance(v, (np.floating,)):
            return float(v)
    except Exception:
        pass
    from datetime import datetime, date
    if isinstance(v, (datetime, date)):
        return v.isoformat()
    return v

def _row_dict(**kwargs):
    # fuerza claves esperadas y asegura JSON-able
    keys = ("instancia","plan","fecha_exp","days_left","ok","soon","error")
    d = {k: _jsonable(kwargs.get(k)) for k in keys}
    # opcional: marca expired para tu UI
    if d["ok"] is False:
        d["expired"] = True
    return d
# ---------------- Selenium REMOTO ----------------
def _setup_driver(headless: bool = True, visual_mode: bool = False):
    """
    Setup Firefox WebDriver with optional Xvfb virtual display for visual mode.
    
    Args:
        headless: If True, run in headless mode (no display needed)
        visual_mode: If True, use Xvfb virtual display for screenshots (overrides headless)
    
    Returns:
        tuple: (driver, display) where display is Display object or None
    """
    logger.info(f"Setting up Firefox driver. Headless={headless}, VisualMode={visual_mode}")
    
    display = None
    
    # Visual mode: start Xvfb virtual display
    if visual_mode:
        if not XVFB_AVAILABLE:
            logger.error("Visual mode requested but pyvirtualdisplay not available. Falling back to headless.")
            visual_mode = False
        else:
            try:
                logger.info("Starting Xvfb virtual display for visual mode...")
                display = Display(visible=False, size=(1920, 1080))
                display.start()
                logger.info(f"Xvfb started on DISPLAY={display.display}")
                # Force non-headless mode when using visual mode
                headless = False
            except Exception as e:
                logger.error(f"Failed to start Xvfb: {e}. Falling back to headless mode.")
                visual_mode = False
                headless = True
    
    opts = Options()

    if headless:
        opts.add_argument("--headless")
    
    candidatos = [
        "/snap/firefox/current/usr/lib/firefox/firefox",
        "/usr/lib/firefox/firefox",
    ]

    for p in candidatos:
        if os.path.isfile(p) and os.access(p, os.X_OK):
            logger.info(f"Found Firefox binary at: {p}")
            opts.binary_location = p
            break
    else:
        logger.error("No valid Firefox binary found in candidate paths.")
        if display:
            display.stop()
        raise RuntimeError("No encuentro el binario REAL de Firefox. Revisa rutas de Firefox.")

    # Fuerza geckodriver del snap (el que tienes en tu sistema)
    gecko_path = "/snap/bin/geckodriver"
    if not os.path.exists(gecko_path):
        logger.error(f"Geckodriver not found at {gecko_path}")
    
    log_path = "/srv/django/BOLINET_TEC/logs/geckodriver_entel.log"
    
    # Define local TMPDIR in HOME to allow Snap Firefox access (it cannot read /srv/...)
    local_tmp = os.path.join(os.path.expanduser("~"), 'scraper_tmp')
    os.makedirs(local_tmp, exist_ok=True)
    
    # IMPORTANTE: Selenium usa tempfile.mkdtemp(), que lee os.environ['TMPDIR'].
    # Debemos setearlo en el proceso ACTUAL para que Selenium cree el perfil ahí.
    # Además, forzamos tempfile.tempdir por si ya estaba cacheado.
    import tempfile
    old_tmpdir = os.environ.get("TMPDIR")
    os.environ["TMPDIR"] = local_tmp
    tempfile.tempdir = local_tmp

    try:
        # Prepare environment for the subprocess (geckodriver/firefox)
        env = os.environ.copy()
        env["TMPDIR"] = local_tmp
        env["HOME"] = os.environ.get("HOME", "/tmp") # Ensure HOME is set
        
        # CRITICAL: Set MOZ_HEADLESS explicitly for both modes
        if headless:
            env["MOZ_HEADLESS"] = "1"
            # Remove display-related env vars in headless mode
            env.pop("DISPLAY", None)
            env.pop("XAUTHORITY", None)
            logger.info("Running in HEADLESS mode (no X11/Wayland display required)")
        else:
            # Explicitly disable MOZ_HEADLESS in non-headless mode
            env.pop("MOZ_HEADLESS", None)
            if visual_mode:
                # Use Xvfb display
                logger.info(f"Running in VISUAL mode with Xvfb (DISPLAY={display.display})")
            else:
                logger.warning("Running in NON-HEADLESS mode (requires X11/Wayland display)")
                if not env.get("DISPLAY"):
                    logger.error("DISPLAY environment variable not set. Firefox will likely fail.")

        # Enable verbose logging for geckodriver
        service_args = ["--log", "debug", "--log-no-truncate"]

        service = Service(
            executable_path=gecko_path, 
            log_output=log_path, 
            env=env,
            service_args=service_args
        )
        
        logger.info(f"Initializing WebDriver with TMPDIR={local_tmp}, Headless={headless}, Visual={visual_mode}")
        driver = webdriver.Firefox(service=service, options=opts)
        driver.set_page_load_timeout(45)
        logger.info("WebDriver initialized successfully.")
        return driver, display
    except Exception as e:
        logger.error(f"Failed to create Firefox driver: {e}")
        if display:
            try:
                display.stop()
                logger.info("Xvfb display stopped after driver failure.")
            except Exception:
                pass
        if not headless:
            logger.error("NOTE: Failed in non-headless mode. Ensure a display server (X11/Wayland) is available.")
        else:
            logger.error("NOTE: Failed in headless mode. Check Firefox and geckodriver installation.")
        raise
    finally:
        # Restore original TMPDIR to avoid side effects on other parts of the app
        if old_tmpdir:
            os.environ["TMPDIR"] = old_tmpdir
        else:
            os.environ.pop("TMPDIR", None)


def parse_date_any(s: str) -> Optional[datetime]:
    """
    Intenta parsear fechas en formatos comunes (dd/mm/yyyy, yyyy-mm-dd, con/ sin hora).
    Devuelve naive datetime (hora local).
    """
    s = (s or '').strip()
    if not s:
        return None
    # limpia caracteres no deseados
    s = re.sub(r'\s+', ' ', s)
    try:
        dt = dtparser.parse(s, dayfirst=True, fuzzy=True)  # dayfirst para dd/mm/yyyy
        return dt
    except Exception:
        return None
# ---------------- Utils Selenium ----------------
def get_table_rows(driver: WebDriver, xpath_rows: str, wait_present: int = 20):
    WebDriverWait(driver, wait_present).until(EC.presence_of_element_located((By.XPATH, xpath_rows)))
    return driver.find_elements(By.XPATH, xpath_rows)

def get_cell_texts(tr_el) -> List[str]:
    tds = tr_el.find_elements(By.XPATH, './td')
    return [td.text.strip() for td in tds]

def _wait_present(driver, xpath: str, timeout: int = 8):
    return _wait(driver, timeout).until(EC.presence_of_element_located((By.XPATH, xpath)))

def _wait_visible(driver, xpath: str, timeout: int = 8):
    return _wait(driver, timeout).until(EC.visibility_of_element_located((By.XPATH, xpath)))

def _wait_clickable(driver, xpath: str, timeout: int = 8):
    return _wait(driver, timeout).until(EC.element_to_be_clickable((By.XPATH, xpath)))


def _exists_visible(driver, xpath: str, timeout: float = 0.8) -> bool:
    try:
        WebDriverWait(driver, timeout).until(
            EC.visibility_of_element_located((By.XPATH, xpath))
        )
        return True
    except Exception:
        return False
def _get_header_cells(driver: WebDriver, header_tr_xpath: str) -> list:
    tr = _wait_present(driver, header_tr_xpath, timeout=20)
    ths = tr.find_elements(By.XPATH, './/th|.//td')
    return [th.text.strip() for th in ths]

def _safe_index(headers: list, patterns: list) -> int:
    for i, h in enumerate(headers):
        for pat in patterns:
            if re.search(pat, h, re.IGNORECASE):
                return i
    return -1

def _pick_expiration_col(headers: list) -> int:
    """
    Selecciona el índice de 'Fecha Expiración' con prioridad:
      1) header que matchee 'expir|venc|caduc'
      2) entre los headers que contienen 'fecha', excluir 'activ'
      3) si aún ambiguo, escoger la última columna con 'fecha'
      4) fallback duro: índice 4 (5ta columna)
    """
    # 1) match directo a expiración
    idx_exp = _safe_index(headers, [r'expir', r'venc', r'caduc'])
    if idx_exp >= 0:
        return idx_exp

    # 2) todas las columnas que contengan 'fecha'
    fecha_idxs = [i for i, h in enumerate(headers) if re.search(r'fecha', h, re.IGNORECASE)]
    if fecha_idxs:
        # excluir las que parezcan activación
        candidatos = [i for i in fecha_idxs if not re.search(r'activ', headers[i], re.IGNORECASE)]
        if candidatos:
            # elige la última por seguridad (suele estar Expiración a la derecha)
            return candidatos[-1]
        # si todas eran activación (raro), elige la última 'fecha'
        return fecha_idxs[-1]

    # 4) fallback
    return 4  # 5ta columna

def analyze_ilg_status(
    driver: WebDriver,
    header_tr_xpath: str = '//*[@id="ntl-section-wrapper"]/table/thead/tr',
    body_rows_xpath: str = '//*[@id="ntl-section-wrapper"]/table//tbody/tr',
    soon_days: int = 7,
):
    headers = _get_header_cells(driver, header_tr_xpath)

    # Índice del tipo de balance
    idx_tipo = _safe_index(headers, [r'^tipo', r'balance', r'tipo.*balance'])
    if idx_tipo < 0:
        idx_tipo = 0  # en tu tabla suele ser la 1ra

    # Índice de FECHA DE EXPIRACIÓN (robusto)
    idx_fecha_exp = _pick_expiration_col(headers)

    rows = get_table_rows(driver, body_rows_xpath, wait_present=20)

    best = None  # (fecha_dt, fecha_str, cells)
    for tr in rows:
        cells = get_cell_texts(tr)
        if not cells:
            continue

        tipo_val = cells[idx_tipo].upper() if idx_tipo < len(cells) else ""
        if "ILIG" not in tipo_val:
            continue

        fecha_str = cells[idx_fecha_exp] if idx_fecha_exp < len(cells) else ""
        fecha_dt  = parse_date_any(fecha_str)
        if not fecha_dt:
            continue

        if (best is None) or (fecha_dt > best[0]):
            best = (fecha_dt, fecha_str, cells)

    if not best:
        return {
            "found": False,
            "best_row": None,
            "fecha_exp": None,
            "fecha_exp_dt": None,
            "days_left": None,
            "ok": None,
            "soon": None,
            "expired": None,
        }

    fecha_dt, fecha_str, cells = best
    today = datetime.now()
    days_left = math.floor((fecha_dt - today).total_seconds() / 86400.0)

    ok = days_left > 0
    soon = 0 < days_left <= max(1, int(soon_days))
    expired = days_left <= 0

    return {
        "found": True,
        "best_row": cells,
        "fecha_exp": fecha_str,
        "fecha_exp_dt": fecha_dt,
        "days_left": days_left,
        "ok": ok,
        "soon": soon,
        "expired": expired,
    }
def _wait_any_visible(driver, xpaths: List[str], timeout: int = 8, priority: Optional[List[str]] = None) -> Optional[str]:
    """
    Espera hasta que sea VISIBLE cualquiera de los xpaths.
    Devuelve el xpath aparecido. Si 'priority' está definida, cuando aparezcan varios, devuelve el de mayor prioridad.
    """
    end = time.time() + timeout
    seen = set()
    while time.time() < end:
        for xp in xpaths:
            if xp in seen:
                continue
            if _exists_visible(driver, xp, timeout=0.25):
                seen.add(xp)
        if seen:
            if priority:
                for px in priority:
                    if px in seen:
                        return px
            # sin prioridad, devuelve cualquiera determinística
            return sorted(seen)[0]
    return None

# ---------------- Captura & OCR ----------------
def _shot_captcha_gray(driver, xpath_img: str, out_path: Path) -> Path:
    el = _wait_visible(driver, xpath_img, timeout=20)
    png = el.screenshot_as_png
    im = Image.open(io.BytesIO(png))
    gray = ImageOps.grayscale(im)
    gray.save(out_path)
    return out_path

def _preprocess_for_ocr(img_path: Path) -> np.ndarray:
    """Grises -> bilateral -> umbral adaptativo -> apertura (limpia ruido)."""
    img = cv2.imread(str(img_path), cv2.IMREAD_GRAYSCALE)
    if img is None:
        raise RuntimeError(f"No se pudo leer imagen: {img_path}")

    img = cv2.bilateralFilter(img, d=7, sigmaColor=50, sigmaSpace=50)
    th = cv2.adaptiveThreshold(
        img, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 10
    )
    kernel = np.ones((2, 2), np.uint8)
    th = cv2.morphologyEx(th, cv2.MORPH_OPEN, kernel, iterations=1)
    return th

def _ocr_image(img_bin: np.ndarray) -> str:
    """
    OCR con Tesseract: solo MAYÚSCULAS y DÍGITOS.
    psm 7: línea única; ajustable a 8/6 si el captcha cambia.
    """
    config = r'--psm 7 -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
    txt = pytesseract.image_to_string(img_bin, config=config)
    txt = (txt or "").strip()
    txt = re.sub(r'[^A-Z0-9]', '', txt)  # MAYÚSCULAS + dígitos
    
    # Validar longitud exacta de 4 caracteres
    if len(txt) != 4:
        return ""
    
    return txt

# ---------------- Flujo principal ----------------
def run_scraper(url: Optional[str] = None,   # <= ahora opcional
                headless: bool = True,  # FIXED: Changed default to True for server environment
                visual_mode: bool = False,  # Enable Xvfb visual mode for frontend screenshots
                max_attempts: int = 20,
                refresh_after: int = 3,
                job_id: Optional[str] = None) -> str:
    """
    1) Abrir URL y esperar 3s.
    2) loginType -> opción 0 (cliente).
    3) custCode -> 40911979; custPwd -> 7453.
    4) Captcha OCR -> imgCaptchaCode.
    5) Click startButton. Resultado:
       - Si aparece diálogo de error (action-error-dialog) ⇒ cerrar, refrescar captcha, limpiar input, reintentar.
       - Si aparece startBTN (post-login) ⇒ ÉXITO (NO se clickea, solo se detecta).
       - Si no aparece nada en el timeout ⇒ refresh periódico y reintento.
    """
    logger.info("Starting ENTEL Scraper with URL=%s, headless=%s, visual_mode=%s", url, headless, visual_mode)

    # XPaths
    X_LOGIN_TYPE = '//*[@id="loginType"]'
    X_CUST_CODE  = '//*[@id="custCode"]'
    X_CUST_PWD   = '//*[@id="custPwd"]'
    X_IMG        = '//*[@id="codeImg"]'
    X_CAPTCHA_IN = '//*[@id="imgCaptchaCode"]'
    X_START_BTN  = '//*[@id="startButton"]'
    X_REFRESH    = '//*[@id="changeCode"]/b'
    X_POST_LOGIN = '//*[@id="startBTN"]'               # aparece tras login
    X_ERROR_BTN  = '//*[@id="action-error-dialog"]/button'
    

      # error de captcha

    driver = None
    display = None
    try:
        driver, display = _setup_driver(headless=headless, visual_mode=visual_mode)
        
        # Capture initial screenshot if visual mode enabled
        if visual_mode:
            _capture_and_send_screenshot(driver, job_id, "Driver initialized", force=True)
        
        # Initialize logger for login process
        login_log = ScraperLogger(job_id or "unknown", "ENTEL-LOGIN", total_items=max_attempts)
        login_log.log_step("Starting login", f"URL: {url or 'default'}")
        
        url = _resolve_entel_url(url)  # <= nuevo
        login_log.log_step("Opening ENTEL portal", url)
        _report(job_id, step="Cargando login…", progress=2)

        driver.get(url)
        WebDriverWait(driver, 25).until(EC.presence_of_element_located((By.XPATH, '//*[@id="loginType"]')))
        
        # Capture login page if visual mode
        if visual_mode:
            _capture_and_send_screenshot(driver, job_id, "Login page loaded", force=True)


        # 1) Tipo de login = cliente (índice 0)
        sel_el = _wait_visible(driver, X_LOGIN_TYPE, timeout=20)
        Select(sel_el).select_by_index(0)

        # 2) Credenciales
        login_log.log_step("Entering credentials", "Customer code: 40911979")
        _report(job_id, step="Ingresando credenciales…", progress=4)
        _wait_visible(driver, X_CUST_CODE, timeout=10).clear()
        _wait_visible(driver, X_CUST_CODE, timeout=10).send_keys("40911979")
        _wait_visible(driver, X_CUST_PWD, timeout=10).clear()
        _wait_visible(driver, X_CUST_PWD, timeout=10).send_keys("7453")
        
        # Capture credentials entered if visual mode
        if visual_mode:
            _capture_and_send_screenshot(driver, job_id, "Credentials entered")

        # 3) Intentos de captcha
        attempts = 0
        login_log.log_step("Starting CAPTCHA resolution", f"Max attempts: {max_attempts}")
        while attempts < max_attempts:
            attempts += 1
            login_log.log_step(f"CAPTCHA attempt {attempts}/{max_attempts}", "Capturing and processing image")
            _report(job_id, step=f"Resolviendo captcha (intento {attempts}/{max_attempts})")
        
            # Captura del captcha
            out_png = MEDIA_DIR / f"captcha_{attempts:02d}.png"
            _shot_captcha_gray(driver, X_IMG, out_png)
            
            # Capture CAPTCHA page if visual mode (throttled by helper)
            if visual_mode:
                _capture_and_send_screenshot(driver, job_id, f"CAPTCHA attempt {attempts}")

            # OCR (pipeline principal)
            img_bin = _preprocess_for_ocr(out_png)
            ocr_txt = _ocr_image(img_bin)

            # Fallback: umbral de Otsu + OCR
            if not ocr_txt:
                img0 = cv2.imread(str(out_png), cv2.IMREAD_GRAYSCALE)
                if img0 is not None:
                    _, bin2 = cv2.threshold(img0, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
                    ocr_txt = _ocr_image(bin2)

            # Si seguimos sin texto, refrescamos periódicamente y reintentamos
            if not ocr_txt:
                login_log.log_warning(f"CAPTCHA OCR failed (attempt {attempts})", "Refreshing and retrying")
                if attempts % refresh_after == 0:
                    try:
                        _wait_clickable(driver, X_REFRESH, timeout=5).click()
                        
                    except Exception:
                        pass
                continue

            # Llenar captcha y click
            login_log.log_step(f"Submitting CAPTCHA", f"Code: {ocr_txt}")
            inp = _wait_visible(driver, X_CAPTCHA_IN, timeout=10)
            inp.clear()
            inp.send_keys(ocr_txt)
            click_xpath(driver, X_START_BTN, timeout=10, pause_after=2.0)

            # Esperar **visibilidad** de ERROR o POST-LOGIN (prioridad al ERROR)
            appeared = _wait_any_visible(
                driver,
                [X_ERROR_BTN, X_POST_LOGIN],
                timeout=10,
                priority=[X_ERROR_BTN, X_POST_LOGIN],  # primero detecta error si ambos existieran
            )

            if appeared == X_ERROR_BTN:
                # Captcha incorrecto → cerrar diálogo, refrescar y reintentar
                try:
                    _wait_clickable(driver, X_ERROR_BTN, timeout=3).click()
                    
                except Exception:
                    pass
                try:
                    _wait_clickable(driver, X_REFRESH, timeout=5).click()
                    
                except Exception:
                    pass
                try:
                    _wait_visible(driver, X_CAPTCHA_IN, timeout=5).clear()
                except Exception:
                    pass
                login_log.log_warning(f"CAPTCHA incorrect (attempt {attempts})", "Retrying with new CAPTCHA")
                continue  # siguiente intento

            if appeared == X_POST_LOGIN:
                login_log.log_step("Login successful", "CAPTCHA accepted, starting data extraction")
                _report(job_id, step="Logueo completo. Iniciando scraping…", progress=6)                # ¡ÉXITO! Se detectó el botón que aparece solo tras login.
                click_xpath(driver, X_POST_LOGIN, timeout=10, pause_after=2.0)

                # >>> Ejecuta el flujo principal para TODAS las instancias ENTEL
                resultados = Obtain_Data(driver, job_id=job_id)
                login_log.finalize(success=True, message=f"Completed scraping {len(resultados)} SIMs")
                _report(job_id, step="Scraping finalizado", progress=100)
                progress.set_done(job_id, title="Reporte SIMs")
                # Puedes hacer algo con 'resultados' (guardar en BD, exportar, etc.)
                return f"LOGIN_OK | title={driver.title} data={resultados}"


            # Caso ambiguo (no apareció ni error ni post-login): refresh periódico
            if attempts % refresh_after == 0:
                try:
                    _wait_clickable(driver, X_REFRESH, timeout=5).click()
                    
                except Exception:
                    pass
            # limpiar input del captcha para reintentar
            try:
                _wait_visible(driver, X_CAPTCHA_IN, timeout=5).clear()
            except Exception:
                pass

        # agotamos intentos
        raise RuntimeError(f"No se pudo iniciar sesión tras {max_attempts} intentos.")



    except Exception as e:
        logger.exception("Error in run_scraper execution: %s", e)
        # Attempt to log to login_log if it exists and wasn't the cause
        try:
            if 'login_log' in locals():
                login_log.log_exception("Fatal error in run_scraper", e)
        except:
            pass
        raise

    finally:
        if driver:
            try:
                driver.quit()
                logger.info("WebDriver closed successfully.")
            except Exception as e:
                logger.warning(f"Error closing driver: {e}")
        
        # Stop Xvfb display if it was started
        if display:
            try:
                display.stop()
                logger.info("Xvfb virtual display stopped successfully.")
            except Exception as e:
                logger.warning(f"Error stopping Xvfb display: {e}")
# ======== Helpers de interacción (añadir debajo de tus _wait_* ) ========
def click_xpath(driver: WebDriver, xpath: str, timeout: int = 20, pause_after: float = 2.0):
    try:
        el = _wait_clickable(driver, xpath, timeout=timeout)
        driver.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
        time.sleep(0.5)
        el.click()
    except Exception:
        # Fallback JS
        el = _wait_present(driver, xpath, timeout=timeout)
        driver.execute_script("arguments[0].click();", el)
           
    if pause_after > 0:
        time.sleep(pause_after)

def type_xpath(driver: WebDriver, xpath: str, text: str, timeout: int = 20, clear_first: bool = True, pause_after: float = 2.0):
    el = _wait_present(driver, xpath, timeout=timeout)
    if clear_first:
        try:
            el.clear()
        except Exception:
            pass
    el.send_keys(text)
    if pause_after > 0:
        time.sleep(pause_after)


# ======== Reemplaza tu Obtain_Data por esta versión ========
def Obtain_Data(driver: WebDriver, job_id: Optional[str] = None) -> list:
    X_MENU              = '//*[@id="ntl-section-wrapper"]/div[1]/nav/ul/li[1]/a'
    X_MENU_SEARCH       = '//*[@id="menu-search"]/a/span[1]'
    X_INPUT_BUSQUEDA    = '//*[@id="search-num-input"]'
    X_BTN_BUSCAR        = '//*[@id="search"]'
    X_TABLA_HEADER_TR   = '//*[@id="ntl-section-wrapper"]/table/thead/tr'
    X_TABLA_ROWS        = '//*[@id="ntl-section-wrapper"]/table//tbody/tr'

    resultados = []
    qs = Sims.objects.filter(proveedor=1).order_by('id_sims')
    total = qs.count() or 1
    
    # Initialize enhanced logger
    scraper_log = ScraperLogger(job_id or "unknown", "ENTEL", total_items=total)
    scraper_log.log_step("Initialization", f"Found {total} ENTEL SIMs to process")

    if job_id:
        progress.update(job_id, {"step": f"Encontradas {total} instancias ENTEL", "progress": 6})

    for idx, sim in enumerate(qs, start=1):
        instancia = (sim.instancia or "").strip()
        step_msg = f"Procesando {instancia or '(vacía)'} ({idx}/{total})"
        scraper_log.log_item_start(f"SIM {instancia}", idx)
        if job_id:
            progress.update(job_id, {"step": step_msg})

        if not instancia:
            scraper_log.log_warning(f"Empty instance at index {idx}", "Skipping")
            row = {"instancia": None, "plan": None, "fecha_exp": None, "days_left": None, "ok": None, "soon": None, "error": "instancia vacía"}
            resultados.append(row)
            if job_id:
                progress.update(job_id, {
                    "progress": int(idx * 100 / total),
                    "last_log": json.dumps(row, ensure_ascii=False),
                    "data": [row],
                })
            continue

        try:
            # 1) Menú -> 2) Búsqueda
            scraper_log.log_step(f"Opening menu for {instancia}", "Navigating to search")
            click_xpath(driver, X_MENU, pause_after=2.0)
            click_xpath(driver, X_MENU_SEARCH, pause_after=2.0)

            # 3) Buscar
            scraper_log.log_step(f"Searching for {instancia}", "Entering instance number")
            type_xpath(driver, X_INPUT_BUSQUEDA, instancia, pause_after=2.0)
            safe_click_xpath(driver, X_BTN_BUSCAR, pause_after=2.0)
            wait_loader_gone(driver)
            try:
                wait_rows_stable(driver, '//*[@id="subTable"]/tr', timeout=10, stable_ms=400)
            except TimeoutException:
                WebDriverWait(driver, 6).until(EC.presence_of_element_located((By.XPATH, '//*[@id="subTable"]/tr')))

            # 4) Plan
            scraper_log.log_step(f"Reading plan for {instancia}", "Extracting plan information")
            plan_text = read_plan_text_hybrid(driver, instancia, timeout=8)
            plan_upper = plan_text.upper() if plan_text else ""

            # 5) Abrir panel + tabla
            scraper_log.log_step(f"Opening balance table for {instancia}", f"Plan: {plan_text}")
            open_instance_balance_table(driver, instancia)
            wait_balance_table_ready(driver,
                                     table_xpath='//*[@id="ntl-section-wrapper"]/table',
                                     rows_xpath='//*[@id="ntl-section-wrapper"]/table//tbody/tr',
                                     timeout=10)

            if plan_upper == 'GIGAPLAN':
                # 6) Analizar ILIG
                result = analyze_ilg_status(
                    driver,
                    header_tr_xpath=X_TABLA_HEADER_TR,
                    body_rows_xpath=X_TABLA_ROWS,
                    soon_days=7,
                )
                fecha_exp_str = result["fecha_exp"]
                ok_val   = bool(result["ok"])   if result["ok"]   is not None else None
                soon_val = bool(result["soon"]) if result["soon"] is not None else None
                days_left = (result["days_left"] if isinstance(result["days_left"], int)
                             else (int(result["days_left"]) if result["days_left"] not in (None, "") else None))

                row = _row_dict(
                    instancia=instancia,
                    plan=plan_text,
                    fecha_exp=fecha_exp_str,
                    days_left=days_left,
                    ok=ok_val,
                    soon=soon_val,
                    error=None,
                )
                try:
                    _insert_consumo(
                    id_sims=sim.id_sims,
                    unidad='MB',
                    consumo='ILIMITADO',
                    fecha_exp=result.get("fecha_exp_dt") or result.get("fecha_exp")
                    )
                    scraper_log.log_item_success(f"SIM {instancia}", f"GIGAPLAN - Expires: {fecha_exp_str}")
                except Exception as _e:
                    scraper_log.log_item_error(f"SIM {instancia} (DB insert)", _e, None)
                    logger.exception("Error insertando consumo GIGAPLAN (id_sims=%s, instancia=%s): %s",
                        sim.id_sims, instancia, _e)
            else:
                # No GIGAPLAN → MB3G/fallback
                ng = handle_non_gigaplan(driver, instancia, plan_text)
                row = {
                    "instancia": instancia,
                    "plan": plan_text,
                    "fecha_exp": ng.get("fecha_exp"),   # puede venir del fallback ILIG
                    "days_left": ng.get("days_left"),
                    "ok": ng.get("ok"),
                    "soon": ng.get("soon"),
                    "saldo": ng.get("saldo"),
                    "saldo_mb": ng.get("saldo_mb"),
                    "fecha_activacion": ng.get("fecha_activacion"),
                    "fecha_expiracion": ng.get("fecha_expiracion"),
                    "error": ng.get("error"),
                }
                try:
                    if (row.get("saldo_mb") is not None) or (row.get("saldo") not in (None, "")):
        # Caso MB3G
                        saldo_mb = row.get("saldo_mb")
        # Si no calculó saldo_mb, intenta parsear de 'saldo' como texto libre
                        if saldo_mb is None and row.get("saldo"):
                            mb_val = _to_mb(row["saldo"])  # ya tienes este helper
                            saldo_mb = mb_val if mb_val is not None else row["saldo"]

                        _insert_consumo(
                        id_sims=sim.id_sims,
                        unidad='MB',
                        consumo=f"{saldo_mb}",
                        fecha_exp=row.get("fecha_expiracion") or row.get("fecha_exp")
                        )
                    elif row.get("fecha_exp"):  
        # Fallback ILIG (no MB3G, pero encontró ILIG válido)
                        _insert_consumo(
                            id_sims=sim.id_sims,
                            unidad='MB',
                            consumo='ILIMITADO',
                            fecha_exp=row.get("fecha_exp")
                        )
                    else:
        # No encontró MB3G ni ILIG → no insertamos registro
                        pass
                except Exception as _e:
                    logger.exception("Error insertando consumo NO-GIGAPLAN (id_sims=%s, instancia=%s): %s",
                     sim.id_sims, instancia, _e)

            resultados.append(copy.deepcopy(row))

            if job_id:
                progress.update(job_id, {
                    "progress": int(idx * 100 / total),
                    "step": step_msg,
                    "last_log": json.dumps(row, ensure_ascii=False),
                    "data": [row],   # incremental
                })

        except Exception as e:
            err_row = {
                "instancia": instancia,
                "plan": None,
                "fecha_exp": None,
                "days_left": None,
                "ok": None,
                "soon": None,
                "error": f"{e.__class__.__name__}: {str(e) or 'sin detalle'}",
            }
            resultados = filter_duplicates(resultados)

            resultados.append(err_row)
            if job_id:
                progress.update(job_id, {
                    "progress": int(idx * 100 / total),
                    "step": step_msg,
                    "last_log": json.dumps(err_row, ensure_ascii=False),
                    "data": [err_row],
                })
        finally:
            reset_after_instance(driver)
            # micro pausa contra bans; mantén baja
            time.sleep(0.05)

    if job_id:
        progress.set_done(job_id, title="Reporte SIMs")

    return resultados

# ====== Placeholder para la otra rama (no GIGAPLAN) ======
def handle_non_gigaplan(driver: WebDriver, instancia: str, plan_text: str) -> dict:
    """
    1) Abre/asegura el submenú de saldos.
    2) Lee la tabla '//*[@id="ntl-section-wrapper"]/table'
    3) Busca MB3G con mayor 'Fecha Activación' -> devuelve saldo y fechas.
    4) Si no hay MB3G: busca ILIG con 'Fecha Expiración' futura -> devuelve days_left.
    """
    TABLE_XP = '//*[@id="ntl-section-wrapper"]/table'
    ROWS_XP  = '//*[@id="ntl-section-wrapper"]/table//tbody/tr'
    HEADER_TR_XP = '//*[@id="ntl-section-wrapper"]/table/thead/tr'

    # 1) garantizar que el panel correcto esté abierto y la tabla fresca
    wait_loader_gone(driver)
    open_balance_submenu1(driver)  # tu helper que abre li[4]/ul/li[4]
    wait_balance_table_ready(driver, table_xpath=TABLE_XP, rows_xpath=ROWS_XP, timeout=12)

    # 2) encabezados + filas
    headers = _get_header_cells(driver, HEADER_TR_XP)
    idxs = _map_header_idxs(headers)
    rows = _read_table_rows(driver, ROWS_XP)

    # --- 3) MB3G más reciente por Fecha Activación ---
    best_mb3g = None  # (act_dt, row)
    for cells in rows:
        if idxs["tipo"] < 0 or idxs["act"] < 0:
            break  # sin columnas útiles
        tipo = (cells[idxs["tipo"]] if idxs["tipo"] < len(cells) else '').upper()
        if tipo != 'MB3G':
            continue
        act_str = cells[idxs["act"]] if idxs["act"] < len(cells) else ''
        act_dt  = parse_date_any(act_str)
        if not act_dt:
            continue
        if best_mb3g is None or act_dt > best_mb3g[0]:
            best_mb3g = (act_dt, cells)

    if best_mb3g:
        _, cells = best_mb3g
        saldo_txt = cells[idxs["saldo"]] if idxs["saldo"] < len(cells) else ''
        exp_txt   = cells[idxs["exp"]]   if idxs["exp"]   < len(cells) else ''
        act_txt   = cells[idxs["act"]]   if idxs["act"]   < len(cells) else ''
        saldo_mb  = _to_mb(saldo_txt)
        return {
            "instancia": instancia,
            "plan": plan_text,
            "fecha_exp": None,          # no aplica GIGAPLAN aquí
            "days_left": None,
            "ok": None,
            "soon": None,
            "saldo": saldo_txt,
            "saldo_mb": saldo_mb,
            "fecha_activacion": act_txt,
            "fecha_expiracion": exp_txt,
            "error": None
        }

    # --- 4) Fallback: ILIG no vencido más cercano (por Expiración) ---
    # Reutilizamos la lógica de analyze_ilg_status pero local aquí para no mover el driver.
    idx_tipo = idxs["tipo"]
    idx_exp  = idxs["exp"]
    today = datetime.now()
    best_ilig = None  # (exp_dt, cells)
    for cells in rows:
        if idx_tipo < 0 or idx_exp < 0 or idx_exp >= len(cells):
            continue
        tipo = (cells[idx_tipo] if idx_tipo < len(cells) else '').upper()
        if 'ILIG' not in tipo:
            continue
        exp_str = cells[idx_exp]
        exp_dt  = parse_date_any(exp_str)
        if not exp_dt:
            continue
        if exp_dt <= today:
            continue  # vencidos no interesan en el fallback
        # Queremos el que expira más pronto (el menor exp_dt > hoy)
        if best_ilig is None or exp_dt < best_ilig[0]:
            best_ilig = (exp_dt, cells)

    if best_ilig:
        exp_dt, cells = best_ilig
        days_left = int((exp_dt - today).total_seconds() // 86400)
        return {
            "instancia": instancia,
            "plan": plan_text,
            "fecha_exp": exp_dt.strftime('%Y-%m-%d'),
            "days_left": days_left,
            "ok": days_left > 0,
            "soon": 0 < days_left <= 7,
            "saldo": None,
            "saldo_mb": None,
            "fecha_activacion": None,
            "fecha_expiracion": exp_dt.strftime('%Y-%m-%d'),
            "error": None
        }

    # --- 5) Nada encontrado (ni MB3G ni ILIG válido) ---
    return {
        "instancia": instancia,
        "plan": plan_text,
        "fecha_exp": None,
        "days_left": None,
        "ok": None,
        "soon": None,
        "saldo": None,
        "saldo_mb": None,
        "fecha_activacion": None,
        "fecha_expiracion": None,
        "error": "MB3G e ILIG no encontrados"
    }

def wait_loader_gone(driver, loader_xpath='//*[contains(@class,"loading") or @id="loading"]', timeout=8):
    try:
        WebDriverWait(driver, timeout).until(
            EC.invisibility_of_element_located((By.XPATH, loader_xpath))
        )
    except TimeoutException:
        pass
# --- localizar y abrir el submenú que contiene la tabla ---
def open_balance_submenu1(driver: WebDriver,
                         parent_li='//*[@id="subscriberSideMenu"]/li[4]',
                         parent_toggle='//*[@id="subscriberSideMenu"]/li[4]/a',
                         item_xpath='//*[@id="subscriberSideMenu"]/li[4]/ul/li[4]/a/span',
                         tries: int = 3):
    last_err = None

    for _ in range(tries):
        try:
            driver.switch_to.default_content()

            # El menú puede estar en un iframe → intentar encontrarlo
            in_iframe = False
            try:
                driver.find_element(By.XPATH, parent_li)
            except Exception:
                frames = driver.find_elements(By.TAG_NAME, "iframe")
                for fr in frames:
                    try:
                        driver.switch_to.default_content()
                        driver.switch_to.frame(fr)
                        driver.find_element(By.XPATH, parent_li)
                        in_iframe = True
                        break
                    except Exception:
                        continue

            # expandir el li[4]
            toggle = WebDriverWait(driver, 6).until(
                EC.presence_of_element_located((By.XPATH, parent_toggle))
            )
            driver.execute_script("arguments[0].scrollIntoView({block:'center'});", toggle)
            time.sleep(0.1)
            try:
                toggle.click()
            except Exception:
                driver.execute_script("arguments[0].click();", toggle)

            # esperar ul interno
            WebDriverWait(driver, 6).until(
                EC.presence_of_element_located((By.XPATH, parent_li + "/ul"))
            )
            

            # click a la opción
            el = WebDriverWait(driver, 6).until(
                EC.element_to_be_clickable((By.XPATH, item_xpath))
            )
            driver.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
            time.sleep(0.1)
            try:
                el.click()
            except Exception:
                driver.execute_script("arguments[0].click();", el)

            # salir del iframe si entramos
            if in_iframe:
                driver.switch_to.default_content()

            return  # OK
        except Exception as e:
            last_err = e
            time.sleep(0.5)

    raise TimeoutException(f"No se pudo abrir el submenú (li[4]/ul/li[4]): {last_err}")

# --- esperar que la tabla esté realmente lista (visible y con filas) ---
def wait_balance_table_ready(driver: WebDriver,
                             table_xpath='//*[@id="ntl-section-wrapper"]/table',
                             rows_xpath='//*[@id="ntl-section-wrapper"]/table//tbody/tr',
                             timeout: int = 12):
    """
    1) Busca la tabla en el documento actual; si no está, prueba en iframes.
    2) Espera visibilidad de la tabla y al menos 1 fila estable.
    """
    end = time.time() + timeout

    def _try_here():
        tbl = WebDriverWait(driver, 3).until(
            EC.visibility_of_element_located((By.XPATH, table_xpath))
        )
        # esperar filas y estabilización mínima
        WebDriverWait(driver, 6).until(
            EC.presence_of_element_located((By.XPATH, rows_xpath))
        )
        # estabiliza conteo (usa tu helper)
        wait_rows_stable(driver, rows_xpath, timeout=6, stable_ms=500)
        return True

    while time.time() < end:
        try:
            driver.switch_to.default_content()
            if _try_here():
                return
        except Exception:
            pass

        # probar cada iframe
        frames = driver.find_elements(By.TAG_NAME, "iframe")
        for fr in frames:
            try:
                driver.switch_to.default_content()
                driver.switch_to.frame(fr)
                if _try_here():
                    driver.switch_to.default_content()
                    return
            except Exception:
                continue

        time.sleep(0.3)

    driver.switch_to.default_content()
    raise TimeoutException("La tabla de balances no apareció/está vacía")
    
def filter_duplicates(results):
    seen = set()
    unique_results = []
    for result in results:
        if result["instancia"] not in seen:
            unique_results.append(result)
            seen.add(result["instancia"])
    return unique_results
def open_balance_submenu_strict(
    driver: WebDriver,
    parent_li='//*[@id="subscriberSideMenu"]/li[4]',
    parent_toggle='//*[@id="subscriberSideMenu"]/li[4]/a',
    item_link='//*[@id="subscriberSideMenu"]/li[4]/ul/li[4]/a',
    tries: int = 3
):
    last_err = None
    for _ in range(tries):
        try:
            driver.switch_to.default_content()

            # Si el menú vive en un iframe, detectarlo:
            in_iframe = False
            try:
                driver.find_element(By.XPATH, parent_li)
            except Exception:
                for fr in driver.find_elements(By.TAG_NAME, "iframe"):
                    try:
                        driver.switch_to.default_content()
                        driver.switch_to.frame(fr)
                        driver.find_element(By.XPATH, parent_li)
                        in_iframe = True
                        break
                    except Exception:
                        continue

            # Asegurar expansión del li[4]
            toggle = WebDriverWait(driver, 8).until(
                EC.presence_of_element_located((By.XPATH, parent_toggle))
            )
            driver.execute_script("arguments[0].scrollIntoView({block:'center'});", toggle)
            time.sleep(0.1)
            try:
                toggle.click()
            except Exception:
                driver.execute_script("arguments[0].click();", toggle)

            # Esperar el UL interno y la opción
            WebDriverWait(driver, 8).until(
                EC.presence_of_element_located((By.XPATH, parent_li + '/ul'))
            )
            link = WebDriverWait(driver, 8).until(
                EC.element_to_be_clickable((By.XPATH, item_link))
            )

            # Clic directo al <a> (no al <span>)
            driver.execute_script("arguments[0].scrollIntoView({block:'center'});", link)
            time.sleep(0.05)
            try:
                link.click()
            except Exception:
                driver.execute_script("arguments[0].click();", link)

            if in_iframe:
                driver.switch_to.default_content()

            return  # OK
        except Exception as e:
            last_err = e
            time.sleep(0.4)

    raise TimeoutException(f"No se pudo abrir el submenú li[4]/ul/li[4]: {last_err}")
def wait_balance_table_ready_strict(driver: WebDriver,
                                    table_xpath='//*[@id="ntl-section-wrapper"]/table',
                                    rows_xpath='//*[@id="ntl-section-wrapper"]/table//tbody/tr',
                                    timeout: int = 14):
    end = time.time() + timeout

    def _try_here():
        tbl = WebDriverWait(driver, 6).until(
            EC.visibility_of_element_located((By.XPATH, table_xpath))
        )
        WebDriverWait(driver, 6).until(
            EC.presence_of_element_located((By.XPATH, rows_xpath))
        )
        wait_rows_stable(driver, rows_xpath, timeout=6, stable_ms=500)
        return True

    while time.time() < end:
        try:
            driver.switch_to.default_content()
            if _try_here():
                return
        except Exception:
            pass

        for fr in driver.find_elements(By.TAG_NAME, "iframe"):
            try:
                driver.switch_to.default_content()
                driver.switch_to.frame(fr)
                if _try_here():
                    driver.switch_to.default_content()
                    return
            except Exception:
                continue

        time.sleep(0.25)

    driver.switch_to.default_content()
    raise TimeoutException("Tabla de balances no lista/visible")
def reset_after_instance(driver: WebDriver,
                         x_menu='//*[@id="ntl-section-wrapper"]/div[1]/nav/ul/li[1]/a',
                         x_menu_search='//*[@id="menu-search"]/a/span[1]'):
    """Vuelve a estado 'búsqueda' seguro para la próxima instancia."""
    try:
        driver.switch_to.default_content()
    except Exception:
        pass
    # cierra overlays con ESC por si acaso
    try:
        from selenium.webdriver.common.keys import Keys
        body = driver.find_element(By.TAG_NAME, 'body')
        body.send_keys(Keys.ESCAPE)
        time.sleep(0.1)
    except Exception:
        pass
    # re-entra al menú y al panel de búsqueda
    try:
        click_xpath(driver, x_menu, pause_after=2.0)
    except Exception:
        pass
    try:
        click_xpath(driver, x_menu_search, pause_after=2.0)
    except Exception:
        pass



# --- util: parsear tamaños a MB (acepta "30720.00000MB", "30GB", "30.5 GB", etc.)
def _to_mb(s: str) -> Optional[float]:
    if not s:
        return None
    t = s.strip().replace(',', '.').upper()
    m = re.match(r'^\s*([0-9]+(?:\.[0-9]+)?)\s*(MB|GB)?\s*$', t)
    if not m:
        # casos tipo "30720.00000MB" sin espacio
        m = re.match(r'^\s*([0-9]+(?:\.[0-9]+)?)\s*(MB|GB)\s*$', re.sub(r'\s+', '', t))
        if not m:
            return None
    val = float(m.group(1))
    unit = (m.group(2) or 'MB').upper()
    return val if unit == 'MB' else val * 1024.0
def _map_header_idxs(headers: list) -> dict:
    idx = {-1: -1}  # dummy
    def find(pats):  # primer header que haga match
        for i, h in enumerate(headers):
            for pat in pats:
                if re.search(pat, h, re.IGNORECASE):
                    return i
        return -1
    return {
        "tipo":  find([r'^tipo', r'balance', r'tipo.*balance']),
        "saldo": find([r'^saldo']),
        "unidad":find([r'unidad']),
        "act":   find([r'activ']),
        "exp":   find([r'expir|venc|caduc']),
        "ultima":find([r'ultima.*carga']),
    }

# --- util: obtener todas las filas (lista de listas de textos)
def _read_table_rows(driver, rows_xpath: str) -> list:
    trs = driver.find_elements(By.XPATH, rows_xpath)
    out = []
    for tr in trs:
        tds = tr.find_elements(By.XPATH, './td')
        out.append([td.text.strip() for td in tds])
    return out

# --- NUEVO: handle_non_gigaplan con MB3G y fallback a ILIG
def open_instance_balance_table(
    driver: WebDriver,
    instancia: str,
    *,
    rows_xpath='//*[@id="subTable"]/tr',
    row_btn_rel_xpath='./td[4]//button',
    side_menu_xpath='//*[@id="subscriberSideMenu"]',
    submenu_parent_li='//*[@id="subscriberSideMenu"]/li[4]',
    submenu_parent_toggle='//*[@id="subscriberSideMenu"]/li[4]/a',
    submenu_item_link='//*[@id="subscriberSideMenu"]/li[4]/ul/li[4]/a',
    table_xpath='//*[@id="ntl-section-wrapper"]/table',
    table_rows_xpath='//*[@id="ntl-section-wrapper"]/table//tbody/tr',
    timeout: int = 14
):
    """
    1) Asegura subtabla lista y encuentra la fila de 'instancia'.
    2) Clic al botón de esa fila y espera que cargue el panel del suscriptor.
    3) Abre el submenú de saldos (li[4]/ul/li[4]).
    4) Espera la tabla de balances visible y estable.
    """
    # --- 1) subtabla lista + fila por instancia ---
    wait_rows_stable(driver, rows_xpath, timeout=timeout, stable_ms=700)
    tr = find_row_for_instancia_robust(driver, instancia, rows_xpath=rows_xpath)
    if tr is None:
        raise TimeoutException(f"No se encontró la fila de la instancia {instancia}")

    # referencia del wrapper para detectar recarga
    wrapper_xpath = '//*[@id="ntl-section-wrapper"]'
    try:
        old_wrapper = driver.find_element(By.XPATH, wrapper_xpath)
    except Exception:
        old_wrapper = None

    # --- 2) clic al botón de esa fila + espera recarga ---
    try:
        try:
            btn = tr.find_element(By.XPATH, row_btn_rel_xpath)
        except NoSuchElementException:
            btn = tr.find_element(By.XPATH, './td[4]//button|./td[4]//span/..')
        driver.execute_script("arguments[0].scrollIntoView({block:'center',inline:'center'});", btn)
        time.sleep(0.05)
        try:
            btn.click()
        except Exception:
            driver.execute_script("arguments[0].click();", btn)
    except Exception as e:
        raise TimeoutException(f"No pude clickear el botón de la fila de {instancia}: {e}")

    # espera: prioridad menú lateral; si no, staleness del wrapper
    try:
        WebDriverWait(driver, timeout).until(
            EC.visibility_of_element_located((By.XPATH, side_menu_xpath))
        )
    except Exception:
        if old_wrapper is not None:
            try:
                WebDriverWait(driver, timeout).until(EC.staleness_of(old_wrapper))
            except Exception:
                pass
        WebDriverWait(driver, timeout).until(
            EC.presence_of_element_located((By.XPATH, side_menu_xpath))
        )
    time.sleep(0.2)  # anti-race

    # --- 3) abrir submenú de saldos (li[4]/ul/li[4]) ---
    open_balance_submenu_strict(
        driver,
        parent_li=submenu_parent_li,
        parent_toggle=submenu_parent_toggle,
        item_link=submenu_item_link,
        tries=3
    )

    # --- 4) esperar tabla lista ---
    wait_balance_table_ready_strict(
        driver,
        table_xpath=table_xpath,
        rows_xpath=table_rows_xpath,
        timeout=timeout
    )
