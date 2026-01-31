# sims/playwright_adapter.py
"""
Playwright adapter for browser automation with dual-mode support (headless/visual).
"""
import logging
import time
from typing import Optional, Dict, Any
from pathlib import Path
from playwright.sync_api import sync_playwright, Browser, BrowserContext, Page, Playwright
from sims.scraper_logger import ScraperLogger

logger = logging.getLogger(__name__)


class PlaywrightAdapter:
    """
    Wrapper around Playwright for consistent browser automation.
    Supports both headless and visual modes.
    """
    
    def __init__(self, headless: bool = True, job_id: Optional[str] = None):
        self.headless = headless
        self.job_id = job_id
        self.playwright: Optional[Playwright] = None
        self.browser: Optional[Browser] = None
        self.context: Optional[BrowserContext] = None
        self.page: Optional[Page] = None
        self.scraper_log: Optional[ScraperLogger] = None
        
    def __enter__(self):
        """Context manager entry"""
        self.start()
        return self
        
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        self.close()
        
    def start(self):
        """Initialize Playwright and browser"""
        try:
            self.playwright = sync_playwright().start()
            
            # Launch browser
            launch_options = {
                "headless": self.headless,
                "args": [
                    "--no-sandbox",
                    "--disable-dev-shm-usage",
                    "--disable-gpu",
                ]
            }
            
            if not self.headless:
                # Visual mode: larger window
                launch_options["args"].extend([
                    "--start-maximized",
                ])
            
            self.browser = self.playwright.chromium.launch(**launch_options)
            
            # Create context
            context_options = {
                "locale": "es-ES",
                "timezone_id": "America/La_Paz",
            }
            
            if not self.headless:
                context_options["viewport"] = {"width": 1920, "height": 1080}
            
            self.context = self.browser.new_context(**context_options)
            
            # Create page
            self.page = self.context.new_page()
            
            # Set default timeout
            self.page.set_default_timeout(45000)  # 45 seconds
            
            logger.info(f"Playwright browser started (headless={self.headless})")
            
        except Exception as e:
            logger.error(f"Failed to start Playwright: {e}")
            self.close()
            raise
    
    def close(self):
        """Close browser and Playwright"""
        try:
            if self.page:
                self.page.close()
            if self.context:
                self.context.close()
            if self.browser:
                self.browser.close()
            if self.playwright:
                self.playwright.stop()
            logger.info("Playwright browser closed")
        except Exception as e:
            logger.error(f"Error closing Playwright: {e}")
    
    def goto(self, url: str, wait_until: str = "domcontentloaded") -> None:
        """Navigate to URL"""
        if not self.page:
            raise RuntimeError("Browser not started")
        self.page.goto(url, wait_until=wait_until)
        
    def click(self, selector: str, timeout: int = 12000) -> None:
        """Click element by selector"""
        if not self.page:
            raise RuntimeError("Browser not started")
        self.page.click(selector, timeout=timeout)
        
    def fill(self, selector: str, value: str, timeout: int = 12000) -> None:
        """Fill input field"""
        if not self.page:
            raise RuntimeError("Browser not started")
        self.page.fill(selector, value, timeout=timeout)
        
    def type_text(self, selector: str, text: str, delay: int = 50, timeout: int = 12000) -> None:
        """Type text with delay between keystrokes"""
        if not self.page:
            raise RuntimeError("Browser not started")
        self.page.type(selector, text, delay=delay, timeout=timeout)
        
    def get_text(self, selector: str, timeout: int = 12000) -> str:
        """Get text content of element"""
        if not self.page:
            raise RuntimeError("Browser not started")
        return self.page.text_content(selector, timeout=timeout) or ""
        
    def wait_for_selector(self, selector: str, state: str = "visible", timeout: int = 12000) -> None:
        """Wait for selector to be in specified state"""
        if not self.page:
            raise RuntimeError("Browser not started")
        self.page.wait_for_selector(selector, state=state, timeout=timeout)
        
    def screenshot(self, path: Optional[str] = None, full_page: bool = False) -> bytes:
        """Take screenshot"""
        if not self.page:
            raise RuntimeError("Browser not started")
        
        screenshot_options = {"full_page": full_page}
        if path:
            screenshot_options["path"] = path
            
        return self.page.screenshot(**screenshot_options)
        
    def evaluate(self, expression: str) -> Any:
        """Evaluate JavaScript expression"""
        if not self.page:
            raise RuntimeError("Browser not started")
        return self.page.evaluate(expression)
        
    def select_option(self, selector: str, value: Optional[str] = None, index: Optional[int] = None, timeout: int = 12000) -> None:
        """Select option from dropdown"""
        if not self.page:
            raise RuntimeError("Browser not started")
            
        if value is not None:
            self.page.select_option(selector, value=value, timeout=timeout)
        elif index is not None:
            self.page.select_option(selector, index=index, timeout=timeout)
        else:
            raise ValueError("Either value or index must be provided")
            
    def press(self, selector: str, key: str, timeout: int = 12000) -> None:
        """Press key on element"""
        if not self.page:
            raise RuntimeError("Browser not started")
        self.page.press(selector, key, timeout=timeout)
        
    def wait_for_load_state(self, state: str = "load", timeout: int = 30000) -> None:
        """Wait for page load state"""
        if not self.page:
            raise RuntimeError("Browser not started")
        self.page.wait_for_load_state(state, timeout=timeout)
        
    def get_current_url(self) -> str:
        """Get current page URL"""
        if not self.page:
            raise RuntimeError("Browser not started")
        return self.page.url
        
    def reload(self, wait_until: str = "domcontentloaded") -> None:
        """Reload current page"""
        if not self.page:
            raise RuntimeError("Browser not started")
        self.page.reload(wait_until=wait_until)
        
    def is_visible(self, selector: str) -> bool:
        """Check if element is visible"""
        if not self.page:
            raise RuntimeError("Browser not started")
        try:
            return self.page.is_visible(selector, timeout=1000)
        except Exception:
            return False
            
    def wait_for_timeout(self, timeout: int) -> None:
        """Wait for specified milliseconds"""
        if not self.page:
            raise RuntimeError("Browser not started")
        self.page.wait_for_timeout(timeout)
