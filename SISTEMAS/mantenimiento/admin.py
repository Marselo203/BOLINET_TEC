# mantenimiento/admin.py
from django.contrib import admin

from core.admin import AuditFieldsAdminMixin
from .models import Mantenimiento


@admin.register(Mantenimiento)
class MantenimientoAdmin(AuditFieldsAdminMixin):
    list_display = (
        "id_mantenimiento", "fecha", "tipo", "dispositivo", "responsable",
        "created_at", "created_by_display", "updated_at", "updated_by_display",
    )
    list_filter = ("tipo", "fecha", "content_type", "responsable")
    search_fields = ("descripcion", "responsable__username", "responsable__first_name")
    autocomplete_fields = ("responsable",)
    date_hierarchy = "fecha"
    ordering = ("-fecha",)
    list_select_related = ("responsable", "content_type", "created_by", "updated_by")

    # Un mantenimiento realizado es inmodificable, también desde el admin.
    def has_change_permission(self, request, obj=None):
        if obj is not None and obj.estado == "Realizado":
            return False
        return super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        if obj is not None and obj.estado == "Realizado":
            return False
        return super().has_delete_permission(request, obj)

    fieldsets = (
        ("Mantenimiento", {
            "fields": (
                ("fecha", "tipo"),
                "descripcion",
                "materiales",
                "responsable",
            )
        }),
        ("Equipo intervenido", {
            "fields": (("content_type", "object_id"),),
            "description": "Selecciona el tipo (PC, Impresora, Router o Switch) y el ID del registro.",
        }),
        ("Metadatos de Auditoría", {
            "classes": ("collapse",),
            "fields": (
                ("created_at", "created_by_display"),
                ("updated_at", "updated_by_display"),
            ),
        }),
    )
