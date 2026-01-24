#tecnica/models.py
from django.db import models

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

    # Relación de muchos a muchos con los técnicos
    tecnicos_asignados = models.ManyToManyField('auth.User', related_name='mantenimientos_asignados', through='MantenimientoTecnicos')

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
