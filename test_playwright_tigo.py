#!/usr/bin/env python
# test_playwright_tigo.py
import os
import sys
import django

# Setup Django
sys.path.insert(0, '/srv/django/BOLINET_TEC')
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'BOLINET_TEC.settings')
django.setup()

from sims.scraperTIGO_playwright import run_tigo_playwright

print("=" * 60)
print("Testing TIGO Playwright Scraper")
print("=" * 60)

try:
    result = run_tigo_playwright(
        job_id="test-playwright-001",
        headless=True,
        email="mary.herrera@redbolivision.tv.bo",
        password="Galavision2020",
        max_restarts=1
    )
    print("\n✅ Test completed!")
    print(f"Result: {result[:200]}...")
except Exception as e:
    print(f"\n❌ Test failed: {e}")
    import traceback
    traceback.print_exc()

print("=" * 60)
