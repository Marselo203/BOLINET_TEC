
# sims/scrapperTIGO.py
# -*- coding: utf-8 -*-
import os
import re
import time
import json
import logging
from typing import Optional, List, Dict, Any
from typing import List, Dict, Any, Optional
import json, time
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.chrome.options import Options as ChromeOptions
from selenium.common.exceptions import TimeoutException
import contextlib
from dataclasses import dataclass
from datetime import datetime
from django.utils import timezone
from django.db import transaction, connection
from core.models import Sims, Cuenta, CuentasTigoSims  # ORM
from selenium.webdriver.common.action_chains import ActionChains
from datetime import timedelta
from selenium import webdriver
from selenium.webdriver.chrome.options import Options
from sims import progress
from sims.scraper_logger import ScraperLogger, capture_screenshot, capture_page_source
from dotenv import load_dotenv, find_dotenv

BLOCK_XP = '//*[@id="root"]/div/div[3]/h1'
PROVEEDOR_TIGO_ID = 1  # TIGO
class HardBlockError(Exception):
    """Pantalla de bloqueo/captcha duro detectada: abortar y reintentar desde cero."""
    pass
def _is_block_visible(driver: WebDriver, wait: float = 0.5) -> bool:
    try:
        WebDriverWait(driver, wait).until(
            EC.presence_of_element_located((By.XPATH, BLOCK_XP))
        )
        # Si existe y es visible, consideramos bloqueo
        els = driver.find_elements(By.XPATH, BLOCK_XP)
        return any(e.is_displayed() for e in els)
    except Exception:
        return False
def _assert_no_block(driver: WebDriver):
    if _is_block_visible(driver, wait=0.5):
        raise HardBlockError("Pantalla de bloqueo/captcha duro visible.")
def _reopen_account_after_refresh(
    driver: WebDriver,
    X_CONTRACT_INPUT: str,
    X_CONTRACT_SUG_CHECK: str,
    X_IR_PASO_SIGUIENTE: str,
    X_LINE_INPUT: str,
    nro: str,
):
    """Tras un refresh, restaura el contexto: contrato -> sugerencia -> Paso siguiente -> vista de líneas."""
    _type_contract_and_pick(driver, X_CONTRACT_INPUT, X_CONTRACT_SUG_CHECK, nro)
    safe_click_xpath_ex(driver, X_IR_PASO_SIGUIENTE, timeout=12, pause_after=0.12)
    ensure_lines_view(driver, X_LINE_INPUT, X_IR_PASO_SIGUIENTE)


def _process_sim_soft3_then_refresh(
    driver: WebDriver,
    instancia: str,
    nro_cuenta: str,
    X_LINE_INPUT: str,
    X_IR_PASO_SIGUIENTE: str,
    X_SALDO: str,
    X_CONTRACT_INPUT: str,
    X_CONTRACT_SUG_CHECK: str,
) -> str:
    """
    Procesa UNA SIM con 3 intentos suaves; si falla, hace refresh, repone la cuenta y reintenta una vez.
    Devuelve el texto de saldo (ya limpio por el caller).
    """
    def _attempt_once() -> str:
        # Asegurar que estamos en la vista con #line
        ensure_lines_view(driver, X_LINE_INPUT, X_IR_PASO_SIGUIENTE)

        # Escribir instancia y seleccionar (tu mismo flujo)
        def _prepare_after_refresh():
            ensure_lines_view(driver, X_LINE_INPUT, X_IR_PASO_SIGUIENTE)
            type_xpath_ex(driver, X_LINE_INPUT, instancia, clear_first=True, pause_after=0.05)

        def _try_pick():
            type_xpath_ex(driver, X_LINE_INPUT, instancia, clear_first=True, pause_after=0.05)
            picked = False
            # A) clickLine(N)
            try:
                close_modal_if_visible(driver, '//*[@id="survey"]/div/div[1]/a', retries=2, delay=0.8)
                res = driver.execute_script(
                    "return (typeof clickLine==='function') ? clickLine(arguments[0]) : null;", int(instancia)
                )
                picked = (res is None) or bool(res)
            except Exception:
                pass
            # B) <li id="check-...">
            if not picked:
                try:
                    target = driver.find_element(By.XPATH, f'//*[@id="check-{instancia}"]')
                    driver.execute_script("arguments[0].scrollIntoView({block:'center'});", target)
                    time.sleep(0.05)
                    driver.execute_script("arguments[0].click();", target)
                    picked = True
                except Exception:
                    pass
            # C) texto exacto
            if not picked:
                try:
                    safe_click_xpath_ex(driver, f"//ul/li[normalize-space(text())='{instancia}']",
                                        timeout=4, pause_after=0.08)
                    picked = True
                except Exception:
                    pass

            if not picked:
                raise WaitError(step="select_instance_li",
                                xpath=f'//*[@id="check-{instancia}"]', timeout=8,
                                url=driver.current_url, ready_state=_ready_state(driver))
            return True

        retry_refreshing(driver, "type_line_and_pick",
                         fn_try=_try_pick, fn_prepare_after_refresh=_prepare_after_refresh)

        # Esperar que aparezca el saldo
        def _try_await():
            for _ in range(30):
                try:
                    _ = driver.find_element(By.XPATH, X_SALDO)
                    return True
                except Exception:
                    time.sleep(0.1)
            _ = text_of_ex(driver, X_SALDO, timeout=5)
            return True

        retry_refreshing(driver, "await_saldo_view",
                         fn_try=_try_await,
                         fn_prepare_after_refresh=lambda: ensure_lines_view(driver, X_LINE_INPUT, X_IR_PASO_SIGUIENTE))

        # Leer saldo y devolver texto
        def _try_read():
            try:
                return text_of_ex(driver, X_SALDO, timeout=12)
            except WaitError:
                time.sleep(0.3)
                return text_of_ex(driver, X_SALDO, timeout=8)

        return retry_refreshing(driver, "read_saldo_bs",
                                fn_try=_try_read,
                                fn_prepare_after_refresh=lambda: ensure_lines_view(driver, X_LINE_INPUT, X_IR_PASO_SIGUIENTE))

    last_exc = None
    # 3 intentos sin refresh
    for _ in range(3):
        try:
            return _attempt_once()
        except Exception as e:
            last_exc = e
            time.sleep(0.3)

    # Fallback: refresh y restaurar cuenta
    try:
        driver.refresh()
    except Exception:
        pass
    time.sleep(1.2)
    _reopen_account_after_refresh(driver, X_CONTRACT_INPUT, X_CONTRACT_SUG_CHECK,
                                  X_IR_PASO_SIGUIENTE, X_LINE_INPUT, nro_cuenta)
    # Último intento (deja propagar si falla)
    return _attempt_once()

def _dismiss_suggestions(driver: WebDriver, X_CONTRACT_INPUT: str):
    """Cierra/oculta el dropdown de sugerencias del contrato para que no tape la UI."""
    try:
        contract_input = driver.find_element(By.XPATH, X_CONTRACT_INPUT)
        driver.execute_script("arguments[0].blur();", contract_input)
        time.sleep(0.2)  # Espera para asegurarte de que el blur se ejecute
    except Exception:
        pass

    try:
        driver.execute_script("document.body.click();")
        time.sleep(0.2)  # Espera para asegurarte de que el click se ejecute correctamente
    except Exception:
        pass


def _accounts_with_tigo_sims():
    """
    Cuentas activas cuyo proveedor es TIGO (id=1) y que tienen al menos una SIM TIGO activa.
    Devuelve (QuerySet de cuentas, total_sims_tigo).
    """
    qs = (Cuenta.objects
          .filter(activo=True, proveedor_id=1)
          .filter(cuentastigosims__sim__proveedor_id=1, cuentastigosims__sim__activo=True)
          .distinct()
          .order_by('nro_cuenta'))
    total_sims = (Sims.objects
                  .filter(proveedor_id=1, activo=True, cuentastigosims__cuenta__in=qs)
                  .count())
    return qs, total_sims

def _sims_of_account_tigo(cuenta: Cuenta):
    """SIMs TIGO activas de una cuenta."""
    return (Sims.objects
            .filter(proveedor_id=1, activo=True, cuentastigosims__cuenta=cuenta)
            .only('id_sims', 'instancia')
            .order_by('id_sims'))

def _type_contract_and_pick(driver: WebDriver, X_CONTRACT_INPUT: str, X_CONTRACT_SUG_CHECK: str, nro: str):
    """Escribe el nro de cuenta, selecciona sugerencia y oculta el dropdown."""
    with trace_step("type_contract"):
        safe_type_contract(driver, X_CONTRACT_INPUT, nro)
    with trace_step("select_contract_suggestion"):
        try:
            safe_click_xpath_ex(driver, X_CONTRACT_SUG_CHECK, timeout=6, pause_after=0.05)
        except WaitError:
            try:
                el = driver.find_element(By.XPATH, X_CONTRACT_INPUT)
                el.send_keys(Keys.ENTER)
                time.sleep(0.15)
            except Exception:
                pass
    _dismiss_suggestions(driver, X_CONTRACT_INPUT)



logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger(__name__)
RETRIES_HARD = 2
SLEEP_AFTER_REFRESH = 1.5

def retry_refreshing(driver: WebDriver, step: str, fn_try, fn_prepare_after_refresh=None,
                     retries: int = RETRIES_HARD, sleep_after_refresh: float = SLEEP_AFTER_REFRESH):
    last_exc = None
    for att in range(retries + 1):
        _assert_no_block(driver)
        try:
            res = fn_try()
            _assert_no_block(driver)
            return res
        except HardBlockError:
            raise  # aborta inmediatamente
        except WaitError as we:
            last_exc = we
            logger.warning("Retry %s (%d/%d) tras WaitError: %s", step, att+1, retries, we)
        except TimeoutException as te:
            last_exc = te
            logger.warning("Retry %s (%d/%d) tras TimeoutException: %s", step, att+1, retries, te)
        except Exception as e:
            last_exc = e
            logger.warning("Retry %s (%d/%d) tras Exception: %s", step, att+1, retries, e)

        if att < retries:
            try:
                driver.refresh()
            except Exception:
                pass
            time.sleep(sleep_after_refresh)
            if fn_prepare_after_refresh:
                try:
                    fn_prepare_after_refresh()
                except Exception as e:
                    logger.info("prepare_after_refresh falló: %s", e)

    if isinstance(last_exc, Exception):
        raise last_exc


def ensure_lines_view(driver: WebDriver, X_LINE_INPUT: str, X_IR_PASO_SIGUIENTE: str):
    """
    Garantiza que estemos en la vista donde existe #line.
    Si #line aún no está visible, intenta 'paso siguiente' y espera #line.
    """
    try:
        driver.find_element(By.XPATH, X_LINE_INPUT)
        return
    except Exception:
        pass

    try:
        safe_click_xpath_ex(driver, X_IR_PASO_SIGUIENTE, timeout=6, pause_after=0.2)
    except Exception:
        pass

    wait_visible(driver, X_LINE_INPUT, timeout=10)

@dataclass
class WaitError(Exception):
    step: str
    xpath: str
    timeout: int
    url: str
    ready_state: str
    msg: str = "Timeout esperando elemento"

    def __str__(self):
        return (f"{self.msg} | step={self.step} xpath={self.xpath} "
                f"timeout={self.timeout}s url={self.url} readyState={self.ready_state}")

_current_step = None  # marcador global simple del paso actual
@contextlib.contextmanager
def trace_step(step_name: str):
    global _current_step
    prev = _current_step
    _current_step = step_name
    try:
        yield
    finally:
        _current_step = prev

def _nowstamp():
    return datetime.now().strftime("%Y%m%d-%H%M%S")
import tempfile
from pathlib import Path
def capture_artifacts(driver, prefix: str):
    stamp = _nowstamp()
    safe_prefix = re.sub(r'[^a-zA-Z0-9_.-]+', '_', prefix)[:80]
    tmpdir = Path(tempfile.gettempdir())
    shot = str(tmpdir / f"{safe_prefix}-{stamp}.png")
    html = str(tmpdir / f"{safe_prefix}-{stamp}.html")
    try:
        driver.save_screenshot(shot)
    except Exception:
        shot = ""
    try:
        with open(html, "w", encoding="utf-8") as f:
            f.write(driver.page_source or "")
    except Exception:
        html = ""
    return {"screenshot": shot, "html": html}

def _ready_state(driver: WebDriver) -> str:
    try:
        return driver.execute_script("return document.readyState") or ""
    except Exception:
        return ""

def wait_visible(driver: WebDriver, xpath: str, timeout: int = 12):
    try:
        return _wait(driver, timeout).until(
            EC.visibility_of_element_located((By.XPATH, xpath))
        )
    except TimeoutException:
        raise WaitError(
            step=_current_step or "UNKNOWN",
            xpath=xpath,
            timeout=timeout,
            url=driver.current_url,
            ready_state=_ready_state(driver),
            msg="Timeout en visibility_of_element_located"
        )

def wait_clickable(driver: WebDriver, xpath: str, timeout: int = 12):
    try:
        return _wait(driver, timeout).until(
            EC.element_to_be_clickable((By.XPATH, xpath))
        )
    except TimeoutException:
        raise WaitError(
            step=_current_step or "UNKNOWN",
            xpath=xpath,
            timeout=timeout,
            url=driver.current_url,
            ready_state=_ready_state(driver),
            msg="Timeout en element_to_be_clickable"
        )

def safe_click_xpath_ex(driver: WebDriver, xpath: str, timeout: int = 12, pause_after: float = 0.2):
    el = wait_clickable(driver, xpath, timeout=timeout)
    driver.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
    try:
        el.click()
    except Exception:
        driver.execute_script("arguments[0].click();", el)
    if pause_after:
        time.sleep(pause_after)
    return el

def type_xpath_ex(driver: WebDriver, xpath: str, text: str, timeout: int = 12, clear_first: bool = True, pause_after: float = 0.15):
    el = wait_visible(driver, xpath, timeout=timeout)
    if clear_first:
        try: el.clear()
        except Exception: pass
    el.send_keys(text)
    if pause_after:
        time.sleep(pause_after)
    return el

def text_of_ex(driver: WebDriver, xpath: str, timeout: int = 12) -> str:
    el = wait_visible(driver, xpath, timeout=timeout)
    return (el.text or "").strip()
# ========== WAITS / CLICK HELPERS ==========
def _wait(driver: WebDriver, timeout=8):
    return WebDriverWait(driver, timeout, poll_frequency=0.15)

def _wait_visible(driver: WebDriver, xpath: str, timeout: int = 12):
    _assert_no_block(driver)
    try:
        el = _wait(driver, timeout).until(
            EC.visibility_of_element_located((By.XPATH, xpath))
        )
        _assert_no_block(driver)
        return el
    except TimeoutException:
        _assert_no_block(driver)
        raise WaitError(
            step=_current_step or "UNKNOWN",
            xpath=xpath,
            timeout=timeout,
            url=driver.current_url,
            ready_state=_ready_state(driver),
            msg="Timeout en visibility_of_element_located"
        )
    

def _wait_clickable(driver: WebDriver, xpath: str, timeout: int = 12):
    _assert_no_block(driver)
    try:
        el = _wait(driver, timeout).until(
            EC.element_to_be_clickable((By.XPATH, xpath))
        )
        _assert_no_block(driver)
        return el
    except TimeoutException:
        _assert_no_block(driver)
        raise WaitError(
            step=_current_step or "UNKNOWN",
            xpath=xpath,
            timeout=timeout,
            url=driver.current_url,
            ready_state=_ready_state(driver),
            msg="Timeout en element_to_be_clickable"
        )

def safe_click_xpath(driver: WebDriver, xpath: str, timeout: int = 12, pause_after: float = 0.2):
    el = _wait_clickable(driver, xpath, timeout=timeout)
    driver.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
    try:
        el.click()
    except Exception:
        driver.execute_script("arguments[0].click();", el)
    if pause_after:
        time.sleep(pause_after)
    return el

def type_xpath(driver: WebDriver, xpath: str, text: str, timeout: int = 12, clear_first: bool = True, pause_after: float = 0.15):
    el = _wait_visible(driver, xpath, timeout=timeout)
    if clear_first:
        try:
            el.clear()
        except Exception:
            pass
    el.send_keys(text)
    if pause_after:
        time.sleep(pause_after)
    return el

def _text_of(driver: WebDriver, xpath: str, timeout: int = 12) -> str:
    el = _wait_visible(driver, xpath, timeout=timeout)
    return (el.text or "").strip()


# ========== SELENIUM REMOTO ==========
def _setup_driver(headless: bool = True):
    opts = Options()
    
    # Explicit binary location for consistency
    opts.binary_location = "/usr/bin/google-chrome"

    if headless:
        opts.add_argument("--headless=new")
        opts.add_argument("--window-size=1920,1080")
    else:
        opts.add_argument("--start-maximized")

    opts.add_argument("--lang=es-419")
    
    # Critical flags for server environment
    opts.add_argument("--no-sandbox")
    opts.add_argument("--disable-dev-shm-usage")
    opts.add_argument("--disable-gpu")
    opts.add_argument("--disable-extensions")
    # Remove remote-debugging-port to avoid conflicts
    # opts.add_argument("--remote-debugging-port=9222")
    # Remove VizDisplayCompositor disable to improve stability
    # opts.add_argument("--disable-features=VizDisplayCompositor")

    # Explicit service path
    service = webdriver.ChromeService("/usr/bin/chromedriver")

    try:
        driver = webdriver.Chrome(service=service, options=opts)
        driver.set_page_load_timeout(45)
        return driver
    except Exception as e:
        logger.error(f"Failed to create Chrome driver: {e}")
        logger.error("Trying with minimal options...")
        # Fallback with minimal options
        opts_minimal = Options()
        opts_minimal.binary_location = "/usr/bin/google-chrome"
        opts_minimal.add_argument("--no-sandbox")
        opts_minimal.add_argument("--disable-dev-shm-usage")
        if headless:
            opts_minimal.add_argument("--headless=new")
        driver = webdriver.Chrome(service=service, options=opts_minimal)
        driver.set_page_load_timeout(45)
        return driver


# ========== PARSE / DB HELPERS ==========
NUM_RE = re.compile(r'([0-9]+(?:[.,][0-9]+)*)')

def _parse_bs(texto: str) -> str:
    """
    Extrae un número de un texto como 'Bs 123.456,78' -> '123456.78'
    Lo devolvemos como string (tal como tu tabla 'consumo' acepta TEXT).
    """
    t = (texto or "").replace('\xa0', ' ').strip()
    m = NUM_RE.search(t)
    if not m:
        return "0"
    num = m.group(1)
    # normaliza decimal a punto
    num = num.replace('.', '').replace(',', '.')
    return num

def _insert_consumo_bs(id_sims: int, consumo_text: str, fecha_exp=None):
    """
    Inserta un registro en 'consumos' con unidad='BS'
    """
    now = datetime.now()
    fecha = now.date()
    hora = now.time()  # Reducir 4 horas a la hora actual
    sql = """
        INSERT INTO consumos (fecha, hora, id_sims, unidad, consumo, activo, fecha_exp)
        VALUES (%s, %s, %s, %s, %s, TRUE, %s)
    """
    params = [fecha, hora, int(id_sims), 'BS', str(consumo_text), fecha_exp]
    with transaction.atomic():
        with connection.cursor() as cur:
            cur.execute(sql, params)

def safe_type_contract(driver: WebDriver, xpath: str, contract: str, retries: int = 3):
    """
    Escribe en el campo de contrato después de asegurarse de que sea visible y esté accesible.
    """
    for attempt in range(retries):
        try:
            el_contract = wait_visible(driver, xpath, timeout=15)
            el_contract.clear()  # Limpiar el campo antes de escribir
            el_contract.send_keys(contract)
            logger.info(f"Escribió en el campo de contrato en el intento {attempt + 1}")
            return True
        except Exception as e:
            logger.warning(f"Error escribiendo en el contrato en el intento {attempt + 1}: {str(e)}")
            time.sleep(1)  # Esperar antes de reintentar
    raise Exception(f"No se pudo interactuar con el campo de contrato después de {retries} intentos.")

def close_modal_if_visible(driver: WebDriver, xpath: str, retries: int = 3, delay: float = 1.0):
    """
    Intenta cerrar un modal si está visible. Reintenta varias veces antes de rendirse.
    """
    for attempt in range(retries):
        try:
            el_modal_close = driver.find_element(By.XPATH, xpath)
            if el_modal_close.is_displayed():
                el_modal_close.click()
                logger.info(f"Modal cerrado exitosamente en el intento {attempt + 1}")
                return True
        except Exception as e:
            logger.warning(f"Error cerrando modal en el intento {attempt + 1}: {str(e)}")
            time.sleep(delay)
    return False
# ========== OBTENER DATOS (POST LOGIN) ==========

def Obtain_Data(driver: WebDriver, job_id: Optional[str] = None, stream: bool = False) -> List[Dict[str, Any]]:
    logger.info("Starting TIGO Scraper (Obtain_Data)")
    """
    Flujo por CUENTAS (TIGO):
      1) Escribe nro de cuenta en X_CONTRACT_INPUT, pick sugerencia, cierra dropdown, click 'Paso siguiente'.
      2) Procesa TODAS las SIMs (instancias) de esa cuenta:
         - escribe instancia en X_LINE_INPUT
         - selecciona de la lista (por id o texto)
         - espera saldo y lo inserta en DB
      3) Vuelve atrás a la selección de contrato y repite con la siguiente cuenta.
    """
    # ===== Selectores =====
    X_BTN_IR = '/html/body/div[1]/div/main/div/div/div[4]/div/div/div/div[1]/div/div/div/div/div[1]/div/div/div/div/div/div[3]/a'
    X_CONTRACT_INPUT = '//*[@id="contract"]'
    
    X_CONTRACT_SUG_CHECK = '//*[@id="suggestionsContract"]/ul/li/span/label'
    X_IR_PASO_SIGUIENTE = '/html/body/div[1]/div/main/div/div/div[4]/div[1]/div/div[3]/div/div[1]/div/div[2]/div/div[1]/div[1]/div/div/div[6]/div[1]'
    X_LINE_INPUT = '//*[@id="line"]'
    X_SALDO = '//*[@id="tab-1"]/div[1]/div[2]/div/h2/span'
    X_BACK_1 = '/html/body/div[1]/div/main/div/div/div[4]/div/div/div/div[1]/div/div/div/div/div[2]/div[1]/a'
    X_BACK_2 = '/html/body/div[1]/div/main/div/div/div[4]/div[1]/div/div/div/div[1]/div/div/div/div/div/div[1]/div[1]/a'

    # ===== Datos =====
    accounts, total = _accounts_with_tigo_sims()
    rows_out: List[Dict[str, Any]] = []
    done_ok = 0
    
    # Initialize enhanced logger
    scraper_log = ScraperLogger(job_id or "unknown", "TIGO", total_items=total)
    scraper_log.log_step("Initialization", f"Found {accounts.count()} accounts with {total} total SIMs")
    
    progress.update(job_id, {"step": "Inicializando…", "progress": 0})

    # Throttle/De-dupe para stream=True
    _last_emit = 0.0
    _last_by_inst: Dict[str, str] = {}
    def emit_delta(row: Dict[str, Any]):
        nonlocal _last_emit
        if not stream:
            return
        sig = json.dumps(row, sort_keys=True, ensure_ascii=False)
        if _last_by_inst.get(row.get("instancia") or "") == sig:
            return
        now = time.time()
        if now - _last_emit < 0.5:
            return
        _last_by_inst[row.get("instancia") or ""] = sig
        _last_emit = now
        progress.update(job_id, {
            "step": f"Procesado {row.get('instancia')}",
            "delta": row,
            "ok": done_ok, "total": total or 1
        })

    # ===== Ir al panel inicial =====
    try:
        scraper_log.log_step("Opening query panel", "Clicking IR button")
        progress.update(job_id, {"step": "Abriendo panel de consulta…"})
        with trace_step("click_ir_panel"):
            safe_click_xpath_ex(driver, X_BTN_IR, timeout=15, pause_after=0.2)
        scraper_log.log_step("Query panel opened", "Successfully navigated to panel")
    except Exception as e:
        scraper_log.log_warning("IR button click skipped", f"Already in panel or button not found: {e}")
        logger.info("No se pudo clickear X_BTN_IR (quizá ya dentro): %s", e)

    # ===== Bucle por CUENTAS =====
    sims_procesadas = 0
    for c_idx, cuenta in enumerate(accounts, start=1):
        nro = str(cuenta.nro_cuenta)
        step_cuenta = f"Cuenta {nro} ({c_idx}/{accounts.count()})"
        scraper_log.log_step(f"Processing account {nro}", f"Account {c_idx}/{accounts.count()}")
        progress.update(job_id, {"step": f"{step_cuenta}: preparando…"})

        # 1) Escribir contrato (nro de cuenta), pick sugerencia, cerrar dropdown y Paso siguiente
        try:
            with trace_step("type_contract"):
                time.sleep(1)
                safe_type_contract(driver, X_CONTRACT_INPUT, nro)

            with trace_step("select_contract_suggestion"):
                try:
                    safe_click_xpath_ex(driver, X_CONTRACT_SUG_CHECK, timeout=6, pause_after=0.05)

            # Mover el puntero un poco a la derecha después de hacer clic en la sugerencia
                    action = ActionChains(driver)
                    action.move_by_offset(20, 0).perform()  # Mueve el puntero 20 píxeles a la derecha
                    time.sleep(0.2)  # Agregar un pequeño delay si es necesario para asegurar el movimiento
                except WaitError:
                    try:
                        el = driver.find_element(By.XPATH, X_CONTRACT_INPUT)
                        el.send_keys(Keys.ENTER)
                        time.sleep(0.15)
                    except Exception:
                        pass

            _dismiss_suggestions(driver, X_CONTRACT_INPUT)

            with trace_step("click_paso_siguiente"):
                def _try_next():
                    try:
                        safe_click_xpath_ex(driver, X_IR_PASO_SIGUIENTE, timeout=12, pause_after=0.12)
                    except WaitError:
                        time.sleep(0.2)
                        safe_click_xpath_ex(driver, X_IR_PASO_SIGUIENTE, timeout=8, pause_after=0.1)
                retry_refreshing(driver, "click_paso_siguiente", fn_try=_try_next)

        except Exception as e:
            screenshot = capture_screenshot(driver, f"CONTRACT-{nro}", job_id or "unknown")
            scraper_log.log_item_error(f"Account {nro}", e, screenshot)
            art = capture_artifacts(driver, prefix=f"CONTRACT-{nro}")
            logger.exception("Error al preparar cuenta %s: %s | %s", nro, e, art)
    # saltar cuenta si falla
            continue

        # 2) SIMs de la cuenta (TIGO)
        sims_qs = _sims_of_account_tigo(cuenta)
        sims_list = list(sims_qs)               # materializamos para evitar reevaluaciones
        sims_count = len(sims_list)
        progress.update(job_id, {"step": f"{step_cuenta}: {sims_count} SIMs a procesar"})

        for s_idx, sim in enumerate(sims_list, start=1):
            instancia = (sim.instancia or "").strip()
            step_msg = f"{step_cuenta} → SIM {instancia or '(vacía)'} ({s_idx}/{sims_count})"
            scraper_log.log_item_start(f"SIM {instancia}", sims_procesadas + 1)
            progress.update(job_id, {"step": step_msg})

            if not instancia:
                row = {"instancia": None, "plan": None, "fecha_exp": None, "days_left": None,
                        "ok": None, "soon": None, "saldo": None, "saldo_mb": None,
                        "fecha_activacion": None, "fecha_expiracion": None,
                        "error": "instancia vacía"}
                rows_out.append(row)
                progress.update(job_id, {"last_log": json.dumps(row, ensure_ascii=False)})
                continue

            try:
        # Procesa la SIM con 3 reintentos y fallback con refresh
                saldo_txt = _process_sim_soft3_then_refresh(
                    driver=driver,
                    instancia=instancia,
                    nro_cuenta=nro,
                    X_LINE_INPUT=X_LINE_INPUT,
                    X_IR_PASO_SIGUIENTE=X_IR_PASO_SIGUIENTE,
                    X_SALDO=X_SALDO,
                    X_CONTRACT_INPUT=X_CONTRACT_INPUT,
                    X_CONTRACT_SUG_CHECK=X_CONTRACT_SUG_CHECK,
                    )
                consumo_bs = _parse_bs(saldo_txt)

        # Insert + progreso
                row_error = None
                try:
                    _insert_consumo_bs(sim.id_sims, consumo_bs, fecha_exp=None)
                    done_ok += 1
                    sims_procesadas += 1
                    scraper_log.log_item_success(f"SIM {instancia}", f"Saldo: {consumo_bs} BS")
                except Exception as ex_db:
                    logger.exception("Error insertando consumo (TIGO) id_sims=%s: %s", sim.id_sims, ex_db)
                    row_error = f"DBError: {ex_db.__class__.__name__}: {str(ex_db) or 'sin detalle'}"
                    scraper_log.log_item_error(f"SIM {instancia} (DB insert)", ex_db, None)

                row = {"instancia": instancia, "plan": None, "fecha_exp": None, "days_left": None,
                        "ok": None, "soon": None, "saldo": consumo_bs, "saldo_mb": None,
                        "fecha_activacion": None, "fecha_expiracion": None, "error": row_error}
                rows_out.append(row)
                emit_delta(row)

                progress.update(job_id, {
                    "progress": int((sims_procesadas or 0) * 100 / (total or 1)),
                    "step": step_msg,
                    "ok": done_ok, "total": total or 1
                })

        # IMPORTANTE: NO volvemos atrás aquí.
        # Quedamos en la misma página y metemos la siguiente instancia directamente
        # en el mismo input X_LINE_INPUT en la próxima iteración.

            except WaitError as we:
                screenshot = capture_screenshot(driver, f"{we.step}-{instancia}", job_id or "unknown")
                scraper_log.log_item_error(f"SIM {instancia}", we, screenshot)
                art = capture_artifacts(driver, prefix=f"{we.step}-{instancia}")
                logger.exception("WaitError %s en %s | %s", instancia, we, art)
                row = {"instancia": instancia, "plan": None, "fecha_exp": None, "days_left": None,
                        "ok": None, "soon": None, "saldo": None, "saldo_mb": None,
                        "fecha_activacion": None, "fecha_expiracion": None,
                        "error": {"type": "WaitError", "step": we.step, "xpath": we.xpath, "timeout": we.timeout,
                                "url": driver.current_url, "ready_state": _ready_state(driver),
                                "screenshot": art.get("screenshot", ""), "html": art.get("html", "")}}
                rows_out.append(row)
                progress.update(job_id, {"step": step_msg, "last_log": json.dumps(row, ensure_ascii=False)})
        # No navegamos; el siguiente loop intentará escribir la próxima instancia (o fallback restaurará).

            except Exception as e:
                screenshot = capture_screenshot(driver, f"GENERIC-{_current_step or 'UNKNOWN'}-{instancia}", job_id or "unknown")
                scraper_log.log_item_error(f"SIM {instancia}", e, screenshot)
                art = capture_artifacts(driver, prefix=f"GENERIC-{_current_step or 'UNKNOWN'}-{instancia}")
                err = f"{e.__class__.__name__}: {str(e) or 'sin detalle'}"
                logger.exception("Fallo genérico con instancia %s en step %s: %s | %s",
                         instancia, _current_step, err, art)
                row = {"instancia": instancia, "plan": None, "fecha_exp": None, "days_left": None,
               "ok": None, "soon": None, "saldo": None, "saldo_mb": None,
               "fecha_activacion": None, "fecha_expiracion": None,
               "error": {"type": "GenericError", "step": _current_step or "UNKNOWN", "detail": err,
                         "url": driver.current_url, "ready_state": _ready_state(driver),
                         "screenshot": art.get("screenshot", ""), "html": art.get("html", "")}}
                rows_out.append(row)
                progress.update(job_id, {"step": step_msg, "last_log": json.dumps(row, ensure_ascii=False)})
        # Igual que arriba: no navegamos; seguimos con la próxima instancia.


        # 3) Terminé la CUENTA: regresar a selección de contrato (dos pasos)
        with trace_step("back_to_contract"):
            for xp in (X_BACK_1, X_BACK_2):
                try:
                    safe_click_xpath_ex(driver, xp, timeout=5, pause_after=0.05)
                except Exception:
                    pass
        time.sleep(0.05)

    # ===== Final =====
    scraper_log.finalize(success=True, message=f"Processed {done_ok}/{total} SIMs successfully")
    final_payload = {
        "titulo": "LOGIN_OK",
        "title": "tigo",
        "data": rows_out,
        "ok": done_ok,
        "total": total or 0,
    }
    progress.update(job_id, {"final_data": final_payload})
    progress.set_done(job_id, title="Reporte SIMs TIGO (por cuenta)")
    return rows_out

# ========== LOGIN + OBTENCIÓN ==========
def LOGEO(job_id: Optional[str] = None,
          email: Optional[str] = None,
          password: Optional[str] = None,
          headless: bool = True) -> str:
    logger.info("Starting TIGO Login (LOGEO)")
    """
    Login en https://micuenta.tigobusiness.com.bo/ y luego llama a Obtain_Data.
    """
    # Initialize logger for login process
    login_log = ScraperLogger(job_id or "unknown", "TIGO-LOGIN", total_items=4)
    login_log.log_step("Starting login", "Initializing browser")

    URL = "https://micuenta.tigobusiness.com.bo/"

    # XPaths de login
    X_LOGIN_LANDING = '/html/body/div[1]/div/main/div/div/div[2]/div[3]/div[2]/div[2]/a'
    X_EMAIL_INPUT = '//*[@id="email"]'
    X_PASS_INPUT = '//*[@id="root"]/div/div/div/div[2]/div[2]/div/input'
    X_PASS_SUBMIT = '//*[@id="root"]/div/div/div/div[2]/div[6]/div[1]/button'
    X_POST_LOGIN_CARD = '/html/body/div[1]/div/main/div/div/div[2]/div/div[1]/div/div/div/a[1]/div/div[2]'

    # Credenciales
    if not email:
        email = "mary.herrera@redbolivision.tv.bo"
    if not password:
        password = "Galavision2020"
    if not email or not password:
        raise ValueError("LOGEO: Provee email/password o defínelos en variables de entorno TIGO_EMAIL/TIGO_PASSWORD.")

    driver = _setup_driver(headless=headless)
    try:
        login_log.log_step("Opening Tigo Business", URL)
        progress.update(job_id, {"step": "Abriendo Tigo Business…"})
        driver.get(URL)
        _assert_no_block(driver)
        login_log.log_step("Page loaded", "No block detected")

    # 1) landing
        login_log.log_step("Clicking login button", "Landing page")
        progress.update(job_id, {"step": "Cargando pantalla de ingreso…"})
        retry_refreshing(
        driver, "login_landing",
        fn_try=lambda: ( _assert_no_block(driver),
                         safe_click_xpath(driver, X_LOGIN_LANDING, timeout=15) ),
        fn_prepare_after_refresh=lambda: None
    )
        _assert_no_block(driver)
        login_log.log_step("Login page loaded", "Ready for credentials")

    # 2) email
        login_log.log_step("Entering email", f"Email: {email[:3]}***")
        progress.update(job_id, {"step": "Ingresando email…"})
        def _type_email():
            _assert_no_block(driver)
            el_email = _wait_visible(driver, X_EMAIL_INPUT, timeout=15)
            el_email.clear(); el_email.send_keys(email); el_email.send_keys(Keys.ENTER)
            _assert_no_block(driver)
        retry_refreshing(driver, "type_email", fn_try=_type_email)
        login_log.log_step("Email submitted", "Waiting for password field")

    # 3) password
        login_log.log_step("Entering password", "Submitting credentials")
        progress.update(job_id, {"step": "Ingresando password…"})
        def _type_password():
            _assert_no_block(driver)
            el_pass = _wait_visible(driver, X_PASS_INPUT, timeout=15)
            el_pass.clear(); el_pass.send_keys(password)
            safe_click_xpath(driver, X_PASS_SUBMIT, timeout=12)
            _assert_no_block(driver)
        retry_refreshing(driver, "type_password", fn_try=_type_password)
        login_log.log_step("Password submitted", "Waiting for post-login page")

    # 4) card post-login
        login_log.log_step("Clicking post-login card", "Accessing dashboard")
        def _post_login_card():
            _assert_no_block(driver)
            _wait(driver, 20).until(EC.visibility_of_element_located((By.XPATH, X_POST_LOGIN_CARD)))
            try:
                safe_click_xpath(driver, X_POST_LOGIN_CARD, timeout=8)
            except Exception:
                logger.info("Card post-login visible pero no clickeable.")
            _assert_no_block(driver)
        retry_refreshing(driver, "post_login_card", fn_try=_post_login_card)

        login_log.log_step("Login completed", "Successfully authenticated")
        progress.update(job_id, {"step": "Logueo completado ✅"})
        #time.sleep(1000)
        # === Obtener datos y actualizar progreso (0..100% por instancias)
        resultados = Obtain_Data(driver, job_id=job_id)
        payload = {
    
    "titulo": "LOGIN_OK",
    "title": "tigo",
    "data": resultados
}
        assert isinstance(resultados, list), f"type(resultados)={type(resultados)}"
        assert not callable(resultados), "resultados es un método/función"

        for i, row in enumerate(resultados):
            assert isinstance(row, dict), f"Fila {i} no es dict: {type(row)}"
            for k, v in row.items():
                assert not callable(v), f"Fila {i} campo {k} es método: {v}"
        
        return json.dumps(payload, ensure_ascii=False)

    finally:
        try:
            driver.quit()
        except Exception:
            pass


# ========= WRAPPER CON VARS DE ENTORNO =========
def run_tigo(job_id: Optional[str] = None, headless: bool = True,
             max_restarts: int = 8, sleep_between: float = 5.0) -> str:
    logger.info("Starting TIGO Scraper (run_tigo)")
    email = "mary.herrera@redbolivision.tv.bo"
    password = "Galavision2020"
    if not email or not password:
        progress.set_error(job_id, "Faltan variables TIGO_EMAIL/TIGO_PASSWORD en el contenedor web.")
        return "ENV_MISSING"

    last_err = None
    for attempt in range(1, max_restarts + 1):
        try:
            progress.update(job_id, {"step": f"Intento {attempt}/{max_restarts}…"})
            return LOGEO(job_id=job_id, email=email, password=password, headless=headless)
        except HardBlockError as e:
            last_err = e
            progress.update(job_id, {"step": f"Bloqueo detectado (intento {attempt}). Reiniciando navegador…"})
            time.sleep(sleep_between)
            continue  # reintenta desde cero
        except Exception as e:
            # Para otros fallos, si quieres también reintentar:
            last_err = e
            progress.update(job_id, {"step": f"Error {e.__class__.__name__}: {e}. Reintentando…"})
            time.sleep(sleep_between)
            continue

    progress.set_error(job_id, f"Abortado tras {max_restarts} intentos. Último error: {last_err}")
    return "HARD_BLOCK"
