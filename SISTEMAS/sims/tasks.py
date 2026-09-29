#sims/tasks.py
import uuid
import logging
from threading import Thread
from sims.scraperENTEL import run_scraper
from sims.scraperTIGO import run_tigo
from sims.scraperENTEL_playwright import run_entel_playwright
from sims.scraperTIGO_playwright import run_tigo_playwright

logger = logging.getLogger(__name__)

def _safe(fn, job_id, **kwargs):
    try:
        logger.info("Job %s iniciado", job_id)
        fn(job_id=job_id, **kwargs)
        logger.info("Job %s finalizado OK", job_id)
    except Exception as e:
        logger.exception("Job %s error: %s", job_id, e)

def start_entel(*, headless=True, engine="selenium", actor="manual", sync=False):
    job_id = str(uuid.uuid4())
    
    # Select scraper based on engine
    scraper_fn = run_entel_playwright if engine == "playwright" else run_scraper
    
    kwargs = {"headless": headless}

    if sync:
        _safe(scraper_fn, job_id, **kwargs)  # BLOQUEA hasta terminar
        return job_id
    t = Thread(target=_safe, args=(scraper_fn, job_id), kwargs=kwargs)
    t.daemon = False  # en gunicorn el proceso sigue vivo; no lo mates al salir
    t.start()
    logger.info("ENTEL (%s) lanzado por %s con job_id=%s (background=%s)", engine, actor, job_id, not sync)
    return job_id

def start_tigo(*, headless=True, engine="selenium", actor="manual", sync=False):
    job_id = str(uuid.uuid4())
    
    # Select scraper based on engine
    scraper_fn = run_tigo_playwright if engine == "playwright" else run_tigo
    
    kwargs = {"headless": headless}

    if sync:
        _safe(scraper_fn, job_id, **kwargs)      # BLOQUEA hasta terminar
        return job_id
    t = Thread(target=_safe, args=(scraper_fn, job_id), kwargs=kwargs)
    t.daemon = False
    t.start()
    logger.info("TIGO (%s) lanzado por %s con job_id=%s (background=%s)", engine, actor, job_id, not sync)
    return job_id

def start_axs(*, headless=True, engine="selenium", actor="manual", sync=False):
    job_id = str(uuid.uuid4())
    from sims.scraperAXS import run_axs
    
    scraper_fn = run_axs
    kwargs = {"headless": headless}

    if sync:
        _safe(scraper_fn, job_id, **kwargs)
        return job_id
    t = Thread(target=_safe, args=(scraper_fn, job_id), kwargs=kwargs)
    t.daemon = False
    t.start()
    logger.info("AXS lanzado por %s con job_id=%s (background=%s)", actor, job_id, not sync)
    return job_id
