import os
import logging
from logging.handlers import RotatingFileHandler

# Base directory for logs
LOG_DIR = "/srv/django/BOLINET_TEC/logs"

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
        # Create directory if it doesn't exist (though it should)
        os.makedirs(LOG_DIR, exist_ok=True)
        
        log_path = os.path.join(LOG_DIR, filename)
        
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
