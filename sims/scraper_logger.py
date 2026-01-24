# sims/scraper_logger.py
"""
Centralized logging utility for scrapers with step tracking and progress reporting.
"""
import logging
import time
import traceback
from datetime import datetime
from pathlib import Path
from typing import Optional, Dict, Any, List
from sims import progress

logger = logging.getLogger(__name__)


class ScraperLogger:
    """
    Enhanced logger for scraper operations with step tracking and progress reporting.
    """
    
    def __init__(self, job_id: str, scraper_name: str, total_items: int = 0):
        self.job_id = job_id
        self.scraper_name = scraper_name
        self.total_items = total_items
        self.current_item = 0
        self.steps: List[Dict[str, Any]] = []
        self.start_time = time.time()
        self.current_step = None
        
    def log_step(self, step_name: str, details: Optional[str] = None, level: str = "INFO"):
        """
        Log a step with timestamp and details.
        
        Args:
            step_name: Name of the step
            details: Additional details about the step
            level: Log level (INFO, WARNING, ERROR)
        """
        timestamp = datetime.now().isoformat()
        step_data = {
            "timestamp": timestamp,
            "step": step_name,
            "details": details,
            "level": level,
            "elapsed": round(time.time() - self.start_time, 2)
        }
        
        self.steps.append(step_data)
        self.current_step = step_name
        
        # Log to Python logger
        log_msg = f"[{self.scraper_name}] {step_name}"
        if details:
            log_msg += f": {details}"
            
        if level == "ERROR":
            logger.error(log_msg)
        elif level == "WARNING":
            logger.warning(log_msg)
        else:
            logger.info(log_msg)
        
        # Update progress cache
        self._update_progress()
    
    def log_item_start(self, item_name: str, item_index: int = None):
        """Log the start of processing an item (account, SIM, etc.)"""
        if item_index is not None:
            self.current_item = item_index
        else:
            self.current_item += 1
            
        self.log_step(
            f"Processing {item_name}",
            f"Item {self.current_item}/{self.total_items}" if self.total_items > 0 else None
        )
    
    def log_item_success(self, item_name: str, result: Optional[str] = None):
        """Log successful completion of an item"""
        details = f"✓ {item_name}"
        if result:
            details += f": {result}"
        self.log_step("Success", details, "INFO")
    
    def log_item_error(self, item_name: str, error: Exception, screenshot_path: Optional[str] = None):
        """Log an error with full context"""
        error_details = {
            "item": item_name,
            "error_type": type(error).__name__,
            "error_message": str(error),
            "traceback": traceback.format_exc(),
            "screenshot": screenshot_path
        }
        
        self.log_step(
            f"Error processing {item_name}",
            f"{type(error).__name__}: {str(error)}",
            "ERROR"
        )
        
        # Store detailed error info
        self.steps[-1]["error_details"] = error_details

    def log_exception(self, message: str, error: Exception):
        """Log a generic exception that might not be tied to a specific item."""
        self.log_item_error(message, error)
    
    def log_warning(self, message: str, details: Optional[str] = None):
        """Log a warning"""
        self.log_step(message, details, "WARNING")
    
    def set_total_items(self, total: int):
        """Update total items count"""
        self.total_items = total
        self.log_step("Total items", f"{total} items to process")
    
    def _update_progress(self):
        """Update progress in cache for frontend consumption"""
        # Calculate progress percentage
        if self.total_items > 0:
            progress_pct = int((self.current_item / self.total_items) * 100)
        else:
            progress_pct = 0
        
        # Prepare log lines (last 50 steps)
        log_lines = []
        for step in self.steps[-50:]:
            timestamp = step["timestamp"].split("T")[1][:8]  # HH:MM:SS
            level_icon = "❌" if step["level"] == "ERROR" else "⚠️" if step["level"] == "WARNING" else "ℹ️"
            line = f"[{timestamp}] {level_icon} {step['step']}"
            if step.get("details"):
                line += f" - {step['details']}"
            log_lines.append(line)
        
        # Update progress cache
        progress.update(self.job_id, {
            "step": self.current_step or "Working...",
            "progress": progress_pct,
            "current_item": self.current_item,
            "total_items": self.total_items,
            "log_lines": log_lines,
            "steps": self.steps[-20:],  # Last 20 detailed steps
            "elapsed_time": round(time.time() - self.start_time, 2)
        })
    
    def finalize(self, success: bool = True, message: Optional[str] = None):
        """Mark the scraper as complete"""
        elapsed = round(time.time() - self.start_time, 2)
        
        if success:
            final_msg = message or f"Completed {self.current_item}/{self.total_items} items in {elapsed}s"
            self.log_step("Completed", final_msg)
            progress.set_done(self.job_id, title=final_msg)
        else:
            error_msg = message or "Failed"
            self.log_step("Failed", error_msg, "ERROR")
            progress.set_error(self.job_id, error_msg)


def capture_screenshot(driver, prefix: str, job_id: str) -> Optional[str]:
    """
    Capture a screenshot for debugging.
    
    Args:
        driver: Selenium WebDriver instance
        prefix: Prefix for the screenshot filename
        job_id: Job ID for organizing screenshots
        
    Returns:
        Path to the screenshot file, or None if capture failed
    """
    try:
        from pathlib import Path
        import tempfile
        
        # Create screenshots directory
        screenshots_dir = Path(tempfile.gettempdir()) / "scraper_screenshots" / job_id
        screenshots_dir.mkdir(parents=True, exist_ok=True)
        
        # Generate filename with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{prefix}_{timestamp}.png"
        filepath = screenshots_dir / filename
        
        # Capture screenshot
        driver.save_screenshot(str(filepath))
        logger.info(f"Screenshot saved: {filepath}")
        
        return str(filepath)
    except Exception as e:
        logger.error(f"Failed to capture screenshot: {e}")
        return None


def capture_page_source(driver, prefix: str, job_id: str) -> Optional[str]:
    """
    Capture page source HTML for debugging.
    
    Args:
        driver: Selenium WebDriver instance
        prefix: Prefix for the HTML filename
        job_id: Job ID for organizing files
        
    Returns:
        Path to the HTML file, or None if capture failed
    """
    try:
        from pathlib import Path
        import tempfile
        
        # Create directory
        html_dir = Path(tempfile.gettempdir()) / "scraper_html" / job_id
        html_dir.mkdir(parents=True, exist_ok=True)
        
        # Generate filename with timestamp
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"{prefix}_{timestamp}.html"
        filepath = html_dir / filename
        
        # Save page source
        with open(filepath, 'w', encoding='utf-8') as f:
            f.write(driver.page_source)
        
        logger.info(f"Page source saved: {filepath}")
        return str(filepath)
    except Exception as e:
        logger.error(f"Failed to capture page source: {e}")
        return None
