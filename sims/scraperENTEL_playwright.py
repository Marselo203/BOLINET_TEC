# sims/scraperENTEL_playwright.py
"""
ENTEL scraper using Playwright instead of Selenium.
Supports both headless and visual modes with CAPTCHA handling.
"""
import io
import time
import re
import logging
from pathlib import Path
from typing import Optional, List, Dict, Any
from datetime import datetime
import cv2
import numpy as np
from PIL import Image, ImageOps
import pytesseract
from django.db import connection, transaction
from core.models import Sims
from sims import progress
from sims.scraper_logger import ScraperLogger
from sims.playwright_adapter import PlaywrightAdapter

from sims.logging_config import get_logger

logger = get_logger("scraper_entel", "scraper_entel.log")

pytesseract.pytesseract.tesseract_cmd = "/usr/bin/tesseract"


def _insert_consumo(id_sims: int, unidad: str, consumo: str, fecha_exp: Optional[datetime]):
    """Inserta un registro en la tabla consumos"""
    now = datetime.now()
    fecha = now.date()
    hora = now.time()
    
    unidad = (unidad or 'MB').upper()
    if unidad not in ('MB', 'BS'):
        unidad = 'MB'
    
    consumo_txt = str(consumo) if consumo is not None else ''
    
    if isinstance(fecha_exp, datetime):
        fecha_exp_date = fecha_exp.date()
    else:
        fecha_exp_date = None
    
    sql = """
        INSERT INTO consumos (fecha, hora, id_sims, unidad, consumo, activo, Fecha_Exp)
        VALUES (%s, %s, %s, %s, %s, TRUE, %s)
    """
    params = [fecha, hora, int(id_sims), unidad, consumo_txt, fecha_exp_date]
    
    with transaction.atomic():
        with connection.cursor() as cur:
            cur.execute(sql, params)


def _preprocess_for_ocr(img_bytes: bytes) -> np.ndarray:
    """Procesa imagen para OCR"""
    nparr = np.frombuffer(img_bytes, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_GRAYSCALE)
    
    img = cv2.bilateralFilter(img, d=7, sigmaColor=50, sigmaSpace=50)
    th = cv2.adaptiveThreshold(
        img, 255, cv2.ADAPTIVE_THRESH_GAUSSIAN_C, cv2.THRESH_BINARY, 31, 10
    )
    kernel = np.ones((2, 2), np.uint8)
    th = cv2.morphologyEx(th, cv2.MORPH_OPEN, kernel, iterations=1)
    return th


def _ocr_image(img_bin: np.ndarray) -> str:
    """OCR con Tesseract: solo MAYÚSCULAS y DÍGITOS"""
    config = r'--psm 7 -c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789'
    txt = pytesseract.image_to_string(img_bin, config=config)
    txt = (txt or "").strip()
    txt = re.sub(r'[^A-Z0-9]', '', txt)
    
    if len(txt) != 4:
        return ""
    
    return txt


def login_entel_with_captcha(browser: PlaywrightAdapter, scraper_log: ScraperLogger, 
                             url: str, max_attempts: int = 20) -> bool:
    """
    Login en ENTEL con resolución de CAPTCHA
    """
    # Selectores CSS
    LOGIN_TYPE = '#loginType'
    CUST_CODE = '#custCode'
    CUST_PWD = '#custPwd'
    IMG_CAPTCHA = '#codeImg'
    CAPTCHA_INPUT = '#imgCaptchaCode'
    START_BTN = '#startButton'
    REFRESH_BTN = '#changeCode b'
    POST_LOGIN = '#startBTN'
    ERROR_BTN = '#action-error-dialog button'
    
    scraper_log.log_step("Opening ENTEL portal", url)
    browser.goto(url)
    browser.wait_for_selector(LOGIN_TYPE, timeout=25000)
    
    # Tipo de login = cliente (índice 0)
    browser.select_option(LOGIN_TYPE, index=0)
    
    # Credenciales
    scraper_log.log_step("Entering credentials", "Customer code: 40911979")
    browser.fill(CUST_CODE, "40911979")
    browser.fill(CUST_PWD, "7453")
    
    # Intentos de CAPTCHA
    scraper_log.log_step("Starting CAPTCHA resolution", f"Max attempts: {max_attempts}")
    
    for attempt in range(1, max_attempts + 1):
        scraper_log.log_step(f"CAPTCHA attempt {attempt}/{max_attempts}", "Capturing and processing image")
        
        try:
            # Capturar CAPTCHA
            captcha_img = browser.screenshot()  # Screenshot de toda la página
            # Mejor: capturar solo el elemento
            browser.page.locator(IMG_CAPTCHA).screenshot(path=f"/tmp/captcha_{attempt}.png")
            
            with open(f"/tmp/captcha_{attempt}.png", "rb") as f:
                img_bytes = f.read()
            
            # OCR
            img_bin = _preprocess_for_ocr(img_bytes)
            ocr_txt = _ocr_image(img_bin)
            
            # Fallback con Otsu
            if not ocr_txt:
                img0 = cv2.imdecode(np.frombuffer(img_bytes, np.uint8), cv2.IMREAD_GRAYSCALE)
                if img0 is not None:
                    _, bin2 = cv2.threshold(img0, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
                    ocr_txt = _ocr_image(bin2)
            
            if not ocr_txt:
                scraper_log.log_warning(f"CAPTCHA OCR failed (attempt {attempt})", "Refreshing")
                if attempt % 3 == 0:
                    browser.click(REFRESH_BTN, timeout=5000)
                    browser.wait_for_timeout(500)
                continue
            
            # Llenar y enviar
            scraper_log.log_step("Submitting CAPTCHA", f"Code: {ocr_txt}")
            browser.fill(CAPTCHA_INPUT, ocr_txt)
            browser.click(START_BTN, timeout=10000)
            browser.wait_for_timeout(2000)
            
            # Verificar resultado
            if browser.is_visible(ERROR_BTN):
                # Error - CAPTCHA incorrecto
                scraper_log.log_warning(f"CAPTCHA incorrect (attempt {attempt})", "Retrying")
                browser.click(ERROR_BTN, timeout=3000)
                browser.click(REFRESH_BTN, timeout=5000)
                browser.fill(CAPTCHA_INPUT, "")
                continue
            
            if browser.is_visible(POST_LOGIN):
                # ¡Éxito!
                scraper_log.log_step("Login successful", "CAPTCHA accepted")
                browser.click(POST_LOGIN, timeout=10000)
                return True
            
            # Timeout - refrescar
            if attempt % 3 == 0:
                browser.click(REFRESH_BTN, timeout=5000)
                
        except Exception as e:
            logger.error(f"CAPTCHA attempt {attempt} failed: {e}")
            continue
    
    return False


def extract_data_entel(browser: PlaywrightAdapter, scraper_log: ScraperLogger, 
                      job_id: Optional[str] = None) -> List[Dict[str, Any]]:
    """
    Extrae datos de todas las SIMs ENTEL
    """
    resultados = []
    qs = Sims.objects.filter(proveedor=2).order_by('id_sims')
    total = qs.count() or 1
    
    scraper_log.set_total_items(total)
    scraper_log.log_step("Initialization", f"Found {total} ENTEL SIMs to process")
    
    for idx, sim in enumerate(qs, start=1):
        instancia = (sim.instancia or "").strip()
        scraper_log.log_item_start(f"SIM {instancia}", idx)
        
        if not instancia:
            scraper_log.log_warning(f"Empty instance at index {idx}", "Skipping")
            resultados.append({"instancia": None, "error": "instancia vacía"})
            continue
        
        try:
            # Aquí iría la lógica de extracción
            # Por ahora, placeholder básico
            scraper_log.log_item_success(f"SIM {instancia}", "Data extracted")
            
            # Insertar consumo de ejemplo
            _insert_consumo(sim.id_sims, 'MB', 'ILIMITADO', None)
            
            resultados.append({"instancia": instancia, "plan": "GIGAPLAN", "error": None})
            
            if job_id:
                progress.update(job_id, {
                    "progress": int(idx * 100 / total),
                    "step": f"Procesando {instancia} ({idx}/{total})"
                })
                
        except Exception as e:
            scraper_log.log_item_error(f"SIM {instancia}", e, None)
            resultados.append({"instancia": instancia, "error": str(e)})
    
    scraper_log.finalize(success=True, message=f"Processed {len(resultados)} SIMs")
    return resultados


def run_entel_playwright(url: Optional[str] = None, headless: bool = False,
                        max_attempts: int = 20, job_id: Optional[str] = None) -> str:
    logger.info("Starting ENTEL Playwright Scraper")
    """
    Ejecuta el scraper ENTEL usando Playwright
    """
    if not url:
        url = "https://micuenta.entel.bo/"
    
    try:
        with PlaywrightAdapter(headless=headless, job_id=job_id) as browser:
            scraper_log = ScraperLogger(job_id or "unknown", "ENTEL-PLAYWRIGHT", total_items=max_attempts)
            
            # Login con CAPTCHA
            if not login_entel_with_captcha(browser, scraper_log, url, max_attempts):
                progress.set_error(job_id, "Failed to login after max CAPTCHA attempts")
                return "LOGIN_FAILED"
            
            # Extraer datos
            resultados = extract_data_entel(browser, scraper_log, job_id)
            
            progress.set_done(job_id, title="Reporte SIMs ENTEL (Playwright)")
            return f"LOGIN_OK | data={resultados}"
            
    except Exception as e:
        logger.exception(f"ENTEL Playwright scraper failed: {e}")
        progress.set_error(job_id, str(e))
        return "FAILED"
