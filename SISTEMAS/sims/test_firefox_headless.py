#!/usr/bin/env python3
"""
Quick test script to verify Firefox can launch in headless mode.
This tests the basic Firefox + geckodriver setup without running the full scraper.
"""

import os
import sys
import logging

# Add Django project to path
sys.path.insert(0, '/srv/django/BOLINET_TEC')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'BOLINET_TEC.settings')

import django
django.setup()

from sims.scraperENTEL import _setup_driver

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(name)s: %(message)s'
)

logger = logging.getLogger(__name__)

def test_firefox_headless():
    """Test Firefox in headless mode"""
    logger.info("=" * 60)
    logger.info("Testing Firefox in HEADLESS mode")
    logger.info("=" * 60)
    
    driver = None
    try:
        driver = _setup_driver(headless=True)
        logger.info("✓ Firefox driver created successfully in headless mode")
        
        # Try to navigate to a simple page
        driver.get("about:blank")
        logger.info("✓ Successfully navigated to about:blank")
        
        # Get the title
        title = driver.title
        logger.info(f"✓ Page title: '{title}'")
        
        return True
    except Exception as e:
        logger.error(f"✗ Failed to create/use Firefox driver: {e}")
        import traceback
        logger.error(traceback.format_exc())
        return False
    finally:
        if driver:
            try:
                driver.quit()
                logger.info("✓ Driver closed successfully")
            except Exception as e:
                logger.warning(f"Warning: Error closing driver: {e}")

if __name__ == "__main__":
    success = test_firefox_headless()
    
    logger.info("=" * 60)
    if success:
        logger.info("SUCCESS: Firefox headless mode is working correctly!")
        sys.exit(0)
    else:
        logger.error("FAILURE: Firefox headless mode test failed")
        sys.exit(1)
