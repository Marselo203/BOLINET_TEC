# tecnica/admin.py
from django.contrib import admin
from tecnica.models import (
    UbicacionTecnica, EquipoTecnica, Mantenimiento, MantenimientoTecnicos,
    SenalMonitoreo, ProgramaTurno, ParametroPrograma, CargoOperador, AsignacionOperadorDefault,
    InformeTurno, DetalleSenal, DetallePrograma, DetalleOperador
)


@admin.register(UbicacionTecnica)
class UbicacionTecnicaAdmin(admin.ModelAdmin):
    list_display = ("id", "nombre", "locacion")
    search_fields = ("nombre", "locacion")
    ordering = ("nombre",)


@admin.register(EquipoTecnica)
class EquipoTecnicaAdmin(admin.ModelAdmin):
    list_display = (
        "id", "nombre", "marca", "modelo", "serie", "codigo", 
        "categoria", "sub_categoria", "estado_equipo", "ubicacion", 
        "region", "area", "responsable"
    )
    list_editable = ("estado_equipo",)
    search_fields = (
        "nombre", "marca", "modelo", "serie", "codigo", 
        "descripcion", "categoria", "sub_categoria"
    )
    list_filter = (
        "categoria", "sub_categoria", "estado_equipo",
        "ubicacion", "region", "area", "responsable",
    )
    autocomplete_fields = ("ubicacion", "region", "area", "responsable")
    ordering = ("nombre",)
    list_per_page = 50
    list_select_related = ("ubicacion", "region", "area", "responsable")
    
    fieldsets = (
        ("Información Básica", {
            "fields": (("nombre", "codigo"), ("marca", "modelo", "serie"))
        }),
        ("Categorización", {
            "fields": (("categoria", "sub_categoria"), "estado_equipo")
        }),
        ("Ubicación y Asignación", {
            "fields": (("ubicacion", "region"), ("area", "responsable"))
        }),
        ("Detalles Adicionales", {
            "fields": ("descripcion",)
        }),
    )


class MantenimientoTecnicosInline(admin.TabularInline):
    model = MantenimientoTecnicos
    extra = 1
    autocomplete_fields = ("tecnico",)
    fields = ("tecnico", "estado", "fecha_asignacion", "fecha_finalizacion")
    readonly_fields = ("fecha_asignacion",)


@admin.register(Mantenimiento)
class MantenimientoAdmin(admin.ModelAdmin):
    list_display = (
        "id", "tipo_mantenimiento", "estado", "equipo", 
        "usuario_jefe", "fecha_asignada", "fecha_ejecutada",
        "fecha_proxima", "firmado_por_jefe", "contador_horas",
        "estado_entrega", "get_tecnicos_asignados"
    )
    list_filter = (
        "tipo_mantenimiento", "estado", "estado_entrega",
        "firmado_por_jefe", ("fecha_asignada", admin.DateFieldListFilter),
        ("fecha_ejecutada", admin.DateFieldListFilter),
        ("fecha_proxima", admin.DateFieldListFilter),
        "usuario_jefe", "equipo__categoria", "equipo__region",
    )
    search_fields = (
        "id", "equipo__nombre", "equipo__marca", "equipo__modelo",
        "equipo__codigo", "usuario_jefe__username", "usuario_jefe__first_name",
        "usuario_jefe__last_name", "descripcion_funcionamiento", 
        "descripcion_mantenimiento", "equipo_material_insumos", "observaciones", 
        "conclusion", "procedimientos_realizados",
    )
    autocomplete_fields = ("equipo", "usuario_jefe", "firma_tecnico")
    date_hierarchy = "fecha_asignada"
    ordering = ("-fecha_asignada",)
    inlines = [MantenimientoTecnicosInline]
    list_per_page = 50
    list_select_related = ("equipo", "usuario_jefe", "firma_tecnico")
    
    actions = ["marcar_como_completado", "marcar_como_en_curso", "marcar_como_pendiente"]
    
    def get_tecnicos_asignados(self, obj):
        tecnicos = obj.tecnicos_asignados.all()[:3]
        if tecnicos:
            names = ", ".join([t.username for t in tecnicos])
            count = obj.tecnicos_asignados.count()
            if count > 3:
                names += f" (+{count - 3} más)"
            return names
        return "-"
    get_tecnicos_asignados.short_description = "Técnicos Asignados"
    
    @admin.action(description="Marcar como COMPLETADO")
    def marcar_como_completado(self, request, queryset):
        updated = queryset.update(estado=Mantenimiento.COMPLETADO)
        self.message_user(request, f"{updated} mantenimiento(s) marcado(s) como COMPLETADO.")
    
    @admin.action(description="Marcar como EN CURSO")
    def marcar_como_en_curso(self, request, queryset):
        updated = queryset.update(estado=Mantenimiento.EN_CURSO)
        self.message_user(request, f"{updated} mantenimiento(s) marcado(s) como EN CURSO.")
    
    @admin.action(description="Marcar como PENDIENTE")
    def marcar_como_pendiente(self, request, queryset):
        updated = queryset.update(estado=Mantenimiento.PENDIENTE)
        self.message_user(request, f"{updated} mantenimiento(s) marcado(s) como PENDIENTE.")
    
    fieldsets = (
        ("Información General", {
            "fields": (("tipo_mantenimiento", "estado"), "equipo", "usuario_jefe")
        }),
        ("Fechas", {
            "fields": (("fecha_asignada", "fecha_ejecutada", "fecha_proxima"), ("hora_inicio", "hora_fin"))
        }),
        ("Descripción y Detalles", {
            "fields": ("descripcion_funcionamiento", "descripcion_mantenimiento", "equipo_material_insumos", "procedimientos_realizados")
        }),
        ("Estado y Resultados", {
            "fields": (("estado_recepcion", "estado_entrega"), "resultados", "observaciones", "conclusion", "contador_horas")
        }),
        ("Firmas y Aprobación", {
            "fields": ("firma_tecnico", "firmado_por_jefe")
        }),
    )
    
    def get_readonly_fields(self, request, obj=None):
        readonly = []
        if obj and obj.firmado_por_jefe:
            readonly = ["tipo_mantenimiento", "equipo", "usuario_jefe", "fecha_asignada", "descripcion_funcionamiento"]
        if obj and request.user.groups.filter(name='Técnicos').exists() and obj.estado == Mantenimiento.COMPLETADO:
            return [f.name for f in self.model._meta.fields]
        return readonly
    
    def has_change_permission(self, request, obj=None):
        if request.user.is_superuser or request.user.groups.filter(name__in=['Administradores', 'Jefe de Técnica']).exists():
            return True
        if obj and request.user.groups.filter(name='Técnicos').exists() and obj.estado == Mantenimiento.COMPLETADO:
            return False
        return super().has_change_permission(request, obj)


@admin.register(MantenimientoTecnicos)
class MantenimientoTecnicosAdmin(admin.ModelAdmin):
    list_display = (
        "id", "mantenimiento", "get_equipo", "tecnico", "estado", 
        "fecha_asignacion", "fecha_finalizacion", "get_mantenimiento_estado"
    )
    list_filter = ("estado", ("fecha_asignacion", admin.DateFieldListFilter), ("fecha_finalizacion", admin.DateFieldListFilter),
                   "mantenimiento__tipo_mantenimiento", "mantenimiento__estado")
    search_fields = ("mantenimiento__id", "mantenimiento__equipo__nombre", "mantenimiento__equipo__codigo",
                     "tecnico__username", "tecnico__first_name", "tecnico__last_name")
    autocomplete_fields = ("mantenimiento", "tecnico")
    date_hierarchy = "fecha_asignacion"
    ordering = ("-fecha_asignacion",)
    readonly_fields = ("fecha_asignacion",)
    list_per_page = 50
    list_select_related = ("mantenimiento", "mantenimiento__equipo", "tecnico")
    
    def get_equipo(self, obj):
        return obj.mantenimiento.equipo.nombre if obj.mantenimiento and obj.mantenimiento.equipo else "-"
    get_equipo.short_description = "Equipo"
    get_equipo.admin_order_field = "mantenimiento__equipo__nombre"
    
    def get_mantenimiento_estado(self, obj):
        return obj.mantenimiento.estado if obj.mantenimiento else "-"
    get_mantenimiento_estado.short_description = "Estado Mantenimiento"
    get_mantenimiento_estado.admin_order_field = "mantenimiento__estado"
    
    fieldsets = ((None, {"fields": ("mantenimiento", "tecnico", ("estado", "fecha_asignacion", "fecha_finalizacion"))}),)


# ==========================================
# MÓDULO DE INFORMES DE TURNO
# ==========================================

class ParametroProgramaInline(admin.TabularInline):
    model = ParametroPrograma
    extra = 1


@admin.register(ProgramaTurno)
class ProgramaTurnoAdmin(admin.ModelAdmin):
    list_display = ("nombre", "region", "turno", "orden", "activo")
    list_filter = ("region", "turno", "activo")
    search_fields = ("nombre",)
    autocomplete_fields = ("region",)  # Solo 'region' es FK; 'turno' no lo es
    inlines = [ParametroProgramaInline]
    ordering = ("region", "turno", "orden")


@admin.register(SenalMonitoreo)
class SenalMonitoreoAdmin(admin.ModelAdmin):
    list_display = ("nombre", "orden", "activo")
    list_filter = ("regiones", "activo")
    search_fields = ("nombre",)
    autocomplete_fields = ("regiones",)  # ManyToManyField válido
    ordering = ("orden",)


@admin.register(CargoOperador)
class CargoOperadorAdmin(admin.ModelAdmin):
    list_display = ("nombre", "region", "orden", "activo")
    list_filter = ("region", "activo")
    search_fields = ("nombre",)
    autocomplete_fields = ("region",)  # FK válido
    ordering = ("region", "orden")


@admin.register(AsignacionOperadorDefault)
class AsignacionOperadorDefaultAdmin(admin.ModelAdmin):
    list_display = ("cargo", "responsable", "turno")
    list_filter = ("turno", "cargo__region")
    search_fields = ("cargo__nombre", "responsable__nombre", "responsable__apellido")
    # 'cargo' y 'responsable' son FK; 'turno' no lo es, por eso lo quitamos
    autocomplete_fields = ("cargo", "responsable")


# ===== INLINES para InformeTurno =====
class DetalleSenalInline(admin.TabularInline):
    model = DetalleSenal
    extra = 0
    autocomplete_fields = ("senal",)  # FK válido


class DetalleProgramaInline(admin.TabularInline):
    model = DetallePrograma
    extra = 0
    # 'programa' no es FK, por lo tanto no se pone autocomplete
    # autocomplete_fields = ("programa",)  # COMENTADO


class DetalleOperadorInline(admin.TabularInline):
    model = DetalleOperador
    extra = 0
    # 'operador' y 'persona_asignada' no son FK (o no existen), se comentan
    # autocomplete_fields = ("operador", "persona_asignada")


@admin.register(InformeTurno)
class InformeTurnoAdmin(admin.ModelAdmin):
    list_display = ("__str__", "fecha", "region", "turno", "tecnico", "created_at")
    list_filter = ("region", "turno", "fecha")
    search_fields = ("tecnico__username", "observaciones_generales")
    date_hierarchy = "fecha"
    # 'region' y 'tecnico' son FK; 'turno' no lo es
    autocomplete_fields = ("region", "tecnico")
    inlines = [DetalleSenalInline, DetalleProgramaInline, DetalleOperadorInline]