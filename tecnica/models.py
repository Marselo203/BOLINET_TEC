#tecnica/models.py
from django.db import models
from django.utils import timezone

class UbicacionTecnica(models.Model):
    nombre = models.CharField(max_length=150)
    locacion = models.CharField(max_length=255)

    def __str__(self):
        return self.nombre
class EquipoTecnica(models.Model):
    nombre = models.CharField(max_length=150)
    propietario = models.CharField(max_length=150, blank=True, null=True) # Deprecated but kept for safety
    ubicacion = models.ForeignKey(UbicacionTecnica, on_delete=models.CASCADE)
    marca = models.CharField(max_length=100, blank=True, null=True)
    modelo = models.CharField(max_length=100, blank=True, null=True)
    serie = models.CharField(max_length=100, blank=True, null=True)
    codigo = models.CharField(max_length=100, blank=True, null=True)
    
    # Nuevos campos
    categoria = models.CharField(max_length=100, blank=True, null=True)
    sub_categoria = models.CharField(max_length=100, blank=True, null=True)
    region = models.ForeignKey('core.Regiones', on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Ciudad")
    area = models.ForeignKey('core.Area', on_delete=models.SET_NULL, null=True, blank=True)
    descripcion = models.TextField(blank=True, null=True)
    estado_equipo = models.CharField(max_length=100, blank=True, null=True)
    responsable = models.ForeignKey('core.Responsables', on_delete=models.SET_NULL, null=True, blank=True)
    activo = models.BooleanField(default=True, verbose_name="Activo")
    foto = models.ImageField(
        upload_to='equipos/',
        blank=True, null=True,
        verbose_name="Foto del equipo",
    )

    def __str__(self):
        return f"{self.nombre} - {self.marca} {self.modelo}"
class Mantenimiento(models.Model):
    PENDIENTE = 'PENDIENTE'
    EN_CURSO = 'EN CURSO'
    COMPLETADO = 'COMPLETADO'
    COMPLETADO_CON_RETRASO = 'COMPLETADO_CON_RETRASO'
    EXPIRADO = 'EXPIRADO'

    ESTADO_CHOICES = [
        (PENDIENTE, 'Pendiente'),
        (EN_CURSO, 'En curso'),
        (COMPLETADO, 'Completado'),
        (COMPLETADO_CON_RETRASO, 'Completado con Retraso'),
        (EXPIRADO, 'Expirado'),
    ]
    
    tipo_mantenimiento = models.CharField(max_length=20, choices=[('PREVENTIVO', 'Preventivo'), ('CORRECTIVO', 'Correctivo')])
    estado = models.CharField(max_length=30, choices=ESTADO_CHOICES, default=PENDIENTE)
    equipo = models.ForeignKey(EquipoTecnica, on_delete=models.CASCADE)
    usuario_jefe = models.ForeignKey('auth.User', related_name='mantenimientos_jefe', on_delete=models.CASCADE)
    descripcion_funcionamiento = models.TextField(blank=True, null=True)
    fecha_asignada = models.DateField()
    fecha_ejecutada = models.DateField(blank=True, null=True)
    fecha_proxima = models.DateField(blank=True, null=True)
    observaciones = models.TextField(blank=True, null=True)
    conclusion = models.TextField(blank=True, null=True)
    firma_tecnico = models.ForeignKey('auth.User', related_name='firma_tecnico', blank=True, null=True, on_delete=models.SET_NULL)
    firmado_por_jefe = models.BooleanField(default=False)
    resultados = models.TextField(blank=True, null=True)  # Nuevo campo para resultados

    # ---- Campos de historial inmutable ----
    is_locked = models.BooleanField(default=False, verbose_name="Bloqueado (Historial)")
    completado_en = models.DateTimeField(null=True, blank=True, verbose_name="Completado en")
    completado_por = models.ForeignKey(
        'auth.User',
        related_name='mantenimientos_completados',
        null=True, blank=True,
        on_delete=models.SET_NULL,
        verbose_name="Completado por"
    )
    
    # Nuevos campos solicitados
    descripcion_mantenimiento = models.TextField(blank=True, null=True, verbose_name="Descripción del Mantenimiento")
    equipo_material_insumos = models.TextField(blank=True, null=True, verbose_name="Equipo, Material e Insumos Utilizados")
    contador_horas = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name="Contador de Horas")
    
    # Nuevos campos para flujo tecnico
    hora_inicio = models.TimeField(blank=True, null=True)
    hora_fin = models.TimeField(blank=True, null=True)
    procedimientos_realizados = models.TextField(blank=True, null=True)
    
    estado_recepcion = models.TextField(blank=True, null=True)

    ESTADO_ENTREGA_CHOICES = [
        ('CON_EXITO', 'Con Éxito (Funciona)'),
        ('SIN_EXITO', 'Sin Éxito (No Funciona)'),
    ]
    estado_entrega = models.CharField(max_length=20, choices=ESTADO_ENTREGA_CHOICES, default='CON_EXITO', blank=True, null=True)

    # ---- Campos de flujo de aprobación del Jefe ----
    APROBACION_CHOICES = [
        ('PENDIENTE_REVISION', 'Pendiente de Revisión'),
        ('APROBADO',           'Aprobado'),
        ('RECHAZADO',          'Rechazado'),
    ]
    aprobacion_jefe = models.CharField(
        max_length=20, choices=APROBACION_CHOICES,
        null=True, blank=True, verbose_name="Aprobación del Jefe"
    )
    observaciones_jefe = models.TextField(
        null=True, blank=True, verbose_name="Observaciones del Jefe"
    )
    intervalo_proximo_meses = models.PositiveSmallIntegerField(
        null=True, blank=True, verbose_name="Intervalo próximo (meses)"
    )

    # Relación de muchos a muchos con los técnicos
    tecnicos_asignados = models.ManyToManyField('auth.User', related_name='mantenimientos_asignados', through='MantenimientoTecnicos')

    def save(self, *args, **kwargs):
        """
        Auto-lock when the maintenance reaches a terminal state.
        Once locked, no further changes are allowed via this model layer.
        """
        TERMINAL_STATES = [self.COMPLETADO, self.COMPLETADO_CON_RETRASO, self.EXPIRADO]
        if not self.is_locked and self.estado in TERMINAL_STATES:
            self.is_locked = True
            if not self.completado_en:
                self.completado_en = timezone.now()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Mantenimiento {self.id} - {self.tipo_mantenimiento}"
class MantenimientoTecnicos(models.Model):
    PENDIENTE = 'PENDIENTE'
    EN_CURSO = 'EN CURSO'
    COMPLETADO = 'COMPLETADO'

    ESTADO_CHOICES = [
        (PENDIENTE, 'Pendiente'),
        (EN_CURSO, 'En curso'),
        (COMPLETADO, 'Completado'),
    ]
    
    mantenimiento = models.ForeignKey(Mantenimiento, on_delete=models.CASCADE)
    tecnico = models.ForeignKey('auth.User', on_delete=models.CASCADE)  # El técnico asignado
    fecha_asignacion = models.DateField(auto_now_add=True)
    fecha_finalizacion = models.DateField(null=True, blank=True)
    estado = models.CharField(max_length=20, choices=ESTADO_CHOICES, default=PENDIENTE)

    class Meta:
        unique_together = ('mantenimiento', 'tecnico')  # Evita duplicados

    def __str__(self):
        return f"Asignación Técnico {self.tecnico.username} a Mantenimiento {self.mantenimiento.id}"


def _mant_foto_path(instance, filename):
    return f'mantenimientos/{instance.mantenimiento_id}/{filename}'


class FotoMantenimiento(models.Model):
    """
    Up to 2 optional photos per maintenance report.
    Files are stored in MEDIA_ROOT/mantenimientos/<mant_id>/.
    """
    mantenimiento = models.ForeignKey(
        Mantenimiento,
        on_delete=models.CASCADE,
        related_name='fotos',
    )
    foto = models.ImageField(upload_to=_mant_foto_path, verbose_name='Foto')
    subida_en = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['subida_en']

    def __str__(self):
        return f'Foto #{self.pk} — Mantenimiento #{self.mantenimiento_id}'

# ==========================================
# MÓDULO DE INFORMES DE TURNO
# ==========================================

class TurnoChoices(models.TextChoices):
    MANANA = 'MANANA', 'Mañana'
    NOCHE = 'NOCHE', 'Noche'
    FIN_SEMANA = 'FIN_SEMANA', 'Fin de Semana'

class EstadoReporteChoices(models.TextChoices):
    NORMALIDAD = 'NORMALIDAD', 'Con normalidad'
    FALLA = 'FALLA', 'Falla'
    AUSENCIA = 'AUSENCIA', 'Ausencia / No hubo'

class SenalMonitoreo(models.Model):
    nombre = models.CharField(max_length=150)
    regiones = models.ManyToManyField('core.Regiones', related_name='senales_monitoreo', blank=True)
    orden = models.IntegerField(default=0)
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ['orden']
        verbose_name_plural = 'Señales de Monitoreo'

    def __str__(self):
        return self.nombre

class ProgramaTurno(models.Model):
    nombre = models.CharField(max_length=150)
    region = models.ForeignKey('core.Regiones', on_delete=models.CASCADE, related_name='programas_turno')
    turno = models.CharField(max_length=20, choices=TurnoChoices.choices)
    orden = models.IntegerField(default=0)
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ['region', 'turno', 'orden']
        verbose_name_plural = 'Programas por Turno'

    def __str__(self):
        return f"{self.nombre} ({self.region} - {self.get_turno_display()})"

class ParametroPrograma(models.Model):
    programa = models.ForeignKey(ProgramaTurno, on_delete=models.CASCADE, related_name='parametros')
    nombre = models.CharField(max_length=150)
    parent = models.ForeignKey('self', on_delete=models.CASCADE, null=True, blank=True, related_name='subparametros', verbose_name="Elemento Padre")
    orden = models.IntegerField(default=0)
    activo = models.BooleanField(default=True)

    class Meta:
        ordering = ['programa', 'parent__orden', 'orden']
        verbose_name_plural = 'Parámetros de Programas'

    def __str__(self):
        if self.parent:
            return f"{self.parent.nombre} -> {self.nombre} ({self.programa.nombre})"
        return f"{self.nombre} ({self.programa.nombre})"

class CargoOperador(models.Model):
    nombre = models.CharField(max_length=150)
    region = models.ForeignKey('core.Regiones', on_delete=models.CASCADE, related_name='cargos_operador')
    orden = models.IntegerField(default=0)
    activo = models.BooleanField(default=True)
    usar_texto_libre = models.BooleanField(
        default=False,
        verbose_name="Usar texto libre para responsable",
        help_text="Si está activo, el campo 'Responsable' en el informe será texto libre (ej. pasante). "
                  "Si no, se selecciona de la lista de responsables registrados."
    )

    class Meta:
        ordering = ['region', 'orden']
        verbose_name_plural = 'Cargos de Operadores'

    def __str__(self):
        return f"{self.nombre} ({self.region})"


class AsignacionOperadorDefault(models.Model):
    cargo = models.ForeignKey(CargoOperador, on_delete=models.CASCADE)
    responsable = models.ForeignKey('core.Responsables', on_delete=models.CASCADE)
    turno = models.CharField(max_length=20, choices=TurnoChoices.choices)

    class Meta:
        unique_together = ('cargo', 'turno')
        verbose_name_plural = 'Asignaciones de Operadores por Defecto'

    def __str__(self):
        return f"{self.cargo} - {self.responsable} para {self.get_turno_display()}"

def _default_adelantos_noticias():
    return []


class InformeTurno(models.Model):
    fecha = models.DateField(default=timezone.now)
    region = models.ForeignKey('core.Regiones', on_delete=models.CASCADE, related_name='informes_turno')
    turno = models.CharField(max_length=20, choices=TurnoChoices.choices)
    tecnico = models.ForeignKey('auth.User', on_delete=models.SET_NULL, null=True, related_name='informes_creados')
    hora_entrada = models.TimeField(verbose_name="Hora de Entrada")
    hora_salida = models.TimeField(verbose_name="Hora de Salida")
    observaciones_generales = models.TextField(blank=True, null=True)
    adelantos_noticias = models.JSONField(
        default=_default_adelantos_noticias,
        blank=True,
        verbose_name='Noticias extras / adelanto inf.',
        help_text='Filas dinámicas: hora y observaciones (ej. adelantos de noticiero).',
    )
    equipos_en_reparacion = models.TextField(blank=True, null=True, verbose_name="Equipos en Reparación", help_text="Detalle de equipos que no se están usando")
    completado = models.BooleanField(default=False, verbose_name="Completado")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        unique_together = ('fecha', 'region', 'turno')
        verbose_name_plural = 'Informes de Turno'

    def __str__(self):
        return f"Informe {self.region} - {self.get_turno_display()} ({self.fecha})"

class DetalleSenal(models.Model):
    informe = models.ForeignKey(InformeTurno, on_delete=models.CASCADE, related_name='detalles_senales')
    senal = models.ForeignKey(SenalMonitoreo, on_delete=models.CASCADE)
    estado = models.CharField(max_length=20, choices=EstadoReporteChoices.choices, default=EstadoReporteChoices.NORMALIDAD)
    observacion = models.TextField(blank=True, null=True)

class DetallePrograma(models.Model):
    informe = models.ForeignKey(InformeTurno, on_delete=models.CASCADE, related_name='detalles_programas')
    parametro = models.ForeignKey(ParametroPrograma, on_delete=models.CASCADE)
    estado = models.CharField(max_length=20, choices=EstadoReporteChoices.choices, default=EstadoReporteChoices.NORMALIDAD)
    observacion = models.TextField(blank=True, null=True)

class DetalleOperador(models.Model):
    informe = models.ForeignKey(InformeTurno, on_delete=models.CASCADE, related_name='detalles_operadores')
    cargo = models.ForeignKey(CargoOperador, on_delete=models.CASCADE)
    responsable_fk = models.ForeignKey(
        'core.Responsables', on_delete=models.SET_NULL, blank=True, null=True,
        verbose_name="Responsable (de la lista)"
    )
    responsable = models.CharField(max_length=200, blank=True, null=True, verbose_name="Responsable (texto libre)")
    estado = models.CharField(max_length=20, choices=EstadoReporteChoices.choices, default=EstadoReporteChoices.NORMALIDAD)
    observacion = models.TextField(blank=True, null=True)

    @property
    def nombre_responsable(self):
        """Devuelve el nombre a mostrar: FK si existe, sino texto libre."""
        if self.responsable_fk_id:
            return self.responsable_fk.nombre
        return self.responsable or ''

