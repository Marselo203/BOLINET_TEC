import os
import django
import json
import hashlib

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "core.settings")
django.setup()

from django.test import RequestFactory
from django.contrib.auth.models import User
from pages.views import generate_qr_api, qr_template_api, qr_list_api, qr_delete_api, qr_update_api
from pages.models import QRGenerated, QRTemplate

def run_test():
    # 1. Setup User
    user, created = User.objects.get_or_create(username="testuser")
    if created:
        user.set_password("testpass")
        user.save()

    factory = RequestFactory()

    # 2. Test QR Generation
    print("Testing QR Generation...")
    data = {
        "campos": [
            {"name": "Nombre", "value": "Test Device"},
            {"name": "IP", "value": "192.168.1.100"}
        ],
        "logo_path": "UTILITADES/Bolivisión2025.png"
    }
    
    request = factory.post(
        '/pages/qr/generate/',
        data=json.dumps(data),
        content_type='application/json'
    )
    request.user = user
    
    response = generate_qr_api(request)
    if response.status_code == 200:
        resp_data = json.loads(response.content)
        if resp_data.get("success"):
            print(f"✅ QR Generated successfully. URL: {resp_data.get('image_url')}")
            # Verify DB entry
            last_qr = QRGenerated.objects.last()
            print(f"   DB Entry: {last_qr.name} - {last_qr.image.name}")
        else:
            print(f"❌ Failed: {resp_data.get('error')}")
    else:
        print(f"❌ Failed with status {response.status_code}: {response.content}")

    # 3. Test Template Saving
    print("\nTesting Template Saving...")
    tpl_data = {
        "name": "Plantilla Test",
        "campos": [
            {"name": "Nombre", "value": ""},
            {"name": "IP", "value": ""}
        ]
    }
    
    req_tpl = factory.post(
        '/pages/qr/template/',
        data=json.dumps(tpl_data),
        content_type='application/json'
    )
    req_tpl.user = user
    
    resp_tpl = qr_template_api(req_tpl)
    if resp_tpl.status_code == 200:
        d = json.loads(resp_tpl.content)
        if d.get("success"):
             print(f"✅ Template Saved. ID: {d.get('id')}")
             # Verify retrieval
             t = QRTemplate.objects.get(id=d.get("id"))
             print(f"   Template in DB: {t.name}")
        else:
             print(f"❌ Failed to save template: {d.get('error')}")
    else:
        print(f"❌ Failed template save status {resp_tpl.status_code}")

    # 4. Test Template Listing (GET)
    print("\nTesting Template Listing...")
    req_list = factory.get('/pages/qr/template/')
    req_list.user = user
    resp_list = qr_template_api(req_list)
    
    if resp_list.status_code == 200:
        d = json.loads(resp_list.content)
        if "templates" in d:
            print(f"✅ Templates API returned {len(d['templates'])} templates.")
            print(f"   First template: {d['templates'][0] if d['templates'] else 'None'}")
        else:
             print(f"❌ API response missing 'templates' key: {d.keys()}")
    else:
        print(f"❌ Failed list status {resp_list.status_code}")

    # 5. Test QR CRUD (List)
    print("\nTesting QR Listing...")
    req_qr_list = factory.get('/pages/qr/list/')
    req_qr_list.user = user
    resp_qr_list = qr_list_api(req_qr_list)
    
    if resp_qr_list.status_code == 200:
         qrs_d = json.loads(resp_qr_list.content).get('qrs', [])
         print(f"✅ QR List returned {len(qrs_d)} items.")
    else:
         print(f"❌ Failed QR list status {resp_qr_list.status_code}")

if __name__ == "__main__":
    run_test()
