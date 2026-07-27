import os
import tempfile
import logging
from logging.handlers import RotatingFileHandler

# Base directory for logs (production path).
LOG_DIR = "/srv/django/BOLINET_TEC/logs"


def _resolve_log_dir(preferred: str) -> str:
    """Return a writable log directory, falling back to <repo>/logs or a temp
    dir when the production path is not writable (local dev / CI)."""
    candidates = [
        preferred,
        os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(__file__))), "logs"),
        os.path.join(tempfile.gettempdir(), "bolinet_logs"),
    ]
    for path in candidates:
        try:
            os.makedirs(path, exist_ok=True)
            if os.access(path, os.W_OK):
                return path
        except OSError:
            continue
    return tempfile.gettempdir()

def get_logger(name: str, filename: str, level=logging.INFO) -> logging.Logger:
    """
    Returns a logger configured to write to a specific file in the global log directory.
    
    Args:
        name: Name of the logger (e.g., 'scraper_entel', 'sims.security')
        filename: Name of the log file (e.g., 'scraper_entel.log')
        level: Logging level (default: logging.INFO)
    """
    logger = logging.getLogger(name)
    logger.setLevel(level)
    
    # Avoid adding multiple handlers if get_logger is called multiple times
    if not logger.handlers:
        # Resolve a writable log directory (prod path, or a local fallback).
        log_dir = _resolve_log_dir(LOG_DIR)
        log_path = os.path.join(log_dir, filename)
        
        # Rotating file handler (10MB per file, max 5 backups)
        handler = RotatingFileHandler(
            log_path, maxBytes=10*1024*1024, backupCount=5, encoding='utf-8'
        )
        
        formatter = logging.Formatter(
            '%(asctime)s [%(levelname)s] %(name)s: %(message)s'
        )
        handler.setFormatter(formatter)
        logger.addHandler(handler)
        
        # Prevent propagation to root logger to avoid duplicating logs in django.log
        logger.propagate = False
        
    return logger
