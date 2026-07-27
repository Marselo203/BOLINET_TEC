# redes/admin.py
from django.contrib import admin

from core.admin import AuditFieldsAdminMixin
from .models import Isp, IpPublica, Red, Vlan, IpDispositivo


class IpPublicaInline(admin.TabularInline):
    model = IpPublica
    extra = 0
    fields = ("direccion_ip", "descripcion_asignacion")
    show_change_link = True


@admin.register(Isp)
class IspAdmin(AuditFieldsAdminMixin):
    list_display = (
        "id_isp", "nombre", "codigo", "velocidad", "proveedor",
        "ip_servicio_notacion", "es_publica", "region",
        "created_at", "created_by_display", "updated_at", "updated_by_display",
    )
    list_filter = ("region", "es_publica", "proveedor")
    search_fields = ("nombre", "codigo", "proveedor", "ip_servicio_notacion")
    autocomplete_fields = ("region",)
    ordering = ("nombre",)
    inlines = [IpPublicaInline]


@admin.register(IpPublica)
class IpPublicaAdmin(AuditFieldsAdminMixin):
    list_display = (
        "id_ip_publica", "direccion_ip", "isp",
        "created_at", "created_by_display", "updated_at", "updated_by_display",
    )
    list_filter = ("isp",)
    search_fields = ("direccion_ip", "descripcion_asignacion", "isp__nombre")
    autocomplete_fields = ("isp",)
    ordering = ("direccion_ip",)


class VlanInline(admin.TabularInline):
    model = Vlan
    fk_name = "switch"
    extra = 0
    fields = ("numero_vlan", "nombre", "red", "isp", "descripcion")
    autocomplete_fields = ("red", "isp")
    show_change_link = True


@admin.register(Red)
class RedAdmin(AuditFieldsAdminMixin):
    list_display = (
        "id_red", "nombre", "ip_subred", "isp", "dhcp",
        "created_at", "created_by_display", "updated_at", "updated_by_display",
    )
    list_filter = ("dhcp", "isp")
    search_fields = ("nombre", "ip_subred", "descripcion")
    autocomplete_fields = ("isp",)
    ordering = ("nombre",)


@admin.register(Vlan)
class VlanAdmin(AuditFieldsAdminMixin):
    list_display = (
        "id_vlan", "numero_vlan", "nombre", "switch", "red", "isp",
        "created_at", "created_by_display", "updated_at", "updated_by_display",
    )
    list_filter = ("switch", "red", "isp")
    search_fields = ("nombre", "numero_vlan", "descripcion", "switch__serie")
    autocomplete_fields = ("switch", "red", "isp")
    ordering = ("switch", "numero_vlan")


@admin.register(IpDispositivo)
class IpDispositivoAdmin(AuditFieldsAdminMixin):
    list_display = (
        "id_ip", "direccion_ip", "red", "es_publica", "content_type", "object_id", "dispositivo",
        "created_at", "created_by_display", "updated_at", "updated_by_display",
    )
    list_filter = ("es_publica", "red", "content_type")
    search_fields = ("direccion_ip",)
    autocomplete_fields = ("red",)
    ordering = ("direccion_ip",)

    fieldsets = (
        ("IP", {
            "fields": (("direccion_ip", "es_publica"), "red"),
        }),
        ("Dispositivo asociado", {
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
