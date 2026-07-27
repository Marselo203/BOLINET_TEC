# inventario/admin.py
from django.contrib import admin

from core.admin import AuditFieldsAdminMixin
from .models import Sucursal, UbicacionSistemas, CategoriaComponente, Componente


class UbicacionSistemasInline(admin.TabularInline):
    model = UbicacionSistemas
    extra = 0
    fields = ("nombre", "area", "responsable")
    autocomplete_fields = ("area", "responsable")
    show_change_link = True


class ComponenteInline(admin.TabularInline):
    model = Componente
    fk_name = "ubicacion"
    extra = 0
    fields = ("codigo", "nombre", "categoria", "marca", "modelo", "disponibilidad", "pc")
    autocomplete_fields = ("categoria", "pc")
    show_change_link = True


@admin.register(Sucursal)
class SucursalAdmin(AuditFieldsAdminMixin):
    list_display = (
        "id_sucursal", "nombre", "ciudad", "region", "activo",
        "created_at", "created_by_display", "updated_at", "updated_by_display",
    )
    list_filter = ("region", "activo", "ciudad")
    search_fields = ("nombre", "direccion", "ciudad")
    autocomplete_fields = ("region",)
    list_editable = ("activo",)
    ordering = ("nombre",)
    inlines = [UbicacionSistemasInline]


@admin.register(UbicacionSistemas)
class UbicacionSistemasAdmin(AuditFieldsAdminMixin):
    list_display = (
        "id_ubicacion", "nombre", "sucursal", "region", "area", "responsable",
        "created_at", "created_by_display", "updated_at", "updated_by_display",
    )
    list_filter = ("sucursal", "sucursal__region", "area")
    search_fields = ("nombre", "sucursal__nombre", "area__nombre", "responsable__nombre")
    autocomplete_fields = ("sucursal", "area", "responsable")
    ordering = ("sucursal__nombre", "nombre")
    list_select_related = ("sucursal", "sucursal__region", "area", "responsable")
    inlines = [ComponenteInline]

    @admin.display(description="Región")
    def region(self, obj):
        return obj.region


@admin.register(CategoriaComponente)
class CategoriaComponenteAdmin(AuditFieldsAdminMixin):
    list_display = (
        "id_categoria", "nombre",
        "created_at", "created_by_display", "updated_at", "updated_by_display",
    )
    search_fields = ("nombre",)
    ordering = ("nombre",)


@admin.register(Componente)
class ComponenteAdmin(AuditFieldsAdminMixin):
    list_display = (
        "id_componente", "codigo", "nombre", "categoria", "marca", "modelo",
        "disponibilidad", "pc", "ubicacion",
        "created_at", "created_by_display", "updated_at", "updated_by_display",
    )
    list_filter = ("disponibilidad", "categoria", "ubicacion__sucursal")
    search_fields = ("codigo", "nombre", "nserie", "marca", "modelo", "descripcion")
    autocomplete_fields = ("categoria", "ubicacion", "pc")
    ordering = ("nombre",)
    list_select_related = ("categoria", "pc", "ubicacion")

    fieldsets = (
        ("Identificación", {
            "fields": (
                ("codigo", "nombre"),
                ("categoria", "disponibilidad"),
                ("marca", "modelo", "nserie"),
                ("estado",),
                "descripcion",
                "foto",
            )
        }),
        ("Ubicación / Asignación", {
            "fields": (("pc", "ubicacion"),),
            "description": "Si se asigna una PC, la ubicación se sincroniza automáticamente con ella.",
        }),
        ("Metadatos de Auditoría", {
            "classes": ("collapse",),
            "fields": (
                ("created_at", "created_by_display"),
                ("updated_at", "updated_by_display"),
            ),
        }),
    )
