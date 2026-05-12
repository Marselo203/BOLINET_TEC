# impresoras/admin.py
from django.contrib import admin
from django.utils.html import format_html
from core.admin import AuditFieldsAdminMixin
from .models import ProveedorImp, TonerTinta, MovimientoToner


# ── Inline: Toneres/Tintas dentro del proveedor ──────────────────────
class TonerTintaInline(admin.TabularInline):
    model = TonerTinta
    fk_name = "proveedor"
    extra = 0
    fields = ("codigo", "categoria", "nombre_pro", "medida", "cantidad")
    show_change_link = True


# ── Inline: Movimientos de un Toner/Tinta ────────────────────────────
class MovimientoTonerInline(admin.TabularInline):
    model = MovimientoToner
    fk_name = "toner_tinta"
    extra = 0
    fields = (
        "fecha", "n_doc", "tipo",
        "area", "proveedor",
        "impresora", "cantidad", "unidad",
        "precio_unitario", "comentario",
    )
    autocomplete_fields = ("area", "impresora", "proveedor")
    ordering = ("-fecha",)
    show_change_link = True


# ── Proveedores de impresoras ────────────────────────────────────────
@admin.register(ProveedorImp)
class ProveedorImpAdmin(AuditFieldsAdminMixin):
    list_display = (
        "id", "nombre", "fecha_primer_contacto",
        "created_at", "created_by_display",
    )
    search_fields = ("nombre",)
    list_filter = ("fecha_primer_contacto",)
    ordering = ("nombre",)
    inlines = [TonerTintaInline]

    fieldsets = (
        (None, {
            "fields": (("nombre", "fecha_primer_contacto"),)
        }),
        ("Auditoría", {
            "classes": ("collapse",),
            "fields": (
                ("created_at", "created_by_display"),
                ("updated_at", "updated_by_display"),
            ),
        }),
    )


# ── Toneres / Tintas (stock) ──────────────────────────────────────────
@admin.register(TonerTinta)
class TonerTintaAdmin(AuditFieldsAdminMixin):
    list_display = (
        "id", "codigo", "categoria", "nombre_pro", "medida",
        "cantidad", "proveedor",
        "created_at", "created_by_display",
    )
    list_filter = ("categoria", "proveedor")
    search_fields = ("codigo", "nombre_pro", "proveedor__nombre")
    ordering = ("categoria", "nombre_pro")
    autocomplete_fields = ("proveedor",)
    list_per_page = 50
    inlines = [MovimientoTonerInline]

    fieldsets = (
        ("Producto", {
            "fields": (
                ("codigo", "categoria"),
                ("nombre_pro", "medida"),
                "cantidad",
                "proveedor",
            )
        }),
        ("Auditoría", {
            "classes": ("collapse",),
            "fields": (
                ("created_at", "created_by_display"),
                ("updated_at", "updated_by_display"),
            ),
        }),
    )


# ── Movimientos de Toneres/Tintas ─────────────────────────────────────
@admin.register(MovimientoToner)
class MovimientoTonerAdmin(AuditFieldsAdminMixin):
    list_display = (
        "id", "fecha", "n_doc", "tipo",
        "toner_tinta",
        "area",       # Cliente (salidas)
        "proveedor",      # Proveedor (entradas)
        "impresora",
        "cantidad", "unidad", "precio_unitario", "costo_total",
        "created_by_display",
    )
    list_filter = ("tipo", "area", "proveedor", "toner_tinta__categoria")
    search_fields = (
        "n_doc",
        "toner_tinta__nombre_pro", "toner_tinta__codigo",
        "area__nombre",
        "proveedor__nombre",
        "impresora__nombre",
        "comentario",
    )
    autocomplete_fields = ("toner_tinta", "area", "impresora", "proveedor")
    date_hierarchy = "fecha"
    ordering = ("-fecha", "-created_at")
    list_per_page = 50
    list_select_related = (
        "toner_tinta", "area", "impresora", "proveedor", "created_by",
    )

    fieldsets = (
        ("Documento", {
            "fields": (
                ("fecha", "n_doc", "tipo"),
                ("toner_tinta", "cantidad", "unidad"),
            )
        }),
        ("▼ SALIDA — Cliente / Área (Consumo)", {
            "description": "Completar cuando el tipo es Consumo.",
            "fields": (("area", "impresora"),)
        }),
        ("▲ ENTRADA — Proveedor (Compra)", {
            "description": "Completar cuando el tipo es Compra o Reposición.",
            "fields": (("proveedor", "precio_unitario"),)
        }),
        ("Comentario", {
            "fields": ("comentario",)
        }),
        ("Auditoría", {
            "classes": ("collapse",),
            "fields": (
                ("created_at", "created_by_display"),
                ("updated_at", "updated_by_display"),
            ),
        }),
    )

    def costo_total(self, obj):
        if obj.precio_unitario is not None and obj.tipo == "Compra":
            total = obj.precio_unitario * obj.cantidad
            return format_html("<b>Bs. {:.2f}</b>", total)
        return "-"
    costo_total.short_description = "Costo total (Bs.)"
