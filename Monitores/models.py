from django.db import models

class StreamStatus(models.Model):
    name = models.CharField(max_length=100, unique=True)
    rtmp_url = models.CharField(max_length=500)

    is_healthy = models.BooleanField(null=True)
    last_message = models.TextField(blank=True, default="")

    last_check = models.DateTimeField(null=True, blank=True)
    last_notification = models.DateTimeField(null=True, blank=True)

    consecutive_failures = models.PositiveIntegerField(default=0)
    total_checks = models.PositiveIntegerField(default=0)
    successful_checks = models.PositiveIntegerField(default=0)

    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"{self.name} ({'OK' if self.is_healthy else 'DOWN'})"
