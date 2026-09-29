import os
import sys
import django

sys.path.append(os.path.join(os.path.dirname(__file__), 'SISTEMAS'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
django.setup()

from core.models import Proveedor
for p in Proveedor.objects.all():
    print(p.proveedor_id, p.nombre)
