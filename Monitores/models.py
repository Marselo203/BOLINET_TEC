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

class TelegramRecipient(models.Model):
    name = models.CharField(max_length=120)
    chat_id = models.CharField(max_length=40, unique=True)  # soporta -100... (grupos)
    enabled = models.BooleanField(default=True)
    is_deleted = models.BooleanField(default=False)  # soft delete

    # horario permitido (hora local del servidor / timezone)
    start_time = models.TimeField(default="08:00")
    end_time = models.TimeField(default="22:00")

    # días permitidos 0=lun ... 6=dom
    days = models.CharField(max_length=20, default="0,1,2,3,4,5,6")

    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.name} ({self.chat_id})"
