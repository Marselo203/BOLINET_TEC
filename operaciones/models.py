from django.db import models

class ReporteDiario(models.Model):
    fecha = models.DateField(auto_now_add=True)
    dispositivo = models.CharField(max_length=255, null=True, blank=True)
    verificador = models.CharField(max_length=255)
    checklist = models.JSONField()
    observaciones = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'reporte_diario'
        managed = False  # Let's keep it unmanaged so we don't mess with it via migrations unless needed, or maybe it was created manually in pgAdmin.
        verbose_name = 'Reporte Diario'
        verbose_name_plural = 'Reportes Diarios'
        ordering = ['-fecha', '-created_at']

    def __str__(self):
        return f"Reporte {self.fecha} - {self.verificador}"
