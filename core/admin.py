# core/admin.py
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.models import User
from django.urls import reverse
from django.utils.safestring import mark_safe
from django.utils.html import format_html
from django import forms
from base64 import b64encode
from core.models import (
    UserProfile,
    Regiones, Proveedor, Cuenta, Sims, Consumos, CelularesCamco,
    Procesadores, Parlantes, Monitores, Mouses, MemoriasRam, MemoriasRom,
    Motherboards, Responsables, Area, CuentasTigoSims, MochilasUm, Camaras,
    CelularesR, DispositivoTecnica, Roumod, TarjetaVideo, PC, Accesorio,
    Tablet, Switch, Router, LectorLTO, EnDeCoder, Impresora
)
from redes.models import Vlan


# ── UserProfile inline ────────────────────────────────────────────────────────
class UserProfileInline(admin.StackedInline):
    model = UserProfile
    can_delete = False
    verbose_name = 'Perfil de Seguridad'
    verbose_name_plural = 'Perfil de Seguridad'
    fields = ('cargo', 'force_password_change', 'region', 'vision_global_tecnica')


class UserAdmin(BaseUserAdmin):
    inlines = (UserProfileInline,)

    def get_inline_instances(self, request, obj=None):
        # ponytail: avoid duplicate creation error (signal vs inline).
        # if obj is None (creating new user), hide inline.
        if not obj:
            return []
        return super().get_inline_instances(request, obj)


# Re-register User with the new admin
admin.site.unregister(User)
admin.site.register(User, UserAdmin)


# =========================================================
# Mixins reutilizables para el Admin
# =========================================================

class AuditFieldsAdminMixin(admin.ModelAdmin):
    """
    Mixin para ModelAdmin que automáticamente rellena los campos
    created_by y updated_by con el usuario actual.
    También añade created_at y updated_at como campos de solo lectura.
    """
    readonly_fields = ('created_at', 'updated_at', 'created_by_display', 'updated_by_display')

    def save_model(self, request, obj, form, change):
        if not obj.pk:  # Solo si el objeto es nuevo (es decir, una creación)
            obj.created_by = request.user
        obj.updated_by = request.user
        super().save_model(request, obj, form, change)

    def save_formset(self, request, form, formset, change):
        instances = formset.save(commit=False)
        for instance in instances:
            if not instance.pk: # Si es un nuevo objeto en el formset
                instance.created_by = request.user
            instance.updated_by = request.user
            instance.save()
        formset.save_m2m() # Guarda las relaciones ManyToMany
        super().save_formset(request, form, formset, change)

    def created_by_display(self, obj):
        return obj.created_by.username if obj.created_by else 'N/A'
    created_by_display.short_description = 'Creado por'
    created_by_display.admin_order_field = 'created_by__username'

    def updated_by_display(self, obj):
        return obj.updated_by.username if obj.updated_by else 'N/A'
    updated_by_display.short_description = 'Última actualización por'
    updated_by_display.admin_order_field = 'updated_by__username'  # CORREGIDO: era updated_by_by_display


class SoftDeleteAdminMixin(admin.ModelAdmin):
    """Acciones para soft-delete (is_deleted)."""
    actions = ("marcar_eliminado", "restaurar")

    @admin.action(description="Marcar como eliminado (soft delete)")
    def marcar_eliminado(self, request, queryset):
        updated_count = 0
        for obj in queryset:
            obj.is_deleted = True
            obj.updated_by = request.user
            obj.save()
            updated_count += 1
        self.message_user(request, f"{updated_count} registro(s) marcados como eliminado.")

    @admin.action(description="Restaurar (quitar soft delete)")
    def restaurar(self, request, queryset):
        updated_count = 0
        for obj in queryset:
            obj.is_deleted = False
            obj.updated_by = request.user
            obj.save()
            updated_count += 1
        self.message_user(request, f"{updated_count} registro(s) restaurado(s).")

# =========================================================
# Inlines
# =========================================================

class CuentasTigoSimsInlineForCuenta(admin.TabularInline):
    model = CuentasTigoSims
    fk_name = 'cuenta'
    extra = 0
    autocomplete_fields = ('sim',)
    readonly_fields = ('created_at', 'updated_at', 'created_by_display', 'updated_by_display')
    fields = ('sim', 'created_at', 'created_by_display', 'updated_at', 'updated_by_display')

    def created_by_display(self, obj):
        return obj.created_by.username if obj.created_by else 'N/A'
    created_by_display.short_description = 'Creado por'

    def updated_by_display(self, obj):
        return obj.updated_by.username if obj.updated_by else 'N/A'
    updated_by_display.short_description = 'Última actualización por'


class CuentasTigoSimsInlineForSim(admin.TabularInline):
    model = CuentasTigoSims
    fk_name = 'sim'
    extra = 0
    autocomplete_fields = ('cuenta',)
    readonly_fields = ('created_at', 'updated_at', 'created_by_display', 'updated_by_display')
    fields = ('cuenta', 'created_at', 'created_by_display', 'updated_at', 'updated_by_display')

    def created_by_display(self, obj):
        return obj.created_by.username if obj.created_by else 'N/A'
    created_by_display.short_description = 'Creado por'

    def updated_by_display(self, obj):
        return obj.updated_by.username if obj.updated_by else 'N/A'
    updated_by_display.short_description = 'Última actualización por'


class ConsumosInline(admin.TabularInline):
    model = Consumos
    fk_name = "id_sims"
    extra = 0
    fields = ("fecha", "hora", "unidad", "consumo", "activo", 'created_at', 'created_by_display', 'updated_at', 'updated_by_display')
    readonly_fields = ("fecha", "hora", "unidad", "consumo", "activo", 'created_at', 'created_by_display', 'updated_at', 'updated_by_display')
    can_delete = False
    show_change_link = True

    def created_by_display(self, obj):
        return obj.created_by.username if obj.created_by else 'N/A'
    created_by_display.short_description = 'Creado por'

    def updated_by_display(self, obj):
        return obj.updated_by.username if obj.updated_by else 'N/A'
    updated_by_display.short_description = 'Última actualización por'


# =========================================================
# Clases Admin generales (heredan de AuditFieldsAdminMixin)
# =========================================================

@admin.register(Regiones)
class RegionesAdmin(AuditFieldsAdminMixin):
    list_display = ("region_id", "nombre", "codigo", "activo", 'created_at', 'created_by_display', 'updated_at', 'updated_by_display')
    search_fields = ("nombre", "codigo")
    list_filter = ("activo",)
    ordering = ("codigo",)
    list_editable = ("activo",)


class UnidadFilter(admin.SimpleListFilter):
    title = "unidad"
    parameter_name = "unidad"
    def lookups(self, request, model_admin):
        return (("MB", "MB"), ("BS", "BS"))
    def queryset(self, request, qs):
        return qs.filter(unidad=self.value()) if self.value() in {"MB","BS"} else qs


@admin.register(Consumos)
class ConsumosAdmin(AuditFieldsAdminMixin):
    list_display = ("consumo_id", "fecha", "hora", "id_sims", "unidad", "consumo", "activo", 'created_at', 'created_by_display', 'updated_at', 'updated_by_display')
    list_editable = ("activo",)
    date_hierarchy = "fecha"
    search_fields = ("consumo", "id_sims__instancia")
    list_filter = (UnidadFilter, "activo", "fecha")
    autocomplete_fields = ("id_sims",)
    ordering = ("-fecha", "-hora")


@admin.register(CelularesCamco)
class CelularesCamcoAdmin(AuditFieldsAdminMixin):
    list_display = ("id_celcom", "proveedor", "celular", "instancia", "plan", 'created_at', 'created_by_display', 'updated_at', 'updated_by_display')
    search_fields = ("celular", "instancia", "proveedor", "plan")
    list_filter = ("proveedor", "plan")
    ordering = ("id_celcom",)


@admin.register(CuentasTigoSims)
class CuentasTigoSimsAdmin(AuditFieldsAdminMixin):
    list_display = ("cuenta", "sim", 'created_at', 'created_by_display', 'updated_at', 'updated_by_display')
    search_fields = (
        "cuenta__nro_cuenta",
        "sim__instancia",
        "sim__id_sims",
    )
    list_filter = ()
    ordering = ("cuenta", "sim")
    autocomplete_fields = ("cuenta", "sim")

@admin.register(Proveedor)
class ProveedorAdmin(AuditFieldsAdminMixin):
    list_display = ("proveedor_id", "nombre", "activo", 'created_at', 'created_by_display', 'updated_at', 'updated_by_display')
    search_fields = ("nombre",)
    list_filter = ("activo",)
    ordering = ("nombre",)

@admin.register(Cuenta)
class CuentaAdmin(AuditFieldsAdminMixin):
    list_display = ("cuenta_id", "nro_cuenta", "proveedor", "activo", 'created_at', 'created_by_display', 'updated_at', 'updated_by_display')
    search_fields = ("nro_cuenta",)
    list_filter = ("activo", "proveedor")
    ordering = ("nro_cuenta",)
    inlines = [CuentasTigoSimsInlineForCuenta]
    autocomplete_fields = ("proveedor",)


# --- SIMs ---
@admin.register(Sims)
class SimsAdmin(AuditFieldsAdminMixin):
    list_display = ("id_sims", "instancia", "plan", "region", "sim_codigo", "proveedor", "activo", "get_id_disp", 'created_at', 'created_by_display', 'updated_at', 'updated_by_display')
    search_fields = ("instancia", "plan")
    list_filter = ("activo", "region", "proveedor")
    ordering = ("id_sims",)
    autocomplete_fields = ('proveedor', 'region', 'id_moch', 'id_cam', 'id_cel','id_roumod')
    inlines = [CuentasTigoSimsInlineForSim, ConsumosInline]

    def get_id_disp(self, obj):
        if obj.id_moch:
            return f"{obj.id_moch.nombre}"
        elif obj.id_cam:
            return f"{obj.id_cam.nombre} - {obj.id_cam.marca if obj.id_cam.marca else 'Sin marca'}"
        elif obj.id_cel:
            return f"{obj.id_cel.marca if obj.id_cel.marca else 'Sin marca'}-{obj.id_cel.nombre if obj.id_cel else 'Sin celular'}"
        elif obj.id_roumod:
            return f"{obj.id_roumod.nombre if obj.id_roumod else 'Sin router'} - {obj.id_roumod.marca if obj.id_roumod.marca else 'Sin marca'}"
        return "No asignado"
    get_id_disp.short_description = "ID Dispositivo"


# =========================================================
# Dispositivos (subtipos) + Vista unificada "Todos los dispositivos"
# =========================================================
@admin.register(Roumod)
class RoumodAdmin(admin.ModelAdmin):
    list_display = ("id_disp", "nombre", "codigo_barra", "estado", "activo","marca","nro_serie")
    search_fields = ("nombre", "codigo_barra")
    list_filter = ("activo",)
    ordering = ("id_disp",)

@admin.register(MochilasUm)
class MochilasUmAdmin(admin.ModelAdmin):
    list_display = ("id_disp", "nombre", "codigo_barra", "estado", "activo", "tipo_sim")
    search_fields = ("nombre", "codigo_barra", "nro_serie")
    list_filter = ("activo",)
    ordering = ("id_disp",)

@admin.register(Camaras)
class CamarasAdmin(admin.ModelAdmin):
    list_display = ("id_disp", "nombre", "codigo_barra", "estado", "activo", "nro_serie", "marca", "tipo_sim")
    search_fields = ("nombre", "codigo_barra", "nro_serie", "marca")
    list_filter = ("activo", "marca")
    ordering = ("id_disp",)

@admin.register(CelularesR)
class CelularesRAdmin(admin.ModelAdmin):
    list_display = ("id_disp", "nombre", "codigo_barra", "estado", "activo", "tipo_sim", "marca")
    search_fields = ("nombre", "codigo_barra", "marca", "tipo_sim")
    list_filter = ("activo", "marca")
    ordering = ("id_disp",)


# ---------- Vista unificada: dispositivos_tecnica ----------
@admin.register(DispositivoTecnica)
class DispositivoTecnicaAdmin(admin.ModelAdmin):
    list_display = ("id_disp", "nombre", "codigo_barra","estado","region", "activo", "tipo_real", "editar_subtipo")
    search_fields = ("nombre","codigo_barra")
    list_filter = ("activo","region")
    autocomplete_fields=("region",)
    ordering = ("id_disp",)

    def _get_child_instance(self, obj):
        for model in (MochilasUm, Camaras, CelularesR,Roumod):
            c = model.objects.filter(id_disp=obj.id_disp).first()
            if c:
                return c
        return None

    def tipo_real(self, obj):
        child = self._get_child_instance(obj)
        return child._meta.verbose_name.title() if child else "Base"
    tipo_real.short_description = "Tipo"

    def editar_subtipo(self, obj):
        child = self._get_child_instance(obj)
        if not child:
            return "-"
        model = child.__class__
        url = reverse(f"admin:{model._meta.app_label}_{model._meta.model_name}_change", args=[obj.id_disp])
        return mark_safe(f'<a href="{url}">Editar {model._meta.verbose_name.title()}</a>')
    editar_subtipo.short_description = "Acción"

# Admin para MemoriasRam
@admin.register(MemoriasRam)
class MemoriasRamAdmin(AuditFieldsAdminMixin):
    list_display = ("id_ram", "marca", "frecuencia", "capacidad", "estado", "comprado_en", "region", 'created_at', 'created_by_display', 'updated_at', 'updated_by_display')
    search_fields = ("marca", "serie", "capacidad")
    list_filter = ("estado", "region")
    ordering = ("id_ram",)
    autocomplete_fields = ("region",)

# Admin para MemoriasRom
@admin.register(MemoriasRom)
class MemoriasRomAdmin(AuditFieldsAdminMixin):
    list_display = ("id_rom", "marca", "capacidad", "tipo", "serie", "estado", "comprado_en", "region", 'created_at', 'created_by_display', 'updated_at', 'updated_by_display')
    search_fields = ("marca", "serie", "capacidad")
    list_filter = ("estado", "region")
    ordering = ("id_rom",)
    autocomplete_fields = ("region",)

# Admin para Monitores
@admin.register(Monitores)
class MonitoresAdmin(AuditFieldsAdminMixin):
    list_display = ("id_monitor", "marca", "modelo", "serie", "estado", "comprado_en", "region", 'created_at', 'created_by_display', 'updated_at', 'updated_by_display')
    search_fields = ("marca", "modelo", "serie")
    list_filter = ("estado", "region")
    ordering = ("id_monitor",)
    autocomplete_fields = ("region",)

# Admin para TarjetasVideos
@admin.register(TarjetaVideo)
class TarjetasVideosAdmin(AuditFieldsAdminMixin):
    list_display = ("id_tvideo", "marca", "modelo", "vram", "serie", "estado", "comprado_en", "region", 'created_at', 'created_by_display', 'updated_at', 'updated_by_display')
    search_fields = ("marca", "modelo", "vram", "serie")
    list_filter = ("estado", "region")
    ordering = ("id_tvideo",)
    autocomplete_fields = ("region",)

# Admin para Responsables
@admin.register(Responsables)
class ResponsablesAdmin(AuditFieldsAdminMixin):
    list_display = ("id_responsable", "nombre", "region", "area", "cargo", "cedula", 'created_at', 'created_by_display', 'updated_at', 'updated_by_display')
    search_fields = ("nombre", "cedula", "cargo", "area")
    list_filter = ("region",)
    ordering = ("id_responsable",)
    autocomplete_fields = ("region",)

# Admin para Areas
@admin.register(Area)
class AreaAdmin(AuditFieldsAdminMixin):
    list_display = ("id_area", "nombre", "codigo","region", 'created_at', 'created_by_display', 'updated_at', 'updated_by_display')
    search_fields = ("nombre", "codigo")
    list_filter = ("nombre","region")
    ordering = ("id_area",)
    autocomplete_fields = ("region",)


# =========================================================
# Inlines para modelos con TimeStampedSoftDelete
# =========================================================

class AccesorioInline(admin.TabularInline):
    model = Accesorio
    fk_name = "pc"
    extra = 0
    fields = ("tipo", "marca", "modelo", "serie", "estado", "disponible", "codigo_qr", 'created_at', 'created_by_display', 'updated_at', 'updated_by_display', 'is_deleted')
    readonly_fields = ('created_at', 'updated_at', 'created_by_display', 'updated_by_display', 'is_deleted')
    show_change_link = True

    def created_by_display(self, obj):
        return obj.created_by.username if obj.created_by else 'N/A'
    created_by_display.short_description = 'Creado por'

    def updated_by_display(self, obj):
        return obj.updated_by.username if obj.updated_by else 'N/A'
    updated_by_display.short_description = 'Última actualización por'


# ---------- Form para manejar foto (BinaryField) ----------
class PCAdminForm(forms.ModelForm):
    foto_upload = forms.FileField(required=False, label="Foto (archivo)")
    limpiar_foto = forms.BooleanField(required=False, label="Eliminar foto")

    class Meta:
        model = PC
        exclude = ("foto",)

# ---------- Admin principal de PC ----------
@admin.register(PC)
class PCAdmin(AuditFieldsAdminMixin, SoftDeleteAdminMixin):
    form = PCAdminForm
    inlines = [AccesorioInline]

    list_display = (
        "id_pc", "nombre", "procesador", "so", "tipo",
        "responsable", "area", "region", "antivirus", "disponibilidad",
        "rams_count", "rom_count", "codigo_qr",
        "created_at", "created_by_display", "updated_at", "updated_by_display", "is_deleted",
    )
    list_filter = (
        "antivirus", "disponibilidad", "estado", "categoria",
        "area", "region", "responsable", "is_deleted",
    )
    search_fields = (
        "nombre", "procesador", "so", "tipo", "categoria",
        "descripcion", "codigo_qr",
        "responsable__nombre", "responsable__cedula",
        "created_by__username", "updated_by__username"
    )
    autocomplete_fields = ("gpu", "area", "responsable", "region", "ubicacion")
    date_hierarchy = "comprado_en"
    ordering = ("-created_at",)
    list_per_page = 50
    list_select_related = ("gpu", "area", "responsable", "region", "created_by", "updated_by")

    fieldsets = (
        ("Identificación y estado", {
            "fields": (("nombre", "tipo", "estado", "categoria"),
                       "descripcion",
                       ("antivirus", "disponibilidad"))
        }),
        ("Especificaciones", {
            "fields": (("procesador", "so"),
                       "software_dedicado",
                       "rams", "rom", "gpu")
        }),
        ("Relaciones", {
            "fields": (("responsable", "area", "region"), "ubicacion")
        }),
        ("Inventario", {
            "fields": (("codigo_qr", "comprado_en"),
                       "foto_upload", "limpiar_foto", "preview_foto")
        }),
        ("Metadatos de Auditoría", {
            "fields": (("created_at", "created_by_display"), ("updated_at", "updated_by_display"), "is_deleted")
        }),
    )

    def rams_count(self, obj):
        return len(obj.rams or [])
    rams_count.short_description = "RAM slots"

    def rom_count(self, obj):
        return len(obj.rom or [])
    rom_count.short_description = "ROM drives"

    def preview_foto(self, obj):
        if not obj.foto:
            return "-"
        data = b64encode(obj.foto).decode("utf-8")
        return format_html(
            '<img src="data:image/*;base64,{}" style="max-width:240px;max-height:240px;border-radius:4px;" />',
            data
        )
    preview_foto.short_description = "Vista previa"

    def save_model(self, request, obj, form, change):
        up = form.cleaned_data.get("foto_upload")
        clear = form.cleaned_data.get("limpiar_foto")
        if clear:
            obj.foto = None
        elif up:
            obj.foto = up.read()
        super().save_model(request, obj, form, change)


# =========================================================
# Accesorio
# =========================================================

@admin.register(Accesorio)
class AccesorioAdmin(AuditFieldsAdminMixin, SoftDeleteAdminMixin):
    list_display = ("id", "tipo", "marca", "modelo", "serie", "estado", "disponible", "pc_link", "area", "region", "responsable", "codigo_qr", 'created_at', 'created_by_display', 'updated_at', 'updated_by_display', "is_deleted")
    list_filter = ("disponible", "estado", "area", "region", "responsable", "is_deleted")
    search_fields = ("tipo", "marca", "modelo", "serie", "descripcion", "codigo_qr", "pc__nombre", "created_by__username", "updated_by__username")
    autocomplete_fields = ("region", "area", "responsable", "pc", "ubicacion")
    ordering = ("-created_at",)
    list_per_page = 50
    list_select_related = ("pc", "area", "region", "responsable", "created_by", "updated_by")

    def pc_link(self, obj):
        if not obj.pc_id:
            return "-"
        return format_html('<a href="/admin/{}/{}/{}/change/">{}</a>',
                           obj.pc._meta.app_label, obj.pc._meta.model_name, obj.pc.pk, obj.pc)
    pc_link.short_description = "PC"

    fieldsets = (
        (None, {
            "fields": (("tipo", "marca", "modelo"),
                       ("serie", "estado", "disponible"),
                       ("comprado_en", "codigo_qr"),
                       "descripcion",
                       "foto_upload", "limpiar_foto", "preview_foto"
                       )
        }),
        ("Asignación", {
            "fields": (("region", "area", "responsable"), ("pc", "ubicacion"))
        }),
        ("Metadatos de Auditoría", {
            "fields": (("created_at", "created_by_display"), ("updated_at", "updated_by_display"), "is_deleted")
        }),
    )

    form = PCAdminForm
    def save_model(self, request, obj, form, change):
        if hasattr(obj, 'foto'):
            up = form.cleaned_data.get("foto_upload")
            clear = form.cleaned_data.get("limpiar_foto")
            if clear:
                obj.foto = None
            elif up:
                obj.foto = up.read()
        super().save_model(request, obj, form, change)


# =========================================================
# Tablets
# =========================================================

@admin.register(Tablet)
class TabletAdmin(AuditFieldsAdminMixin, SoftDeleteAdminMixin):
    list_display = ("id_tablet", "nombre", "marca", "modelo", "serie", "capacidad", "ram", "estado", "disponibilidad", "region", "area", "responsable", "codigo_qr", 'created_at', 'created_by_display', 'updated_at', 'updated_by_display', "is_deleted")
    list_filter = ("disponibilidad", "estado", "region", "area", "responsable", "is_deleted")
    search_fields = ("nombre", "marca", "modelo", "serie", "capacidad", "ram", "codigo_qr", "descripcion", "created_by__username", "updated_by__username")
    autocomplete_fields = ("region", "area", "responsable")
    date_hierarchy = "comprado_en"
    ordering = ("-created_at",)
    list_per_page = 50
    list_select_related = ("region", "area", "responsable", "created_by", "updated_by")

    fieldsets = (
        (None, {
            "fields": (("nombre", "marca", "modelo"),
                       ("serie", "capacidad", "ram"),
                       ("estado", "disponibilidad"),
                       "descripcion",
                       ("comprado_en", "codigo_qr"),
                       "foto_upload", "limpiar_foto", "preview_foto"
                       )
        }),
        ("Asignación", {
            "fields": (("region", "area", "responsable"),)
        }),
        ("Metadatos de Auditoría", {
            "fields": (("created_at", "created_by_display"), ("updated_at", "updated_by_display"), "is_deleted")
        }),
    )
    form = PCAdminForm
    def save_model(self, request, obj, form, change):
        if hasattr(obj, 'foto'):
            up = form.cleaned_data.get("foto_upload")
            clear = form.cleaned_data.get("limpiar_foto")
            if clear:
                obj.foto = None
            elif up:
                obj.foto = up.read()
        super().save_model(request, obj, form, change)


# =========================================================
# Switches
# =========================================================

class VlanInline(admin.TabularInline):
    model = Vlan
    fk_name = "switch"
    extra = 0
    fields = ("numero_vlan", "nombre", "red", "isp", "descripcion")
    autocomplete_fields = ("red", "isp")
    show_change_link = True


@admin.register(Switch)
class SwitchAdmin(AuditFieldsAdminMixin, SoftDeleteAdminMixin):
    list_display = ("id_switch", "nombre", "marca", "modelo", "serie", "ip_gestion", "puertos", "estado", "disponibilidad", "region", "area", "responsable", "ubicacion", "codigo_qr", 'created_at', 'created_by_display', 'updated_at', 'updated_by_display', "is_deleted")
    list_filter = ("disponibilidad", "estado", "region", "area", "responsable", "is_deleted")
    search_fields = ("nombre", "marca", "modelo", "serie", "ip_gestion", "descripcion", "codigo_qr", "created_by__username", "updated_by__username")
    autocomplete_fields = ("region", "area", "responsable", "ubicacion")
    date_hierarchy = "comprado_en"
    ordering = ("-created_at",)
    list_per_page = 50
    list_select_related = ("region", "area", "responsable", "ubicacion", "created_by", "updated_by")
    inlines = [VlanInline]

    fieldsets = (
        (None, {
            "fields": (("nombre", "marca", "modelo"),
                       ("serie", "puertos", "estado"),
                       ("ip_gestion", "disponibilidad", "comprado_en"),
                       "descripcion",
                       "codigo_qr",
                       "foto_upload", "limpiar_foto", "preview_foto"
                       )
        }),
        ("Asignación", {
            "fields": (("region", "area", "responsable"), "ubicacion")
        }),
        ("Metadatos de Auditoría", {
            "fields": (("created_at", "created_by_display"), ("updated_at", "updated_by_display"), "is_deleted")
        }),
    )
    form = PCAdminForm
    def save_model(self, request, obj, form, change):
        if hasattr(obj, 'foto'):
            up = form.cleaned_data.get("foto_upload")
            clear = form.cleaned_data.get("limpiar_foto")
            if clear:
                obj.foto = None
            elif up:
                obj.foto = up.read()
        super().save_model(request, obj, form, change)


# =========================================================
# Routers
# =========================================================

@admin.register(Router)
class RouterAdmin(AuditFieldsAdminMixin, SoftDeleteAdminMixin):
    list_display = ("id_router", "nombre", "marca", "modelo", "serie", "ip_gestion", "wifi", "ssid", "estado", "disponibilidad", "isp", "red", "area", "region", "responsable", "ubicacion", "codigo_qr", 'created_at', 'created_by_display', 'updated_at', 'updated_by_display', "is_deleted")
    list_filter = ("disponibilidad", "estado", "wifi", "area", "region", "responsable", "is_deleted")
    search_fields = ("nombre", "marca", "modelo", "serie", "ip_gestion", "ssid", "descripcion", "codigo_qr", "created_by__username", "updated_by__username")
    autocomplete_fields = ("area", "region", "responsable", "red", "isp", "ubicacion")
    date_hierarchy = "comprado_en"
    ordering = ("-created_at",)
    list_per_page = 50
    list_select_related = ("area", "region", "responsable", "red", "isp", "ubicacion", "created_by", "updated_by")

    fieldsets = (
        (None, {
            "fields": (("nombre", "marca", "modelo"),
                       ("serie", "puertos_ether", "puertos_wan"),
                       ("antenas", "estado", "disponibilidad"),
                       ("comprado_en", "codigo_qr"),
                       "descripcion",
                       "foto_upload", "limpiar_foto", "preview_foto"
                       )
        }),
        ("Red / WiFi", {
            "fields": (("ip_gestion", "isp", "red"),
                       ("wifi", "ssid", "pass_wifi"),
                       ("usr_adm", "psw_adm"))
        }),
        ("Asignación", {
            "fields": (("area", "region", "responsable"), "ubicacion")
        }),
        ("Metadatos de Auditoría", {
            "fields": (("created_at", "created_by_display"), ("updated_at", "updated_by_display"), "is_deleted")
        }),
    )
    form = PCAdminForm
    def save_model(self, request, obj, form, change):
        if hasattr(obj, 'foto'):
            up = form.cleaned_data.get("foto_upload")
            clear = form.cleaned_data.get("limpiar_foto")
            if clear:
                obj.foto = None
            elif up:
                obj.foto = up.read()
        super().save_model(request, obj, form, change)


# =========================================================
# Lector LTO
# =========================================================

@admin.register(LectorLTO)
class LectorLTOAdmin(AuditFieldsAdminMixin, SoftDeleteAdminMixin):
    list_display = ("id", "marca", "modelo", "serie", "capacidad", "velocidad", "area", "region", "responsable", "codigo_qr", 'created_at', 'created_by_display', 'updated_at', 'updated_by_display', "is_deleted")
    list_filter = ("area", "region", "responsable", "is_deleted")
    search_fields = ("marca", "modelo", "serie", "capacidad", "velocidad", "codigo_qr", "created_by__username", "updated_by__username")
    autocomplete_fields = ("area", "region", "responsable")
    date_hierarchy = "comprado_en"
    ordering = ("-created_at",)
    list_per_page = 50
    list_select_related = ("area", "region", "responsable", "created_by", "updated_by")

    fieldsets = (
        (None, {
            "fields": (("marca", "modelo"),
                       ("serie", "capacidad", "velocidad"),
                       ("comprado_en", "codigo_qr"),
                       "foto_upload", "limpiar_foto", "preview_foto"
                       )
        }),
        ("Asignación", {
            "fields": (("area", "region", "responsable"),)
        }),
        ("Metadatos de Auditoría", {
            "fields": (("created_at", "created_by_display"), ("updated_at", "updated_by_display"), "is_deleted")
        }),
    )
    form = PCAdminForm
    def save_model(self, request, obj, form, change):
        if hasattr(obj, 'foto'):
            up = form.cleaned_data.get("foto_upload")
            clear = form.cleaned_data.get("limpiar_foto")
            if clear:
                obj.foto = None
            elif up:
                obj.foto = up.read()
        super().save_model(request, obj, form, change)


# =========================================================
# En/De coder
# =========================================================

@admin.register(EnDeCoder)
class EnDeCoderAdmin(AuditFieldsAdminMixin, SoftDeleteAdminMixin):
    list_display = ("id", "nombre", "marca", "modelo", "serie", "disponibilidad", "area", "region", "responsable", "codigo_qr", 'created_at', 'created_by_display', 'updated_at', 'updated_by_display', "is_deleted")
    list_filter = ("disponibilidad", "area", "region", "responsable", "is_deleted")
    search_fields = ("nombre", "marca", "modelo", "serie", "descripcion", "codigo_qr", "created_by__username", "updated_by__username")
    autocomplete_fields = ("area", "region", "responsable")
    date_hierarchy = "comprado_en"
    ordering = ("-created_at",)
    list_per_page = 50
    list_select_related = ("area", "region", "responsable", "created_by", "updated_by")

    fieldsets = (
        (None, {
            "fields": (("nombre", "marca", "modelo"),
                       ("serie", "disponibilidad"),
                       ("comprado_en", "codigo_qr"),
                       "descripcion",
                       "foto_upload", "limpiar_foto", "preview_foto"
                       )
        }),
        ("Asignación", {
            "fields": (("area", "region", "responsable"),)
        }),
        ("Metadatos de Auditoría", {
            "fields": (("created_at", "created_by_display"), ("updated_at", "updated_by_display"), "is_deleted")
        }),
    )
    form = PCAdminForm
    def save_model(self, request, obj, form, change):
        if hasattr(obj, 'foto'):
            up = form.cleaned_data.get("foto_upload")
            clear = form.cleaned_data.get("limpiar_foto")
            if clear:
                obj.foto = None
            elif up:
                obj.foto = up.read()
        super().save_model(request, obj, form, change)


# =========================================================
# Impresoras
# =========================================================

@admin.register(Impresora)
class ImpresoraAdmin(AuditFieldsAdminMixin, SoftDeleteAdminMixin):
    list_display = (
        "id", "nombre", "marca", "modelo", "serie",
        "tipo", "ip", "estado", "disponibilidad",
        "proveedor_imp",
        "area", "region", "responsable",
        "codigo_qr",
        "created_at", "created_by_display",
        "updated_at", "updated_by_display",
        "is_deleted",
    )
    list_filter = (
        "tipo", "disponibilidad", "estado",
        "proveedor_imp",
        "area", "region", "responsable", "is_deleted",
    )
    search_fields = (
        "nombre", "marca", "modelo", "serie", "ip",
        "descripcion", "observacion", "codigo_qr",
        "proveedor_imp__nombre",
        "created_by__username", "updated_by__username",
    )
    autocomplete_fields = ("area", "region", "responsable", "proveedor_imp", "toneres_compatibles", "ubicacion")
    date_hierarchy = "comprado_en"
    ordering = ("-created_at",)
    list_per_page = 50
    list_select_related = (
        "area", "region", "responsable",
        "proveedor_imp", "ubicacion",
        "created_by", "updated_by",
    )
    readonly_fields = (
        'created_at', 'updated_at',
        'created_by_display', 'updated_by_display',
        'preview_foto',
    )

    fieldsets = (
        ("Identificación", {
            "fields": (
                ("nombre", "marca", "modelo"),
                ("serie", "tipo", "ip"),
                ("estado", "disponibilidad"),
            )
        }),
        ("Control de Toner/Tinta", {
            "fields": (
                "proveedor_imp",
                "toneres_compatibles",
                "observacion",
            )
        }),
        ("Asignación general", {
            "fields": (("area", "region", "responsable"),)
        }),
        ("Inventario", {
            "fields": (
                "ubicacion",
                ("comprado_en", "codigo_qr"),
                "descripcion",
                "foto_upload", "limpiar_foto", "preview_foto",
            )
        }),
        ("Metadatos de Auditoría", {
            "classes": ("collapse",),
            "fields": (
                ("created_at", "created_by_display"),
                ("updated_at", "updated_by_display"),
                "is_deleted",
            ),
        }),
    )
    form = PCAdminForm

    def preview_foto(self, obj):
        if not obj.foto:
            return "-"
        from base64 import b64encode
        from django.utils.html import format_html
        data = b64encode(obj.foto).decode("utf-8")
        return format_html(
            '<img src="data:image/*;base64,{}" style="max-width:240px;max-height:240px;border-radius:4px;" />',
            data
        )
    preview_foto.short_description = "Vista previa"

    def save_model(self, request, obj, form, change):
        if hasattr(obj, 'foto'):
            up = form.cleaned_data.get("foto_upload")
            clear = form.cleaned_data.get("limpiar_foto")
            if clear:
                obj.foto = None
            elif up:
                obj.foto = up.read()
        super().save_model(request, obj, form, change)


# =========================================================
# Procesadores, Motherboards, Mouses, Parlantes
# =========================================================

@admin.register(Procesadores)
class ProcesadoresAdmin(AuditFieldsAdminMixin):
    list_display = ("id_cpu", "marca", "nombre", "estado", "comprado_en", "region", 'created_at', 'created_by_display', 'updated_at', 'updated_by_display')
    search_fields = ("marca", "nombre")
    list_filter = ("estado", "region", "marca")
    ordering = ("marca", "nombre")
    autocomplete_fields = ("region",)


@admin.register(Motherboards)
class MotherboardsAdmin(AuditFieldsAdminMixin):
    list_display = ("id_motherboard", "marca", "nombre", "serie", "estado", "comprado_en", "region", 'created_at', 'created_by_display', 'updated_at', 'updated_by_display')
    search_fields = ("marca", "nombre", "serie")
    list_filter = ("estado", "region", "marca")
    ordering = ("marca", "nombre")
    autocomplete_fields = ("region",)


@admin.register(Mouses)
class MousesAdmin(AuditFieldsAdminMixin):
    list_display = ("id_mouse", "marca", "modelo", "serie", "estado", "comprado_en", "region", 'created_at', 'created_by_display', 'updated_at', 'updated_by_display')
    search_fields = ("marca", "modelo", "serie")
    list_filter = ("estado", "region", "marca")
    ordering = ("marca", "modelo")
    autocomplete_fields = ("region",)


@admin.register(Parlantes)
class ParlantesAdmin(AuditFieldsAdminMixin):
    list_display = ("id_parlante", "marca", "modelo", "serie", "estado", "comprado_en", "region", 'created_at', 'created_by_display', 'updated_at', 'updated_by_display')
    search_fields = ("marca", "modelo", "serie")
    list_filter = ("estado", "region", "marca")
    ordering = ("marca", "modelo")
    autocomplete_fields = ("region",)
