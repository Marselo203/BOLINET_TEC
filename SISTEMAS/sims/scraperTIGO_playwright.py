# sims/scraperTIGO_playwright.py
"""
TIGO scraper using Playwright instead of Selenium.
Supports both headless and visual modes.
"""
import os
import re
import time
import json
import logging
from typing import Optional, List, Dict, Any
from datetime import datetime
from django.db import transaction, connection
from core.models import Sims, Cuenta, CuentasTigoSims
from sims import progress
from sims.scraper_logger import ScraperLogger, capture_screenshot
from sims.playwright_adapter import PlaywrightAdapter

from sims.logging_config import get_logger

logger = get_logger("scraper_tigo", "scraper_tigo.log")

PROVEEDOR_TIGO_ID = 1  # TIGO


class HardBlockError(Exception):
    """Pantalla de bloqueo/captcha duro detectada: abortar y reintentar desde cero."""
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


def _parse_bs(texto: str) -> str:
    """
    Extrae un número de un texto como 'Bs 123.456,78' -> '123456.78'
    Lo devolvemos como string (tal como tu tabla 'consumo' acepta TEXT).
    """
    NUM_RE = re.compile(r'([0-9]+(?:[.,][0-9]+)*)')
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
    hora = now.time()
    sql = """
        INSERT INTO consumos (fecha, hora, id_sims, unidad, consumo, activo, fecha_exp)
        VALUES (%s, %s, %s, %s, %s, TRUE, %s)
    """
    params = [fecha, hora, int(id_sims), 'BS', str(consumo_text), fecha_exp]
    with transaction.atomic():
        with connection.cursor() as cur:
            cur.execute(sql, params)


def login_tigo(browser: PlaywrightAdapter, scraper_log: ScraperLogger, email: str, password: str):
    """
    Login en https://micuenta.tigobusiness.com.bo/
    """
    URL = "https://micuenta.tigobusiness.com.bo/"
    
    # Selectores CSS (convertidos desde XPath)
    LOGIN_LANDING = 'a[href*="login"]'  # Aproximación, ajustar según HTML real
    EMAIL_INPUT = '#email'
    PASS_INPUT = 'input[type="password"]'
    PASS_SUBMIT = 'button[type="submit"]'
    POST_LOGIN_CARD = 'div.card a'  # Aproximación
    
    scraper_log.log_step("Opening Tigo Business", URL)
    browser.goto(URL)
    browser.wait_for_load_state("networkidle")
    
    # 1) Landing - click login
    scraper_log.log_step("Clicking login button", "Landing page")
    try:
        browser.click(LOGIN_LANDING, timeout=15000)
    except Exception as e:
        logger.warning(f"Login button not found or already in login page: {e}")
    
    # 2) Email
    scraper_log.log_step("Entering email", f"Email: {email[:3]}***")
    browser.wait_for_selector(EMAIL_INPUT, timeout=15000)
    browser.fill(EMAIL_INPUT, email)
    browser.press(EMAIL_INPUT, "Enter")
    browser.wait_for_timeout(500)
    
    # 3) Password
    scraper_log.log_step("Entering password", "Submitting credentials")
    browser.wait_for_selector(PASS_INPUT, timeout=15000)
    browser.fill(PASS_INPUT, password)
    browser.click(PASS_SUBMIT, timeout=12000)
    browser.wait_for_timeout(1000)
    
    # 4) Post-login card
    scraper_log.log_step("Clicking post-login card", "Accessing dashboard")
    try:
        browser.wait_for_selector(POST_LOGIN_CARD, timeout=20000)
        browser.click(POST_LOGIN_CARD, timeout=8000)
    except Exception as e:
        logger.info(f"Post-login card not clickable: {e}")
    
    scraper_log.log_step("Login completed", "Successfully authenticated")


def extract_data_tigo(browser: PlaywrightAdapter, scraper_log: ScraperLogger, job_id: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Extrae datos de todas las cuentas y SIMs TIGO
    """
    # Selectores CSS
    BTN_IR = 'a[href*="consulta"]'  # Aproximación
    CONTRACT_INPUT = '#contract'
    CONTRACT_SUG = '#suggestionsContract li label'
    IR_PASO_SIGUIENTE = 'button:has-text("Paso siguiente")'  # Playwright text selector
    LINE_INPUT = '#line'
    SALDO = '#tab-1 h2 span'
    
    accounts, total = _accounts_with_tigo_sims()
    rows_out: List[Dict[str, Any]] = []
    done_ok = 0
    
    scraper_log.set_total_items(total)
    scraper_log.log_step("Initialization", f"Found {accounts.count()} accounts with {total} total SIMs")
    
    # Ir al panel inicial
    try:
        scraper_log.log_step("Opening query panel", "Clicking IR button")
        browser.click(BTN_IR, timeout=15000)
        scraper_log.log_step("Query panel opened", "Successfully navigated to panel")
    except Exception as e:
        scraper_log.log_warning("IR button click skipped", f"Already in panel: {e}")
    
    # Bucle por CUENTAS
    sims_procesadas = 0
    for c_idx, cuenta in enumerate(accounts, start=1):
        nro = str(cuenta.nro_cuenta)
        scraper_log.log_step(f"Processing account {nro}", f"Account {c_idx}/{accounts.count()}")
        
        try:
            # Escribir contrato
            browser.wait_for_timeout(1000)
            browser.fill(CONTRACT_INPUT, nro)
            browser.wait_for_timeout(500)
            
            # Seleccionar sugerencia
            try:
                browser.click(CONTRACT_SUG, timeout=6000)
                browser.wait_for_timeout(200)
            except Exception:
                browser.press(CONTRACT_INPUT, "Enter")
                browser.wait_for_timeout(150)
            
            # Paso siguiente
            browser.click(IR_PASO_SIGUIENTE, timeout=12000)
            browser.wait_for_timeout(500)
            
        except Exception as e:
            screenshot = capture_screenshot(browser.page, f"CONTRACT-{nro}", job_id or "unknown")
            scraper_log.log_item_error(f"Account {nro}", e, screenshot)
            continue
        
        # SIMs de la cuenta
        sims_list = list(_sims_of_account_tigo(cuenta))
        sims_count = len(sims_list)
        
        for s_idx, sim in enumerate(sims_list, start=1):
            instancia = (sim.instancia or "").strip()
            scraper_log.log_item_start(f"SIM {instancia}", sims_procesadas + 1)
            
            if not instancia:
                row = {"instancia": None, "error": "instancia vacía"}
                rows_out.append(row)
                continue
            
            try:
                # Escribir instancia
                browser.fill(LINE_INPUT, instancia)
                browser.wait_for_timeout(500)
                
                # Esperar y leer saldo
                browser.wait_for_selector(SALDO, timeout=12000)
                saldo_txt = browser.get_text(SALDO)
                consumo_bs = _parse_bs(saldo_txt)
                
                # Insertar en DB
                try:
                    _insert_consumo_bs(sim.id_sims, consumo_bs, fecha_exp=None)
                    done_ok += 1
                    sims_procesadas += 1
                    scraper_log.log_item_success(f"SIM {instancia}", f"Saldo: {consumo_bs} BS")
                except Exception as ex_db:
                    logger.exception(f"Error insertando consumo: {ex_db}")
                    scraper_log.log_item_error(f"SIM {instancia} (DB insert)", ex_db, None)
                
                row = {"instancia": instancia, "saldo": consumo_bs, "error": None}
                rows_out.append(row)
                
                # Update progress
                if job_id:
                    progress.update(job_id, {
                        "progress": int((sims_procesadas or 0) * 100 / (total or 1)),
                        "ok": done_ok,
                        "total": total or 1
                    })
                
            except Exception as e:
                screenshot = capture_screenshot(browser.page, f"SIM-{instancia}", job_id or "unknown")
                scraper_log.log_item_error(f"SIM {instancia}", e, screenshot)
                row = {"instancia": instancia, "error": str(e)}
                rows_out.append(row)
    
    scraper_log.finalize(success=True, message=f"Processed {done_ok}/{total} SIMs successfully")
    return rows_out


def run_tigo_playwright(job_id: Optional[str] = None, headless: bool = True,
                       email: Optional[str] = None, password: Optional[str] = None,
                       max_restarts: int = 3) -> str:
    logger.info("Starting TIGO Playwright Scraper")
    """
    Ejecuta el scraper TIGO usando Playwright
    """
    # Credenciales (desde el entorno / .env)
    if not email:
        email = os.getenv("TIGO_EMAIL", "")
    if not password:
        password = os.getenv("TIGO_PASSWORD", "")
    if not email or not password:
        raise ValueError("Faltan credenciales. Define TIGO_EMAIL y TIGO_PASSWORD en el entorno.")
    
    last_err = None
    for attempt in range(1, max_restarts + 1):
        try:
            progress.update(job_id, {"step": f"Intento {attempt}/{max_restarts} (Playwright)…"})
            
            with PlaywrightAdapter(headless=headless, job_id=job_id) as browser:
                scraper_log = ScraperLogger(job_id or "unknown", "TIGO-PLAYWRIGHT", total_items=0)
                
                # Login
                login_tigo(browser, scraper_log, email, password)
                
                # Extraer datos
                resultados = extract_data_tigo(browser, scraper_log, job_id)
                
                # Finalizar
                payload = {
                    "titulo": "LOGIN_OK",
                    "title": "tigo_playwright",
                    "data": resultados
                }
                
                progress.set_done(job_id, title="Reporte SIMs TIGO (Playwright)")
                return json.dumps(payload, ensure_ascii=False)
                
        except HardBlockError as e:
            last_err = e
            progress.update(job_id, {"step": f"Bloqueo detectado (intento {attempt}). Reiniciando…"})
            time.sleep(5.0)
            continue
        except Exception as e:
            last_err = e
            progress.update(job_id, {"step": f"Error {e.__class__.__name__}: {e}. Reintentando…"})
            time.sleep(5.0)
            continue
    
    progress.set_error(job_id, f"Abortado tras {max_restarts} intentos. Último error: {last_err}")
    return "FAILED"
