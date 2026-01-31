import logging
from sims import tasks

logger = logging.getLogger(__name__)

def job_entel():
    job_id = tasks.start_entel(headless=True, actor="cron", sync=True)  # <- sync=True
    logger.info("Cron ENTEL terminó job_id=%s", job_id)

def job_tigo():
    job_id = tasks.start_tigo(headless=True, actor="cron", sync=True)   # <- sync=True
    logger.info("Cron TIGO terminó job_id=%s", job_id)
