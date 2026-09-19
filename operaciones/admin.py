from django.contrib import admin
from .models import ReporteDiario

@admin.register(ReporteDiario)
class ReporteDiarioAdmin(admin.ModelAdmin):
    list_display = ('fecha', 'verificador', 'dispositivo', 'created_at')
    search_fields = ('verificador', 'observaciones')
    list_filter = ('fecha',)
    readonly_fields = ('fecha', 'created_at')
