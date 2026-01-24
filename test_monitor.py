
import os
import sys
import logging
import django

# Setup Django setup to allow imports if needed (though rtmp_service uses requests/subprocess)
# But rtmp_service imports logging and django.utils.timezone
# We need to configure settings if we import things that need them.
# rtmp_service uses 'django.utils.timezone', so we need django setup if we want that to work properly without warning,
# but strictly speaking timezone.now() might work or we can mock it.
# However, importing Monitores.rtmp_service requires Monitores package.

sys.path.append("/srv/django/BOLINET_TEC")
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "BOLINET_TEC.settings") # Requesting assumption of project name

import django
try:
    django.setup()
except Exception as e:
    print(f"Django setup failed: {e}")
    # Proceeding as best effort if rtmp_service doesn't strictly need models

from Monitores.rtmp_service import check_rtmp_stream

logging.basicConfig(level=logging.INFO)

url = "rtmp://91.199.82.244/live/3035cea9-80ce-4f04-806f-a0bfb38102ea"
print(f"Testing URL: {url}")
success, msg = check_rtmp_stream(url)
print(f"Success: {success}")
print(f"Message: {msg}")
