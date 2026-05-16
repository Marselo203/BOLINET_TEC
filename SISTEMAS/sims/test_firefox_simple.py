#!/usr/bin/env python3
"""
Simple Firefox headless test without Django dependency.
Tests basic Firefox + geckodriver setup.
"""

import os
import logging
from selenium import webdriver
from selenium.webdriver.firefox.options import Options
from selenium.webdriver.firefox.service import Service

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s'
)

logger = logging.getLogger(__name__)

def test_firefox():
    """Test Firefox in headless mode"""
    logger.info("=" * 60)
    logger.info("Testing Firefox HEADLESS mode")
    logger.info("=" * 60)
    
    opts = Options()
    opts.add_argument("--headless")
    
    # Set Firefox binary
    firefox_binary = "/snap/firefox/current/usr/lib/firefox/firefox"
    if os.path.exists(firefox_binary):
        logger.info(f"Using Firefox binary: {firefox_binary}")
        opts.binary_location = firefox_binary
    else:
        logger.error(f"Firefox binary not found at {firefox_binary}")
        return False
    
    # Configure environment
    env = os.environ.copy()
    env["MOZ_HEADLESS"] = "1"
    env.pop("DISPLAY", None)
    env.pop("XAUTHORITY", None)
    
    # Set up temporary directory
    local_tmp = os.path.join(os.path.expanduser("~"), 'scraper_tmp')
    os.makedirs(local_tmp, exist_ok=True)
    env["TMPDIR"] = local_tmp
    env["HOME"] = os.environ.get("HOME", "/tmp")
    
    gecko_path = "/snap/bin/geckodriver"
    log_path = "/srv/django/BOLINET_TEC/logs/test_geckodriver.log"
    
    service = Service(
        executable_path=gecko_path,
        log_output=log_path,
        env=env,
        service_args=["--log", "debug"]
    )
    
    driver = None
    try:
        logger.info("Creating Firefox driver...")
        driver = webdriver.Firefox(service=service, options=opts)
        driver.set_page_load_timeout(30)
        logger.info("✓ Firefox driver created successfully")
        
        # Navigate to a test page
        logger.info("Navigating to about:blank...")
        driver.get("about:blank")
        logger.info("✓ Successfully navigated")
        
        title = driver.title
        logger.info(f"✓ Page title: '{title}'")
        
        logger.info("=" * 60)
        logger.info("SUCCESS: Firefox headless mode is working!")
        logger.info("=" * 60)
        return True
        
    except Exception as e:
        logger.error(f"✗ FAILED: {e}")
        import traceback
        logger.error(traceback.format_exc())
        logger.info("=" * 60)
        logger.error("FAILURE: Firefox headless mode test failed")
        logger.info("=" * 60)
        return False
    finally:
        if driver:
            try:
                driver.quit()
                logger.info("✓ Driver closed")
            except Exception as e:
                logger.warning(f"Warning closing driver: {e}")

if __name__ == "__main__":
    import sys
    success = test_firefox()
    sys.exit(0 if success else 1)
