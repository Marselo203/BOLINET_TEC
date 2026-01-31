from django.db import models

class QRTemplate(models.Model):
    name = models.CharField(max_length=100)
    # Store fields and values as JSON: [{"name": "IP", "value": "1.1.1.1"}, ...]
    data = models.JSONField(default=list) 
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name

class QRGenerated(models.Model):
    image = models.ImageField(upload_to='qrs_web/')
    name = models.CharField(max_length=255, blank=True)
    data = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    def __str__(self):
        return self.name or f"QR {self.id}"
