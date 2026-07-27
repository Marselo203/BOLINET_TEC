# sims/scrapperTIGO.py
# -*- coding: utf-8 -*-

import os
import re
import time
import json
import io
import base64
import contextlib
import tempfile
import traceback
from pathlib import Path
from dataclasses import dataclass
from datetime import datetime
from typing import Optional, List, Dict, Any, Callable, Union, Sequence, Tuple

from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.remote.webdriver import WebDriver
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.firefox.service import Service

from django.conf import settings
from django.db import transaction, connection
from django.utils import timezone  # ✅ TZ-aware
from core.models import Sims, Cuenta, CuentasTigoSims  # ORM

from sims import progress
from sims.scraper_logger import ScraperLogger, capture_screenshot
from sims.logging_config import get_logger
from PIL import Image

# Vista de desarrollador: transmite screenshots en vivo al front SOLO en DEBUG.
# En producción (headless, sin GUI) queda apagado para no gastar recursos.
DEV_VIEW = bool(getattr(settings, "DEBUG", False))


# =========================
# Config / Const
# =========================
logger = get_logger("scraper_tigo", "scraper_tigo.log")

PROVEEDOR_TIGO_ID = 2  # TIGO

# Pantalla dura (h1)
BLOCK_XP = '//*[@id="root"]/div/div[3]/h1'

RETRIES_HARD = 2
SLEEP_AFTER_REFRESH = 1.5

NUM_RE = re.compile(r'([0-9]+(?:[.,][0-9]+)*)')


def _system_user_id() -> Optional[int]:
    """
    Si consumos.created_by_id / updated_by_id son NOT NULL,
    define SCRAPER_USER_ID o SYSTEM_USER_ID en el entorno.
    """
    v = os.getenv("SCRAPER_USER_ID") or os.getenv("SYSTEM_USER_ID")
    if not v:
        return None
    try:
        n = int(v)
        return n if n > 0 else None
    except Exception:
        return None


SYSTEM_USER_ID = _system_user_id()


# =========================
# Errors / Trace
# =========================
class HardBlockError(Exception):
    """Pantalla de bloqueo/captcha duro detectada (o challenge persistente)."""
    pass

class RestartRequiredException(Exception):
    def __init__(self, c_idx, s_idx, rows_out, done_ok, sims_procesadas, last_err_msg=""):
        self.c_idx = c_idx
        self.s_idx = s_idx
        self.rows_out = rows_out
        self.done_ok = done_ok
        self.sims_procesadas = sims_procesadas
        self.last_err_msg = last_err_msg
        super().__init__(f"Restart required from account {c_idx}, sim {s_idx} after 3 consecutive errors. Last error: {last_err_msg}")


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


def _page_title(driver: WebDriver) -> str:
    try:
        return driver.title or ""
    except Exception:
        return ""

def _probe_xpaths(driver: WebDriver, probes: Dict[str, str]) -> Dict[str, Any]:
    """
    Devuelve si cada xpath está presente/visible + conteo.
    """
    out: Dict[str, Any] = {}
    for name, xp in probes.items():
        try:
            els = driver.find_elements(By.XPATH, xp)
            out[name] = {
                "count": len(els),
                "visible": any(e.is_displayed() for e in els),
            }
        except Exception as e:
            out[name] = {"error": f"{e.__class__.__name__}: {e}"}
    # info útil extra
    try:
        out["_iframes"] = len(driver.find_elements(By.TAG_NAME, "iframe"))
    except Exception:
        pass
    return out

@dataclass
class StepFailed(Exception):
    step_name: str
    phase: str            # PRE / ACTION / POST / CHECK
    attempt: int
    url: str
    ready_state: str
    title: str
    msg: str
    cause: str = ""
    probes: Optional[Dict[str, Any]] = None
    artifacts: Optional[Dict[str, str]] = None

    def __str__(self):
        base = (f"{self.msg} | step={self.step_name} phase={self.phase} "
                f"attempt={self.attempt} url={self.url} readyState={self.ready_state} title={self.title}")
        if self.cause:
            base += f" | cause={self.cause}"
        if self.artifacts:
            base += f" | artifacts={self.artifacts}"
        if self.probes:
            base += f" | probes={self.probes}"
        return base


_current_step = None


@contextlib.contextmanager
def trace_step(step_name: str):
    global _current_step
    prev = _current_step
    _current_step = step_name
    try:
        yield
    finally:
        _current_step = prev


def _ready_state(driver: WebDriver) -> str:
    try:
        return driver.execute_script("return document.readyState") or ""
    except Exception:
        return ""


def _nowstamp():
    return datetime.now().strftime("%Y%m%d-%H%M%S")


def capture_artifacts(driver: WebDriver, prefix: str):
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


# =========================
# CAPTCHA / Challenge detect (MANUAL)
# =========================
CAPTCHA_XPATHS = [
    # reCAPTCHA
    "//iframe[contains(@src,'recaptcha') or contains(@title,'reCAPTCHA')]",
    "//*[contains(@class,'g-recaptcha') or contains(@id,'recaptcha')]",
    # hCaptcha
    "//iframe[contains(@src,'hcaptcha') or contains(@title,'hCaptcha')]",
    "//*[contains(@class,'h-captcha') or contains(@id,'hcaptcha')]",
    # Texto genérico
    "//*[contains(translate(., 'CAPTCHA', 'captcha'), 'captcha')]",
    "//*[contains(translate(., 'VERIFICACION', 'verificacion'), 'verificacion')]",
    "//*[contains(translate(., 'VERIFICACIÓN', 'verificación'), 'verificación')]",
]


def _is_block_visible(driver: WebDriver, wait: float = 0.3) -> bool:
    try:
        WebDriverWait(driver, wait).until(
            EC.presence_of_element_located((By.XPATH, BLOCK_XP))
        )
        els = driver.find_elements(By.XPATH, BLOCK_XP)
        return any(e.is_displayed() for e in els)
    except Exception:
        return False


def _is_any_xpath_visible(driver: WebDriver, xpaths: List[str]) -> bool:
    for xp in xpaths:
        try:
            els = driver.find_elements(By.XPATH, xp)
            if any(e.is_displayed() for e in els):
                return True
        except Exception:
            continue
    return False


def is_captcha_or_block_present(driver: WebDriver) -> bool:
    return _is_block_visible(driver, wait=0.2) or _is_any_xpath_visible(driver, CAPTCHA_XPATHS)


def wait_until_captcha_clears(
    driver: WebDriver,
    job_id: Optional[str],
    expected_xpath: Union[str, Sequence[str]],
    timeout: int = 900,
    poll: float = 2.0,
    step_label: str = "CAPTCHA",
):
    expected_xps = [expected_xpath] if isinstance(expected_xpath, str) else list(expected_xpath)

    # Primero verificar si el elemento esperado YA está visible (caso común)
    try:
        wait_visible_any(driver, expected_xps, timeout=2)
        # Si llegamos aquí, el elemento está visible - retornar inmediatamente
        if job_id:
            try:
                progress.update(job_id, {
                    "step": f"{step_label}: elemento ya visible, continuando…",
                    "captcha_required": False
                })
            except Exception:
                pass
        return
    except Exception:
        # Elemento no visible aún, continuar con la lógica de espera
        pass

    start = time.time()
    warned = False
    last_hb = 0.0

    def _heartbeat(state: str):
        """Reporta al front QUÉ está pasando mientras espera (para depurar el hang)."""
        nonlocal last_hb
        if not job_id:
            return
        now = time.time()
        if (now - last_hb) < 5.0:
            return
        last_hb = now
        elapsed = int(now - start)
        probes = _probe_xpaths(driver, {f"esperado[{i}]": xp for i, xp in enumerate(expected_xps)})
        visibles = [k for k, v in probes.items() if isinstance(v, dict) and v.get("visible")]
        ts = datetime.now().strftime("%H:%M:%S")
        line = (f"[{ts}] ⏳ {step_label} [{state}] +{elapsed}s "
                f"url={driver.current_url} title={_page_title(driver)!r} "
                f"readyState={_ready_state(driver)} visibles={visibles or 'ninguno'}")
        try:
            progress.update(job_id, {
                "step": f"{step_label}: esperando… (+{elapsed}s) [{state}]",
                "log_lines": [line],
            })
            _capture_and_send_screenshot(driver, job_id, f"{step_label}_{state}")
        except Exception:
            pass

    while (time.time() - start) < timeout:
        if is_captcha_or_block_present(driver):
            if job_id and not warned:
                try:
                    progress.update(job_id, {
                        "step": f"{step_label}: CAPTCHA/bloqueo detectado. Operador debe resolver manualmente.",
                        "captcha_required": True
                    })
                except Exception:
                    pass
                warned = True

            if job_id:
                try:
                    _capture_and_send_screenshot(driver, job_id, f"{step_label}_DETECTED", force=True)
                except Exception:
                    pass

            _heartbeat("captcha")
            time.sleep(poll)
            continue

        try:
            # ✅ si NO hay captcha, esperamos que exista cualquiera de los xpaths esperados
            wait_visible_any(driver, expected_xps, timeout=5)
            if job_id:
                try:
                    progress.update(job_id, {
                        "step": f"{step_label}: verificación OK. Continuando…",
                        "captcha_required": False
                    })
                except Exception:
                    pass
            return
        except Exception:
            _heartbeat("buscando-elemento")
            time.sleep(0.8)

    # ✅ error claro + evidencia
    art = {}
    try:
        art = capture_artifacts(driver, prefix=f"TIMEOUT-{step_label}")
    except Exception:
        pass

    probes = _probe_xpaths(driver, {f"expected[{i}]": xp for i, xp in enumerate(expected_xps)})
    raise HardBlockError(
        f"{step_label}: timeout {timeout}s. "
        f"url={driver.current_url} readyState={_ready_state(driver)} title={_page_title(driver)} "
        f"expected={expected_xps} probes={probes} artifacts={art}"
    )


def guard_manual_challenge(driver: WebDriver, job_id: Optional[str], expected_xpath: str, label: str):
    if is_captcha_or_block_present(driver):
        wait_until_captcha_clears(driver, job_id, expected_xpath=expected_xpath, step_label=label)


def _assert_no_block(driver: WebDriver):
    if _is_block_visible(driver, wait=0.3):
        raise HardBlockError("Pantalla de bloqueo/captcha duro visible.")


# =========================
# Waits / UI helpers
# =========================
def _wait(driver: WebDriver, timeout=8):
    return WebDriverWait(driver, timeout, poll_frequency=0.15)


def wait_visible_any(driver: WebDriver, xpaths: Sequence[str], timeout: int = 12) -> Tuple[Any, str]:
    end = time.time() + timeout
    last_err = None
    while time.time() < end:
        for xp in xpaths:
            try:
                els = driver.find_elements(By.XPATH, xp)
                for el in els:
                    if el.is_displayed():
                        return el, xp
            except Exception as e:
                last_err = e
        time.sleep(0.2)

    raise WaitError(
        step=_current_step or "UNKNOWN",
        xpath=" OR ".join(xpaths),
        timeout=timeout,
        url=driver.current_url,
        ready_state=_ready_state(driver),
        msg=f"Timeout esperando cualquiera de: {xpaths}. last_err={last_err}"
    )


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


def wait_page_load(driver: WebDriver, timeout: int = 25):
    """Evita cuelgues: siempre con timeout."""
    try:
        WebDriverWait(driver, timeout).until(
            lambda d: (d.execute_script("return document.readyState") or "") == "complete"
        )
    except Exception:
        pass


def wait_and_click(driver: WebDriver, xpath: str, timeout: int = 10, pause_after: float = 0.15):
    el = wait_clickable(driver, xpath, timeout=timeout)
    driver.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
    try:
        el.click()
    except Exception:
        driver.execute_script("arguments[0].click();", el)
    if pause_after:
        time.sleep(pause_after)
    return el


def human_clear(el):
    try:
        el.click()
    except Exception:
        pass
    try:
        el.send_keys(Keys.CONTROL, "a")
        el.send_keys(Keys.BACKSPACE)
    except Exception:
        try:
            el.clear()
        except Exception:
            pass


def human_type(el, text: str, delay: float = 0.02):
    for ch in text:
        el.send_keys(ch)
        time.sleep(delay)


def type_xpath_ex(driver: WebDriver, xpath: str, text: str, timeout: int = 12,
                 clear_first: bool = True, pause_after: float = 0.15):
    el = wait_visible(driver, xpath, timeout=timeout)
    driver.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
    if clear_first:
        human_clear(el)
    human_type(el, text, delay=0.02)
    if pause_after:
        time.sleep(pause_after)
    return el


def text_of_ex(driver: WebDriver, xpath: str, timeout: int = 12) -> str:
    el = wait_visible(driver, xpath, timeout=timeout)
    return (el.text or "").strip()


def _dismiss_suggestions(driver: WebDriver, X_CONTRACT_INPUT: str):
    """Cierra dropdown/overlay de sugerencias que a veces tapa botones."""
    try:
        contract_input = driver.find_element(By.XPATH, X_CONTRACT_INPUT)
        driver.execute_script("arguments[0].blur();", contract_input)
        time.sleep(0.2)
    except Exception:
        pass
    try:
        driver.execute_script("document.body.click();")
        time.sleep(0.2)
    except Exception:
        pass


# =========================
# DEV VIEW: Screenshot stream (solo DEBUG)
# =========================
_last_screenshot_time = 0.0


def _capture_and_send_screenshot(driver: WebDriver, job_id: Optional[str], step_name: str, force: bool = False):
    """Transmite un screenshot en vivo al front. Solo activo en DEBUG (dev)."""
    global _last_screenshot_time
    if not job_id or not DEV_VIEW:
        return

    now = time.time()
    if not force and (now - _last_screenshot_time) < 1.0:
        return

    try:
        png_bytes = driver.get_screenshot_as_png()
        img = Image.open(io.BytesIO(png_bytes))
        img.thumbnail((1280, 720), Image.Resampling.LANCZOS)

        buffer = io.BytesIO()
        img.convert("RGB").save(buffer, format="JPEG", quality=75, optimize=True)
        jpeg_bytes = buffer.getvalue()

        screenshot_b64 = base64.b64encode(jpeg_bytes).decode("utf-8")
        progress.update(job_id, {
            "dev_view": True,
            "screenshot": screenshot_b64,
            "screenshot_step": step_name,
            "screenshot_size": len(jpeg_bytes)
        })
        _last_screenshot_time = now
    except Exception as e:
        logger.warning(f"Failed to capture/send screenshot for '{step_name}': {e}")


# =========================
# Selenium driver
# =========================
def _setup_driver(headless: bool = True):
    """
    Firefox headless. La "vista de desarrollador" se hace por screenshots en vivo
    (DEV_VIEW), no por Xvfb/VNC — el server de producción no tiene entorno gráfico.
    """
    logger.info(f"Setting up Firefox driver. Headless={headless}")

    opts = Options()
    if headless:
        opts.add_argument("--headless")

    candidatos = [
        "/snap/firefox/current/usr/lib/firefox/firefox",
        "/usr/lib/firefox/firefox",
    ]
    for p in candidatos:
        if os.path.isfile(p) and os.access(p, os.X_OK):
            opts.binary_location = p
            logger.info(f"Found Firefox binary at: {p}")
            break
    else:
        raise RuntimeError("No encuentro el binario REAL de Firefox. Revisa rutas de Firefox.")

    gecko_path = "/snap/bin/geckodriver"
    log_path = "/srv/django/BOLINET_TEC/logs/geckodriver_tigo.log"

    # Define local TMPDIR in HOME to allow Snap Firefox access (it cannot read /srv/...)
    local_tmp = os.path.join(os.path.expanduser("~"), 'scraper_tmp')
    os.makedirs(local_tmp, exist_ok=True)

    import tempfile
    old_tmpdir = os.environ.get("TMPDIR")
    os.environ["TMPDIR"] = local_tmp
    tempfile.tempdir = local_tmp

    env = os.environ.copy()
    env["TMPDIR"] = local_tmp
    env["HOME"] = os.environ.get("HOME", "/tmp")

    if headless:
        env["MOZ_HEADLESS"] = "1"
        env.pop("DISPLAY", None)
        env.pop("XAUTHORITY", None)
    else:
        env.pop("MOZ_HEADLESS", None)

    service = Service(executable_path=gecko_path, log_output=log_path, env=env)

    try:
        driver = webdriver.Firefox(service=service, options=opts)
    except Exception as driver_err:
        log_tail = ""
        if os.path.exists(log_path):
            with open(log_path, "r", encoding="utf-8", errors="replace") as f:
                log_tail = "".join(f.readlines()[-20:])

        # Restore old tmpdir before crashing
        if old_tmpdir:
            os.environ["TMPDIR"] = old_tmpdir
        else:
            os.environ.pop("TMPDIR", None)

        raise Exception(f"{driver_err} | GeckoTail:\n{log_tail}")

    driver.set_page_load_timeout(45)

    if old_tmpdir:
        os.environ["TMPDIR"] = old_tmpdir
    else:
        os.environ.pop("TMPDIR", None)

    return driver


# =========================
# DB helpers (ADAPTADO A TU TABLA)
# =========================
def _parse_bs(texto: str) -> str:
    t = (texto or "").replace("\xa0", " ").strip()
    m = NUM_RE.search(t)
    if not m:
        return "0"
    num = m.group(1)
    num = num.replace(".", "").replace(",", ".")
    return num


def _insert_consumo_bs(id_sims: int, consumo_text: str, user_id: Optional[int] = None):
    """
    Tu tabla consumos tiene:
      created_at (timestamptz), updated_at (timestamptz),
      consumo_id (pk), fecha (date), hora (time),
      unidad (text), consumo (text), activo (bool),
      created_by_id (int), updated_by_id (int),
      id_sims (bigint)

    FIX FECHAS “RARAS”:
      - created_at/updated_at -> timezone.now() (UTC)
      - fecha/hora -> timezone.localtime(now_utc) (hora Bolivia)
    """
    now_utc = timezone.now()                 # aware UTC (si USE_TZ=True)
    now_local = timezone.localtime(now_utc)  # convertido a TIME_ZONE del proyecto

    fecha = now_local.date()                 # ✅ fecha local
    hora = now_local.time().replace(tzinfo=None)  # ✅ time sin tz (campo time)

    sql = """
        INSERT INTO consumos
            (created_at, updated_at, fecha, hora, unidad, consumo, activo, created_by_id, updated_by_id, id_sims)
        VALUES
            (%s, %s, %s, %s, %s, %s, TRUE, %s, %s, %s)
    """
    params = [now_utc, now_utc, fecha, hora, "BS", str(consumo_text), user_id, user_id, int(id_sims)]
    with transaction.atomic():
        with connection.cursor() as cur:
            cur.execute(sql, params)


# =========================
# ORM: cuentas/sims
# =========================
def _accounts_with_tigo_sims():
    qs = (Cuenta.objects
          .filter(activo=True, proveedor_id=PROVEEDOR_TIGO_ID)
          .filter(cuentastigosims__sim__proveedor_id=PROVEEDOR_TIGO_ID, cuentastigosims__sim__activo=True)
          .distinct()
          .order_by("nro_cuenta"))
    total_sims = (Sims.objects
                  .filter(proveedor_id=PROVEEDOR_TIGO_ID, activo=True, cuentastigosims__cuenta__in=qs)
                  .count())
    return qs, total_sims


def _sims_of_account_tigo(cuenta: Cuenta):
    return (Sims.objects
            .filter(proveedor_id=PROVEEDOR_TIGO_ID, activo=True, cuentastigosims__cuenta=cuenta)
            .only("id_sims", "instancia")
            .order_by("id_sims"))


# =========================
# Contract typing
# =========================
def safe_type_contract(driver: WebDriver, xpath: str, contract: str, retries: int = 3):
    last_err = None
    for attempt in range(retries):
        try:
            el = wait_visible(driver, xpath, timeout=15)
            driver.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
            time.sleep(0.2)
            human_clear(el)
            human_type(el, contract, delay=0.02)
            return True
        except Exception as e:
            last_err = e
            logger.warning(f"Error escribiendo contrato (intento {attempt+1}/{retries}): {e}")
            time.sleep(0.8)
    raise Exception(f"No se pudo escribir contrato tras {retries} intentos: {last_err}")


def _type_contract_and_pick(driver: WebDriver, X_CONTRACT_INPUT: str, X_CONTRACT_SUG_CHECK: str, nro: str):
    with trace_step("type_contract"):
        safe_type_contract(driver, X_CONTRACT_INPUT, nro)

    with trace_step("select_contract_suggestion"):
        try:
            safe_click_xpath_ex(driver, X_CONTRACT_SUG_CHECK, timeout=8, pause_after=0.1)
        except Exception:
            try:
                el = driver.find_element(By.XPATH, X_CONTRACT_INPUT)
                el.send_keys(Keys.ENTER)
                time.sleep(0.2)
            except Exception:
                pass

    _dismiss_suggestions(driver, X_CONTRACT_INPUT)


# =========================
# Robust step (con pausa manual captcha)
# =========================
def robust_step(
    driver: WebDriver,
    action_fn: Callable[[], Any],
    check_xpath: Union[str, Sequence[str]],
    retries: int = 5,
    step_name: str = "UnknownStep",
    job_id: Optional[str] = None,
    pre_xpath: Optional[Union[str, Sequence[str]]] = None,
    captcha_timeout: int = 900,
):
    last_exc = None
    check_xps = [check_xpath] if isinstance(check_xpath, str) else list(check_xpath)

    if pre_xpath is None:
        guard_xps = check_xps
    else:
        guard_xps = [pre_xpath] if isinstance(pre_xpath, str) else list(pre_xpath)

    for attempt in range(1, retries + 1):
        art = {}
        probes_base = {
            "BLOCK_XP": BLOCK_XP,
        }
        # agrega guard y check a probes
        for i, xp in enumerate(guard_xps):
            probes_base[f"guard[{i}]"] = xp
        for i, xp in enumerate(check_xps):
            probes_base[f"check[{i}]"] = xp

        try:
            logger.info(f"[{step_name}] Intento {attempt}/{retries}")

            # PRE
            try:
                wait_until_captcha_clears(driver, job_id, expected_xpath=guard_xps,
                                          timeout=captcha_timeout, poll=2.0, step_label=f"{step_name}_PRE")
            except Exception as e:
                art = capture_artifacts(driver, prefix=f"FAIL-{step_name}-PRE-{attempt}")
                raise StepFailed(
                    step_name=step_name, phase="PRE", attempt=attempt,
                    url=driver.current_url, ready_state=_ready_state(driver), title=_page_title(driver),
                    msg="Falló esperando condición PRE (guard_xpaths).",
                    cause=f"{e.__class__.__name__}: {e}",
                    probes=_probe_xpaths(driver, probes_base),
                    artifacts=art
                )

            # ACTION
            try:
                action_fn()
            except Exception as e:
                art = capture_artifacts(driver, prefix=f"FAIL-{step_name}-ACTION-{attempt}")
                raise StepFailed(
                    step_name=step_name, phase="ACTION", attempt=attempt,
                    url=driver.current_url, ready_state=_ready_state(driver), title=_page_title(driver),
                    msg="Falló ejecutando la acción del paso.",
                    cause=f"{e.__class__.__name__}: {e}",
                    probes=_probe_xpaths(driver, probes_base),
                    artifacts=art
                )

            # POST
            try:
                wait_until_captcha_clears(driver, job_id, expected_xpath=check_xps,
                                          timeout=captcha_timeout, poll=2.0, step_label=f"{step_name}_POST")
            except Exception as e:
                art = capture_artifacts(driver, prefix=f"FAIL-{step_name}-POST-{attempt}")
                raise StepFailed(
                    step_name=step_name, phase="POST", attempt=attempt,
                    url=driver.current_url, ready_state=_ready_state(driver), title=_page_title(driver),
                    msg="Falló esperando condición POST (check_xpaths).",
                    cause=f"{e.__class__.__name__}: {e}",
                    probes=_probe_xpaths(driver, probes_base),
                    artifacts=art
                )

            # CHECK
            try:
                wait_visible_any(driver, check_xps, timeout=20)
            except Exception as e:
                art = capture_artifacts(driver, prefix=f"FAIL-{step_name}-CHECK-{attempt}")
                raise StepFailed(
                    step_name=step_name, phase="CHECK", attempt=attempt,
                    url=driver.current_url, ready_state=_ready_state(driver), title=_page_title(driver),
                    msg="No apareció el elemento final esperado (check_xpaths).",
                    cause=f"{e.__class__.__name__}: {e}",
                    probes=_probe_xpaths(driver, probes_base),
                    artifacts=art
                )

            logger.info(f"[{step_name}] OK")
            return True

        except StepFailed as e:
            last_exc = e
            logger.warning(f"[{step_name}] {e}")

            try:
                _capture_and_send_screenshot(driver, job_id, f"FAIL_{step_name}_{e.phase}_{attempt}", force=True)
            except Exception:
                pass

            if attempt < retries:
                try:
                    driver.refresh()
                    time.sleep(2.5)
                except Exception:
                    pass
            else:
                break

        except Exception as e:
            last_exc = e
            logger.warning(f"[{step_name}] Falló intento {attempt}: {e}")
            try:
                _capture_and_send_screenshot(driver, job_id, f"FAIL_{step_name}_GEN_{attempt}", force=True)
            except Exception:
                pass
            if attempt < retries:
                try:
                    driver.refresh()
                    time.sleep(2.5)
                except Exception:
                    pass
            else:
                break

    raise Exception(f"Fatal error en paso '{step_name}' tras {retries} intentos: {last_exc}")


# =========================
# Lines view / SIM selection
# =========================
def ensure_lines_view(driver: WebDriver, X_LINE_INPUT: str, X_IR_PASO_SIGUIENTE: str):
    """Garantiza que exista #line. Si no existe, intenta Paso Siguiente una vez."""
    try:
        driver.find_element(By.XPATH, X_LINE_INPUT)
        return
    except Exception:
        pass

    try:
        safe_click_xpath_ex(driver, X_IR_PASO_SIGUIENTE, timeout=8, pause_after=0.3)
    except Exception:
        pass

    wait_visible(driver, X_LINE_INPUT, timeout=15)


def close_modal_if_visible(driver: WebDriver, xpath: str, retries: int = 3, delay: float = 1.0):
    for _ in range(retries):
        try:
            el = driver.find_element(By.XPATH, xpath)
            if el.is_displayed():
                el.click()
                time.sleep(0.2)
                return True
        except Exception:
            time.sleep(delay)
    return False


def _wait_instance_suggestion(driver: WebDriver, instancia: str, timeout: float = 3.0) -> None:
    """Pequeña espera (máx 3s) para que aparezcan sugerencias/checkbox de la instancia."""
    end = time.time() + timeout
    xp_check = f'//*[@id="check-{instancia}"]'
    xp_li = f"//ul//li[normalize-space(text())='{instancia}']"
    while time.time() < end:
        try:
            if driver.find_elements(By.XPATH, xp_check) or driver.find_elements(By.XPATH, xp_li):
                return
        except Exception:
            pass
        time.sleep(0.15)


def _select_instance(driver: WebDriver, instancia: str, X_LINE_INPUT: str) -> None:
    """
    Selección robusta para que NO se quede en X_LINE_INPUT sin avanzar.
    Estrategias:
      1) escribir instancia (clear real)
      2) esperar sugerencia/checkbox
      3) clickLine() si existe
      4) click en #check-<instancia>
      5) click por texto exacto en <li>
      6) teclado: ARROWDOWN + ENTER
    """
    with trace_step("type_line"):
        el_line = wait_visible(driver, X_LINE_INPUT, timeout=15)
        driver.execute_script("arguments[0].scrollIntoView({block:'center'});", el_line)
        time.sleep(0.15)
        human_clear(el_line)
        human_type(el_line, instancia, delay=0.02)
        time.sleep(0.2)

    _wait_instance_suggestion(driver, instancia, timeout=3.0)

    picked = False

    # A) JS function clickLine
    try:
        res = driver.execute_script(
            """
            if (typeof clickLine === 'function') {
                return clickLine(arguments[0]); // puede retornar undefined
            }
            return "__NOFN__";
            """,
            int(instancia)
        )
        if res != "__NOFN__":
            picked = True
            time.sleep(0.2)
    except Exception:
        pass

    # B) id check-<instancia>
    if not picked:
        try:
            target = driver.find_element(By.XPATH, f'//*[@id="check-{instancia}"]')
            driver.execute_script("arguments[0].scrollIntoView({block:'center'});", target)
            time.sleep(0.05)
            driver.execute_script("arguments[0].click();", target)
            picked = True
            time.sleep(0.2)
        except Exception:
            pass

    # C) texto exacto en <li>
    if not picked:
        try:
            safe_click_xpath_ex(driver, f"//ul//li[normalize-space(text())='{instancia}']",
                                timeout=5, pause_after=0.1)
            picked = True
            time.sleep(0.2)
        except Exception:
            pass

    # D) teclado
    if not picked:
        try:
            el_line = driver.find_element(By.XPATH, X_LINE_INPUT)
            el_line.send_keys(Keys.ARROW_DOWN)
            time.sleep(0.1)
            el_line.send_keys(Keys.ENTER)
            picked = True
            time.sleep(0.2)
        except Exception:
            pass

    if not picked:
        raise WaitError(
            step="select_instance_li",
            xpath=f'//*[@id="check-{instancia}"]',
            timeout=8,
            url=driver.current_url,
            ready_state=_ready_state(driver),
            msg="No se pudo seleccionar instancia (no aparece sugerencia/selector)"
        )


# =========================
# ✅ FIX: esperar hasta 8s a que el saldo cambie
# =========================
def wait_saldo_change(driver: WebDriver, X_SALDO: str, prev_text: str = "", timeout: int = 8) -> str:
    """
    Espera hasta `timeout` segundos a que el saldo:
      - sea distinto a prev_text (si prev_text no está vacío), o
      - sea no vacío
    Devuelve el texto final.
    """
    end = time.time() + timeout
    last = ""
    while time.time() < end:
        try:
            el = driver.find_element(By.XPATH, X_SALDO)
            txt = (el.text or "").strip()
            last = txt
            if prev_text:
                if txt and txt != prev_text:
                    return txt
            else:
                if txt:
                    return txt
        except Exception:
            pass
        time.sleep(0.25)
    return last


def _reopen_account_after_refresh(
    driver: WebDriver,
    X_CONTRACT_INPUT: str,
    X_CONTRACT_SUG_CHECK: str,
    X_IR_PASO_SIGUIENTE: str,
    X_LINE_INPUT: str,
    nro: str,
):
    _type_contract_and_pick(driver, X_CONTRACT_INPUT, X_CONTRACT_SUG_CHECK, nro)
    safe_click_xpath_ex(driver, X_IR_PASO_SIGUIENTE, timeout=12, pause_after=0.2)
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
    job_id: Optional[str] = None,
) -> str:
    """
    FIX:
      - Selección robusta de instancia
      - ✅ Espera hasta 8s después de seleccionar para que el saldo se actualice
    """
    def _attempt_once() -> str:
        ensure_lines_view(driver, X_LINE_INPUT, X_IR_PASO_SIGUIENTE)
        close_modal_if_visible(driver, '//*[@id="survey"]/div/div[1]/a', retries=2, delay=0.6)

        # leer saldo previo para detectar cambio real
        prev_saldo = ""
        try:
            prev_saldo = (driver.find_element(By.XPATH, X_SALDO).text or "").strip()
        except Exception:
            prev_saldo = ""

        _select_instance(driver, instancia, X_LINE_INPUT)

        # ✅ aquí está lo que pediste: esperar 8s a que cargue y cambie el saldo
        with trace_step("await_saldo_8s"):
            saldo_txt = wait_saldo_change(driver, X_SALDO, prev_text=prev_saldo, timeout=8)
            if not saldo_txt:
                # último intento “clásico”
                el = wait_visible(driver, X_SALDO, timeout=10)
                saldo_txt = (el.text or "").strip()
            return saldo_txt

    last_exc = None
    for _ in range(3):
        try:
            return _attempt_once()
        except Exception as e:
            last_exc = e
            time.sleep(0.4)

    # fallback refresh y reabrir cuenta
    try:
        driver.refresh()
    except Exception:
        pass
    time.sleep(1.2)

    try:
        wait_until_captcha_clears(driver, job_id=job_id, expected_xpath=X_CONTRACT_INPUT,
                                 timeout=900, poll=2.0, step_label=f"SIM_{instancia}_AFTER_REFRESH")
    except Exception:
        pass

    _reopen_account_after_refresh(driver, X_CONTRACT_INPUT, X_CONTRACT_SUG_CHECK,
                                  X_IR_PASO_SIGUIENTE, X_LINE_INPUT, nro_cuenta)

    return _attempt_once()


# =========================
# Obtain data
# =========================
def Obtain_Data(driver: WebDriver, job_id: Optional[str] = None, stream: bool = False, resume_state: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
    logger.info("Starting TIGO Scraper (Obtain_Data)")

    # ===== Selectores =====
    X_BTN_IR = '/html/body/div[1]/div/main/div/div/div[4]/div/div/div/div[1]/div/div/div/div/div[1]/div/div/div/div/div/div[3]/a'
    X_CONTRACT_INPUT = '//*[@id="contract"]'
    X_CONTRACT_SUG_CHECK = '//*[@id="suggestionsContract"]/ul/li/span/label'
    X_IR_PASO_SIGUIENTE = '/html/body/div[1]/div/main/div/div/div[4]/div[1]/div/div[3]/div/div[1]/div/div[2]/div/div/div[1]/div/div/div[6]/div[1]/a'
    X_LINE_INPUT = '//*[@id="line"]'
    X_SALDO = '//*[@id="tab-1"]/div[1]/div[2]/div/h2/span'
    X_BACK_1 = '/html/body/div[1]/div/main/div/div/div[4]/div/div/div/div[1]/div/div/div/div/div[2]/div[1]/a'
    X_BACK_2 = '/html/body/div[1]/div/main/div/div/div[4]/div[1]/div/div/div/div[1]/div/div/div/div/div/div[1]/div[1]/a'

    accounts, total = _accounts_with_tigo_sims()
    rows_out: List[Dict[str, Any]] = resume_state.get("rows_out", []) if resume_state else []
    done_ok = resume_state.get("done_ok", 0) if resume_state else 0
    sims_procesadas = resume_state.get("sims_procesadas", 0) if resume_state else 0

    start_c_idx = resume_state.get("c_idx", 1) if resume_state else 1
    start_s_idx = resume_state.get("s_idx", 1) if resume_state else 1
    consecutive_errors = 0

    # Logger enriquecido (alimenta "Pasos" y "Terminal" del front, igual que ENTEL)
    scraper_log = ScraperLogger(job_id or "unknown", "TIGO", total_items=total or 1)
    scraper_log.log_step("Inicialización", f"{total} SIMs TIGO en {accounts.count()} cuentas")
    progress.update(job_id, {"step": "Inicializando…", "progress": 0})

    # panel IR
    try:
        # Tras "DETALLES CONTRATOS" ya solemos estar en la pantalla de contratos.
        # Solo abrimos el panel IR si el input de contrato NO está presente.
        if driver.find_elements(By.XPATH, X_CONTRACT_INPUT):
            logger.info("Input de contrato ya visible; se omite CLICK_IR_PANEL")
        else:
            progress.update(job_id, {"step": "Abriendo panel de consulta…"})
            robust_step(
                driver,
                action_fn=lambda: safe_click_xpath_ex(driver, X_BTN_IR, timeout=15, pause_after=0.2),
                check_xpath=X_CONTRACT_INPUT,
                pre_xpath=X_BTN_IR,
                step_name="CLICK_IR_PANEL",
                retries=2,
                job_id=job_id
            )
    except Exception as e:
        logger.info("No se pudo clickear X_BTN_IR (quizá ya dentro): %s", e)

    # loop cuentas
    for c_idx, cuenta in enumerate(accounts, start=1):
        if c_idx < start_c_idx:
            continue

        nro = str(cuenta.nro_cuenta)
        step_cuenta = f"Cuenta {nro} ({c_idx}/{accounts.count()})"
        scraper_log.log_step(f"Cuenta {nro}", f"Preparando ({c_idx}/{accounts.count()})")
        progress.update(job_id, {"step": f"{step_cuenta}: preparando…"})

        try:
            def _prepare_account():
                guard_manual_challenge(driver, job_id, expected_xpath=X_CONTRACT_INPUT, label=f"ACCOUNT_{nro}_PRE")
                _type_contract_and_pick(driver, X_CONTRACT_INPUT, X_CONTRACT_SUG_CHECK, nro)
                safe_click_xpath_ex(driver, X_IR_PASO_SIGUIENTE, timeout=15, pause_after=0.8)
                wait_page_load(driver)
                ensure_lines_view(driver, X_LINE_INPUT, X_IR_PASO_SIGUIENTE)

            robust_step(
                driver,
                action_fn=_prepare_account,
                check_xpath=X_LINE_INPUT,
                pre_xpath=X_CONTRACT_INPUT,
                step_name=f"PREPARE_ACCOUNT_{nro}",
                retries=5,
                job_id=job_id
            )

        except Exception as e:
            consecutive_errors += 1
            shot = capture_screenshot(driver, f"CONTRACT-{nro}", job_id or "unknown")
            art = capture_artifacts(driver, prefix=f"CONTRACT-{nro}")
            logger.exception("Error al preparar cuenta %s: %s | %s", nro, e, art)
            scraper_log.log_item_error(f"Cuenta {nro}", e, shot)
            if consecutive_errors >= 3:
                raise RestartRequiredException(c_idx, 1, rows_out, done_ok, sims_procesadas, str(e))
            continue

        consecutive_errors = 0

        sims_list = list(_sims_of_account_tigo(cuenta))
        sims_count = len(sims_list)
        scraper_log.log_step(f"Cuenta {nro}", f"{sims_count} SIMs a procesar")
        progress.update(job_id, {"step": f"{step_cuenta}: {sims_count} SIMs a procesar"})

        sim_start = start_s_idx if c_idx == start_c_idx else 1
        for s_idx, sim in enumerate(sims_list, start=1):
            if s_idx < sim_start:
                continue

            instancia = (sim.instancia or "").strip()
            step_msg = f"{step_cuenta} → SIM {instancia or '(vacía)'} ({s_idx}/{sims_count})"
            scraper_log.current_item = sims_procesadas
            scraper_log.log_step(f"SIM {instancia or '(vacía)'}", f"Cuenta {nro} ({s_idx}/{sims_count})")
            progress.update(job_id, {"step": step_msg})

            if not instancia:
                empty_row = {
                    "instancia": None, "plan": None, "fecha_exp": None, "days_left": None,
                    "ok": None, "soon": None, "saldo": None, "saldo_mb": None,
                    "fecha_activacion": None, "fecha_expiracion": None,
                    "error": "instancia vacía"
                }
                rows_out.append(empty_row)
                scraper_log.log_warning(f"SIM (vacía) en cuenta {nro}", "Instancia vacía, se omite")
                progress.update(job_id, {"last_log": json.dumps(empty_row, ensure_ascii=False), "data": [empty_row]})
                continue

            try:
                guard_manual_challenge(driver, job_id, expected_xpath=X_LINE_INPUT, label=f"SIM_{instancia}_PRE")

                saldo_txt = _process_sim_soft3_then_refresh(
                    driver=driver,
                    instancia=instancia,
                    nro_cuenta=nro,
                    X_LINE_INPUT=X_LINE_INPUT,
                    X_IR_PASO_SIGUIENTE=X_IR_PASO_SIGUIENTE,
                    X_SALDO=X_SALDO,
                    X_CONTRACT_INPUT=X_CONTRACT_INPUT,
                    X_CONTRACT_SUG_CHECK=X_CONTRACT_SUG_CHECK,
                    job_id=job_id,
                )
                consumo_bs = _parse_bs(saldo_txt)

                row_error = None
                try:
                    # ✅ INSERT inmediato al obtener el dato
                    _insert_consumo_bs(sim.id_sims, consumo_bs, user_id=SYSTEM_USER_ID)
                    done_ok += 1
                    sims_procesadas += 1
                except Exception as ex_db:
                    row_error = f"DBError: {ex_db.__class__.__name__}: {str(ex_db) or 'sin detalle'}"
                    logger.exception("Error insertando consumo (TIGO) id_sims=%s: %s", sim.id_sims, ex_db)

                ok_row = {
                    "instancia": instancia, "plan": None, "fecha_exp": None, "days_left": None,
                    "ok": None, "soon": None, "saldo": consumo_bs, "saldo_mb": None,
                    "fecha_activacion": None, "fecha_expiracion": None,
                    "error": row_error
                }
                rows_out.append(ok_row)

                if row_error:
                    scraper_log.log_item_error(f"SIM {instancia}", Exception(row_error))
                else:
                    scraper_log.log_item_success(f"SIM {instancia}", f"Saldo Bs {consumo_bs}")

                progress.update(job_id, {
                    "progress": int((sims_procesadas or 0) * 100 / (total or 1)),
                    "step": step_msg,
                    "ok": done_ok, "total": total or 1,
                    "last_log": json.dumps(ok_row, ensure_ascii=False),
                    "data": [ok_row],
                })
                consecutive_errors = 0

            except WaitError as we:
                consecutive_errors += 1
                shot = capture_screenshot(driver, f"{we.step}-{instancia}", job_id or "unknown")
                art = capture_artifacts(driver, prefix=f"{we.step}-{instancia}")
                logger.exception("WaitError %s en %s | %s", instancia, we, art)
                err_row = {
                    "instancia": instancia, "plan": None, "fecha_exp": None, "days_left": None,
                    "ok": False, "soon": None, "saldo": None, "saldo_mb": None,
                    "fecha_activacion": None, "fecha_expiracion": None,
                    "error": {"type": "WaitError", "step": we.step, "xpath": we.xpath, "timeout": we.timeout,
                              "url": driver.current_url, "ready_state": _ready_state(driver),
                              "screenshot": art.get("screenshot", ""), "html": art.get("html", "")}
                }
                rows_out.append(err_row)
                scraper_log.log_item_error(f"SIM {instancia}", we, shot)
                progress.update(job_id, {
                    "step": step_msg,
                    "last_log": json.dumps({"instancia": instancia, "error": f"WaitError en {we.step}"}, ensure_ascii=False),
                    "data": [err_row],
                })
                if consecutive_errors >= 3:
                     raise RestartRequiredException(c_idx, s_idx + 1, rows_out, done_ok, sims_procesadas, str(we))

            except Exception as e:
                consecutive_errors += 1
                shot = capture_screenshot(driver, f"GENERIC-{_current_step or 'UNKNOWN'}-{instancia}", job_id or "unknown")
                art = capture_artifacts(driver, prefix=f"GENERIC-{_current_step or 'UNKNOWN'}-{instancia}")
                err = f"{e.__class__.__name__}: {str(e) or 'sin detalle'}"
                logger.exception("Fallo genérico con instancia %s en step %s: %s | %s",
                                 instancia, _current_step, err, art)
                err_row = {
                    "instancia": instancia, "plan": None, "fecha_exp": None, "days_left": None,
                    "ok": False, "soon": None, "saldo": None, "saldo_mb": None,
                    "fecha_activacion": None, "fecha_expiracion": None,
                    "error": {"type": "GenericError", "step": _current_step or "UNKNOWN", "detail": err,
                              "url": driver.current_url, "ready_state": _ready_state(driver),
                              "screenshot": art.get("screenshot", ""), "html": art.get("html", "")}
                }
                rows_out.append(err_row)
                scraper_log.log_item_error(f"SIM {instancia} (paso {_current_step or 'UNKNOWN'})", e, shot)
                progress.update(job_id, {
                    "step": step_msg,
                    "last_log": json.dumps({"instancia": instancia, "error": err}, ensure_ascii=False),
                    "data": [err_row],
                })
                if consecutive_errors >= 3:
                     raise RestartRequiredException(c_idx, s_idx + 1, rows_out, done_ok, sims_procesadas, err)

        # volver a contrato
        with trace_step("back_to_contract"):
            for xp in (X_BACK_1, X_BACK_2):
                try:
                    safe_click_xpath_ex(driver, xp, timeout=8, pause_after=0.2)
                except Exception:
                    pass
        time.sleep(0.2)

    final_payload = {
        "titulo": "LOGIN_OK",
        "title": "tigo",
        "data": rows_out,
        "ok": done_ok,
        "total": total or 0,
    }
    scraper_log.log_step("Finalizado", f"{done_ok}/{total or 0} SIMs con dato")
    progress.update(job_id, {"final_data": final_payload})
    progress.set_done(job_id, title="Reporte SIMs TIGO (por cuenta)")
    return rows_out


# =========================
# Login
# =========================
def LOGEO(
    job_id: Optional[str] = None,
    email: Optional[str] = None,
    password: Optional[str] = None,
    headless: bool = True,
    resume_state: Optional[Dict[str, Any]] = None
) -> str:
    logger.info("Starting TIGO Login (LOGEO)")

    URL = "https://micuenta.tigobusiness.com.bo/"

    X_LOGIN_LANDING = '/html/body/div[1]/div/main/div/div/div[2]/div[3]/div[2]/div[2]/a'
    X_EMAIL_INPUT = '//*[@id="email"]'
    X_PASS_INPUT = '//*[@id="root"]/div/div/div/div[2]/div[2]/div/input'
    X_PASS_SUBMIT = '//*[@id="root"]/div/div/div/div[2]/div[6]/div[1]/button'
    # Botón "DETALLES CONTRATOS" del dashboard post-login (robusto por texto/href, no posicional)
    X_POST_LOGIN_CARD = "//a[contains(normalize-space(.), 'DETALLES CONTRATO') or contains(@href, '/resumen')]"

    email = email or os.getenv("TIGO_EMAIL")
    password = password or os.getenv("TIGO_PASSWORD")
    if not email or not password:
        raise ValueError("Faltan credenciales. Define TIGO_EMAIL y TIGO_PASSWORD en el entorno.")

    driver = None

    login_log = ScraperLogger(job_id or "unknown", "TIGO-LOGIN", total_items=0)
    login_log.log_step("Iniciando login", "Abriendo Tigo Business")
    if DEV_VIEW:
        progress.update(job_id, {"dev_view": True})

    try:
        driver = _setup_driver(headless=headless)

        login_log.log_step("Abriendo portal", URL)
        progress.update(job_id, {"step": "Abriendo Tigo Business…"})
        driver.get(URL)
        _capture_and_send_screenshot(driver, job_id, "OPEN_URL", force=True)

        # Si carga con challenge, esperar operador
        
        wait_until_captcha_clears(driver, job_id=job_id, expected_xpath=X_LOGIN_LANDING,
                                 timeout=900, poll=2.0, step_label="OPEN_URL")
        
        # 1) landing -> email
        login_log.log_step("Pantalla de ingreso", "Cargando landing → email")
        progress.update(job_id, {"step": "Cargando pantalla de ingreso…"})
        
        def _action_landing():
            # Verificar si ya estamos en la página de email/auth0 (evita clicks redundantes)
            try:
                els = driver.find_elements(By.XPATH, X_EMAIL_INPUT)
                if els and any(e.is_displayed() for e in els):
                    logger.info("Ya estamos en la página de email, omitiendo click en landing")
                    return
            except Exception:
                pass
            
            # Guardar URL actual para verificar navegación
            url_before = driver.current_url
            
            # Click en el botón de landing (redirige a Auth0)
            safe_click_xpath_ex(driver, X_LOGIN_LANDING, timeout=15, pause_after=0.5)
            
            # Esperar a que cambie la URL (redirect Auth0)
            wait_start = time.time()
            while time.time() - wait_start < 10:
                try:
                    if driver.current_url != url_before:
                        logger.info(f"URL cambió de {url_before} a {driver.current_url}")
                        break
                except Exception:
                    pass
                time.sleep(0.3)
            
            # Esperar a que la página cargue completamente
            wait_page_load(driver, timeout=30)
            # Pausa extra para que Auth0/React cargue completamente
            time.sleep(2.0)
        
        robust_step(
            driver,
            action_fn=_action_landing,
            check_xpath=[X_EMAIL_INPUT],
            pre_xpath=[X_LOGIN_LANDING, X_EMAIL_INPUT],  # Acepta landing O email
            step_name="CLICK_LANDING",
            retries=5,
            job_id=job_id,
            captcha_timeout=180
        )

        # 2) email -> password
        login_log.log_step("Ingresando email", "Enviando usuario")
        progress.update(job_id, {"step": "Ingresando email…"})
        def _action_email():
            # 1) esperar que sea "clickable", no solo visible
            el = wait_clickable(driver, X_EMAIL_INPUT, timeout=20)
            driver.execute_script("arguments[0].scrollIntoView({block:'center'});", el)
            time.sleep(0.2)

            # 2) click real + focus
            try:
                el.click()
            except Exception:
                driver.execute_script("arguments[0].click();", el)
            driver.execute_script("arguments[0].focus();", el)
            time.sleep(0.2)

            # 3) limpiar con setter nativo (React controlled)
            driver.execute_script("""
                const el = arguments[0];
                const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
                setter.call(el, '');
                el.dispatchEvent(new InputEvent('input', { bubbles: true }));
            """, el)
            time.sleep(0.1)

            # 4) setear valor con setter nativo + InputEvent
            driver.execute_script("""
                const el = arguments[0];
                const value = arguments[1];
                const setter = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, 'value').set;
                setter.call(el, value);
                el.dispatchEvent(new InputEvent('input', { bubbles: true, inputType: 'insertText', data: value }));
                el.dispatchEvent(new Event('change', { bubbles: true }));
            """, el, email)
            time.sleep(0.2)

            # 5) verificar que quedó escrito
            val = el.get_attribute("value") or ""
            if not val.strip():
                # fallback: ActionChains escribe al elemento enfocado
                ActionChains(driver).click(el).send_keys(email).perform()
                time.sleep(0.2)
                val = el.get_attribute("value") or ""

            if not val.strip():
                raise Exception("No se logró escribir el email (value sigue vacío).")

            # 6) avanzar
            el.send_keys(Keys.ENTER)


        robust_step(
            driver,
            action_fn=_action_email,
            check_xpath=[X_PASS_INPUT],
            pre_xpath=[X_EMAIL_INPUT, X_PASS_INPUT],  # ✅ ya puede estar en pass si refresca
            step_name="ENTER_EMAIL",
            retries=5,
            job_id=job_id,
            captcha_timeout=180
        )
        _capture_and_send_screenshot(driver, job_id, "AFTER_EMAIL", force=True)

        # 3) password -> post login card
        login_log.log_step("Ingresando password", "Enviando credenciales")
        progress.update(job_id, {"step": "Ingresando password…"})
        def _action_password():
            el = wait_visible(driver, X_PASS_INPUT, timeout=15)
            human_clear(el)
            human_type(el, password, delay=0.02)
            safe_click_xpath_ex(driver, X_PASS_SUBMIT, timeout=12, pause_after=0.2)

        robust_step(
            driver,
            action_fn=_action_password,
            check_xpath=X_POST_LOGIN_CARD,
            pre_xpath=X_PASS_INPUT,
            step_name="ENTER_PASSWORD",
            retries=5,
            job_id=job_id
        )
        _capture_and_send_screenshot(driver, job_id, "AFTER_PASSWORD", force=True)

        # ✅ Login confirmado: el dashboard con "DETALLES CONTRATOS" ya está visible.
        # Se avisa al front ACÁ (antes solo avisaba tras el panel, y si ese paso colgaba
        # el usuario nunca veía que sí se había logueado).
        login_log.log_step("Sesión iniciada ✅", "Dashboard visible — abriendo Detalles de Contratos")
        progress.update(job_id, {"step": "Sesión iniciada ✅ — abriendo Detalles de Contratos…"})
        _capture_and_send_screenshot(driver, job_id, "DASHBOARD_LOGGED_IN", force=True)

        # 4) Click "DETALLES CONTRATOS" -> pantalla de consulta de contratos
        X_CONTRACT_INPUT = '//*[@id="contract"]'
        X_BTN_IR = '/html/body/div[1]/div/main/div/div/div[4]/div/div/div/div[1]/div/div/div/div/div[1]/div/div/div/div/div/div[3]/a'
        robust_step(
            driver,
            action_fn=lambda: safe_click_xpath_ex(driver, X_POST_LOGIN_CARD, timeout=15, pause_after=0.4),
            check_xpath=[X_CONTRACT_INPUT, X_BTN_IR],  # acepta llegar a contratos o al panel IR
            pre_xpath=X_POST_LOGIN_CARD,
            step_name="CLICK_DETALLES_CONTRATOS",
            retries=5,
            job_id=job_id
        )

        login_log.log_step("En pantalla de contratos", "Iniciando extracción de datos")
        progress.update(job_id, {"step": "Logueo completado ✅"})
        resultados = Obtain_Data(driver, job_id=job_id, resume_state=resume_state)
        payload = {"titulo": "LOGIN_OK", "title": "tigo", "data": resultados}
        return json.dumps(payload, ensure_ascii=False)

    finally:
        if driver:
            try:
                driver.quit()
            except Exception:
                pass


# =========================
# Wrapper
# =========================
def _log_error_to_terminal(job_id: Optional[str], header: str, exc: Exception):
    """Empuja el error EXACTO (tipo + mensaje + traceback) a la Terminal del front."""
    if not job_id:
        return
    ts = datetime.now().strftime("%H:%M:%S")
    lines = [f"[{ts}] ❌ {header}: {exc.__class__.__name__}: {exc}"]
    tb = traceback.format_exc()
    if tb and tb.strip() not in ("", "NoneType: None"):
        lines.append(tb.rstrip())
    progress.update(job_id, {
        "step": f"{header}: {exc.__class__.__name__}: {exc}",
        "log_lines": lines,
    })


def run_tigo(
    job_id: Optional[str] = None,
    headless: bool = True,
    max_restarts: int = 8,
    sleep_between: float = 5.0,
) -> str:
    logger.info("Starting TIGO Scraper (run_tigo)")

    email = os.getenv("TIGO_EMAIL")
    password = os.getenv("TIGO_PASSWORD")
    if not email or not password:
        progress.set_error(job_id, "Faltan variables TIGO_EMAIL/TIGO_PASSWORD en el contenedor web.")
        return "ENV_MISSING"

    last_err = None
    resume_state = None
    for attempt in range(1, max_restarts + 1):
        try:
            progress.update(job_id, {"step": f"Intento {attempt}/{max_restarts}…"})
            return LOGEO(job_id=job_id, email=email, password=password, headless=headless, resume_state=resume_state)

        except RestartRequiredException as e:
            last_err = e
            resume_state = {
                "c_idx": e.c_idx,
                "s_idx": e.s_idx,
                "rows_out": e.rows_out,
                "done_ok": e.done_ok,
                "sims_procesadas": e.sims_procesadas
            }
            ts = datetime.now().strftime("%H:%M:%S")
            progress.update(job_id, {
                "step": f"Reiniciando navegador tras 3 errores seguidos (retomando cuenta {e.c_idx}, SIM {e.s_idx})…",
                "log_lines": [f"[{ts}] ⚠️ Reinicio: {e.last_err_msg or 'errores consecutivos'}"],
            })
            time.sleep(sleep_between)
            continue

        except HardBlockError as e:
            last_err = e
            _log_error_to_terminal(job_id, f"Bloqueo/CAPTCHA persistente (intento {attempt})", e)
            time.sleep(sleep_between)
            continue

        except Exception as e:
            last_err = e
            _log_error_to_terminal(job_id, f"Error en intento {attempt}", e)
            time.sleep(sleep_between)
            continue

    progress.set_error(job_id, f"Abortado tras {max_restarts} intentos. Último error: {last_err.__class__.__name__}: {last_err}")
    return "HARD_BLOCK"
