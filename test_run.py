import os
import sys
import django

sys.path.append(os.path.join(os.path.dirname(__file__), 'SISTEMAS'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
django.setup()

from sims.scraperAXS import run_axs
print("Starting run_axs...")
run_axs(headless=True)
