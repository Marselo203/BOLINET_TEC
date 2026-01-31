import os
import sys
import django
from django.conf import settings

# Setup Django environment
sys.path.append('/srv/django/BOLINET_TEC')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
django.setup()

from sims.scraperENTEL import _setup_driver
import shutil

try:
    print("Testing _setup_driver(headless=True) with HOME-based TMPDIR...")
    driver = _setup_driver(headless=True)
    print(f"Driver created successfully! Title: {driver.title}")
    
    # Check profile path
    caps = driver.capabilities
    print(f"Capabilities: {caps.get('moz:profile', 'Unknown profile path')}")
    
    driver.quit()
    print("Driver quit successfully.")
except Exception as e:
    print(f"FAILED: {e}")
    sys.exit(1)
