#sims/tasks.py
import uuid
import logging
from threading import Thread
from sims.scraperENTEL import run_scraper
from sims.scraperTIGO import run_tigo

logger = logging.getLogger(__name__)

def _safe(fn, job_id, **kwargs):
    try:
        logger.info("Job %s iniciado", job_id)
        fn(job_id=job_id, **kwargs)
        logger.info("Job %s finalizado OK", job_id)
    except Exception as e:
        logger.exception("Job %s error: %s", job_id, e)

def start_entel(*, headless=True, actor="manual", sync=False):
    job_id = str(uuid.uuid4())
    if sync:
        _safe(run_scraper, job_id, headless=headless)  # BLOQUEA hasta terminar
        return job_id
    t = Thread(target=_safe, args=(run_scraper, job_id), kwargs={"headless": headless})
    t.daemon = False  # en gunicorn el proceso sigue vivo; no lo mates al salir
    t.start()
    logger.info("ENTEL lanzado por %s con job_id=%s (background=%s)", actor, job_id, not sync)
    return job_id

def start_tigo(*, headless=True, actor="manual", sync=False):
    job_id = str(uuid.uuid4())
    if sync:
        _safe(run_tigo, job_id, headless=headless)      # BLOQUEA hasta terminar
        return job_id
    t = Thread(target=_safe, args=(run_tigo, job_id), kwargs={"headless": headless})
    t.daemon = False
    t.start()
    logger.info("TIGO lanzado por %s con job_id=%s (background=%s)", actor, job_id, not sync)
    return job_id
