# core/models.py
from django.db import models
from django.core.exceptions import ObjectDoesNotExist
from django.utils import timezone
from django.db.models import Q
from django.contrib.postgres.indexes import GinIndex
from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models.signals import post_save
from django.dispatch import receiver

# Obtener el modelo de usuario de manera robusta
User = get_user_model()


class UserProfile(models.Model):
    """
    Extends the built-in User model with extra flags.
    Auto-created for every User via the post_save signal below.
    """
    user = models.OneToOneField(
        User,
        on_delete=models.CASCADE,
        related_name='profile',
        verbose_name='Usuario',
    )
    cargo = models.CharField(
        max_length=255,
        blank=True,
        null=True,
        verbose_name='Cargo',
        help_text='Cargo o puesto del usuario en la empresa.'
    )
    force_password_change = models.BooleanField(
        default=False,
        verbose_name='Forzar cambio de contraseña',
        help_text=(
            'Si está marcado, el usuario deberá establecer una nueva contraseña '
            'la próxima vez que inicie sesión.'
        ),
    )
    region = models.ForeignKey(
        'Regiones',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='usuarios_perfil',
        verbose_name='Región asignada',
        help_text=(
            'Para usuarios en grupos Técnicos o Visualizadores: limita inventario, '
            'mantenimientos e informes de turno a esta región. Dejar vacío hasta asignar.'
        ),
    )
    vision_global_tecnica = models.BooleanField(
        default=False,
        verbose_name='Visión Global (Técnica)',
        help_text='Si está marcado, el técnico podrá ver el inventario y mantenimientos de todas las regiones.',
    )

    class Meta:
        verbose_name = 'Perfil de usuario'
        verbose_name_plural = 'Perfiles de usuarios'

    def __str__(self):
        return f'Perfil de {self.user.username}'


@receiver(post_save, sender=User)
def create_user_profile(sender, instance, created, **kwargs):
    """Create a UserProfile automatically whenever a new User is saved."""
    if created:
        UserProfile.objects.get_or_create(user=instance)


class AuditFieldsMixin(models.Model):
    """
    Mixin para añadir campos de auditoría a los modelos.
    Incluye campos para registrar la fecha de creación, la última fecha de actualización,
    el usuario que creó el registro y el usuario que lo actualizó por última vez.
    """
    created_at = models.DateTimeField(default=timezone.now, editable=False)
    updated_at = models.DateTimeField(default=timezone.now)
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='%(class)s_created_by',
        verbose_name='Creado por'
    )
    updated_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='%(class)s_updated_by',
        verbose_name='Última actualización por'
    )

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        # Asegúrate de que updated_at se actualice en cada save
        self.updated_at = timezone.now()
        super().save(*args, **kwargs)

class TimeStampedSoftDelete(AuditFieldsMixin):
    is_deleted = models.BooleanField(default=False)

    class Meta:
        abstract = True

    def delete(self, *args, **kwargs):
        self.is_deleted = True
        self.save()

# --- Modelos existentes, ahora heredando de AuditFieldsMixin o TimeStampedSoftDelete ---

class Area(AuditFieldsMixin, models.Model):
    id_area = models.BigAutoField(primary_key=True)
    nombre = models.TextField(blank=True, null=True)
    codigo = models.TextField(blank=True, null=True)
    region = models.ForeignKey('Regiones', models.DO_NOTHING, blank=True, null=True)

    class Meta:
        db_table = 'area'
    
    def __str__(self):
        return f" {self.nombre} ({self.codigo}) ({self.region})"







class Consumos(AuditFieldsMixin, models.Model):
    consumo_id = models.BigAutoField(primary_key=True)
    fecha = models.DateField()
    hora = models.TimeField()
    id_sims = models.ForeignKey('Sims', models.DO_NOTHING, db_column='id_sims')
    unidad = models.TextField()
    consumo = models.TextField()
    activo = models.BooleanField()

    class Meta:
        db_table = "consumos"
        verbose_name = "Consumo"
        verbose_name_plural = "Consumos"

    def __str__(self):
        return f"{self.fecha} {self.hora} | {self.id_sims} | {self.unidad} {self.consumo}"

class Proveedor(AuditFieldsMixin, models.Model):
    proveedor_id = models.BigAutoField(primary_key=True)
    nombre       = models.TextField()
    activo       = models.BooleanField(default=True)

    class Meta:
        db_table = "proveedores"
        verbose_name = "Proveedor"
        verbose_name_plural = "Proveedores"

    def __str__(self):
        return self.nombre







class Regiones(AuditFieldsMixin, models.Model):
    region_id = models.AutoField(primary_key=True)
    nombre = models.TextField()
    codigo = models.TextField(unique=True)
    activo = models.BooleanField(default=True)


    class Meta:
        db_table = "regiones"
        verbose_name = "Región"
        verbose_name_plural = "Regiones"

    def __str__(self):
        return f"{self.nombre} ({self.codigo})"

class CelularesCamco(AuditFieldsMixin, models.Model):
    id_celcom = models.BigAutoField(primary_key=True)
    proveedor = models.TextField(blank=True, null=True)
    celular = models.TextField(blank=True, null=True)
    instancia = models.TextField(blank=True, null=True)
    plan = models.TextField(blank=True, null=True)
    region = models.ForeignKey(Regiones, models.DO_NOTHING, blank=True, null=True)

    class Meta:
        db_table = 'celulares_camco'

class Cuenta(AuditFieldsMixin, models.Model):
    cuenta_id   = models.BigAutoField(primary_key=True)
    nro_cuenta  = models.BigIntegerField(unique=True)
    proveedor   = models.ForeignKey(Proveedor, models.DO_NOTHING, db_column="proveedor_id", blank=True, null=True)
    activo       = models.BooleanField(default=True)

    class Meta:
        db_table = 'cuentas'
        verbose_name = 'Cuenta'
        verbose_name_plural = 'Cuentas'

    def __str__(self):
        return f"Cuenta {self.nro_cuenta}"

class CuentasTigoSims(AuditFieldsMixin, models.Model):
    sim    = models.OneToOneField('Sims', models.DO_NOTHING, db_column='sim_id', primary_key=True)
    cuenta = models.ForeignKey('Cuenta', models.DO_NOTHING, db_column='cuenta_id')

    class Meta:
        db_table = 'cuentas_tigosims'
        verbose_name = 'Cuenta ↔ SIM'
        verbose_name_plural = 'Cuentas ↔ SIMs'

    def __str__(self):
        return f"{self.cuenta} ↔ {self.sim}"

class DispositivoTecnica(models.Model):
    id_disp = models.BigAutoField(primary_key=True)
    nombre = models.TextField(blank=True, null=True)
    codigo_barra = models.TextField(blank=True, null=True)
    estado = models.TextField(blank=True, null=True)
    activo = models.BooleanField(default=True)
    created_at = models.DateField(blank=True, null=True)
    region = models.ForeignKey(Regiones, models.DO_NOTHING, db_column="region_id", blank=True, null=True)
    
    class Meta:
        db_table = 'dispositivos_tecnica'
    
    def __str__(self):
        return f" {self.nombre} "

class MochilasUm(DispositivoTecnica):
    tipo_sim = models.TextField(blank=True, null=True)
    
    class Meta:
        db_table = 'mochilas_um'
    
    def __str__(self):
        return f"{self.nombre}-{self.region}"

class Roumod(DispositivoTecnica):
    nro_serie = models.TextField(blank=True, null=True)
    marca = models.TextField(blank=True, null=True)

    class Meta:
        db_table = 'roumod'
    
    def __str__(self):
        return f"{self.nombre} ({self.marca}-{self.region})"

class Camaras(DispositivoTecnica):
    nro_serie = models.TextField(blank=True, null=True)
    marca = models.TextField(blank=True, null=True)
    tipo_sim = models.TextField(blank=True, null=True)
    
    class Meta:
        db_table = 'camaras'
    
    def __str__(self):
        return f"{self.nombre} ({self.marca}-{self.region})"

class CelularesR(DispositivoTecnica):
    tipo_sim = models.TextField(blank=True, null=True)
    marca = models.TextField(blank=True, null=True)
    
    class Meta:
        db_table = 'celulares_r'
    
    def __str__(self):
        return f" {self.marca} {self.nombre} ({self.region})"


class SubUbicacion(models.Model):
    """Sub-ubicación dentro de un dispositivo (ej. MODEM 1..N de una mochila)."""
    id_sububicacion = models.BigAutoField(primary_key=True)
    dispositivo = models.ForeignKey(
        DispositivoTecnica, on_delete=models.CASCADE,
        db_column="id_disp", related_name="sububicaciones",
        verbose_name="Dispositivo",
    )
    nombre = models.TextField(verbose_name="Sub-ubicación")
    activo = models.BooleanField(default=True)

    class Meta:
        db_table = "sububicaciones"
        verbose_name = "Sub-ubicación"
        verbose_name_plural = "Sub-ubicaciones"
        ordering = ("nombre",)

    # accesor del subtipo (MTI) -> campo FK en Sims
    SUBTIPO_A_SIM_FK = {
        "mochilasum": "id_moch",
        "camaras": "id_cam",
        "celularesr": "id_cel",
        "roumod": "id_roumod",
    }

    def __str__(self):
        return self.nombre

    def resolver_dispositivo_sim(self):
        """Devuelve (nombre_campo_fk_en_Sims, instancia_subtipo) del dispositivo."""
        for accesor, fk in self.SUBTIPO_A_SIM_FK.items():
            try:
                return fk, getattr(self.dispositivo, accesor)
            except ObjectDoesNotExist:
                continue
        return None, None


class TelegramRecipient(models.Model):
    nombre = models.CharField(
        max_length=100, 
        help_text="Nombre de la persona o grupo (ej. Soporte Técnico, Juan)"
    )
    chat_id = models.CharField(
        max_length=50, 
        help_text="ID del chat de Telegram (usa el signo - si es un grupo)"
    )
    activo = models.BooleanField(
        default=True, 
        help_text="Desmarca esta opción para pausar las alertas a este usuario"
    )

    class Meta:
        verbose_name = "Destinatario de Telegram"
        verbose_name_plural = "Destinatarios de Telegram"

    def __str__(self):
        estado = "✅" if self.activo else "❌"
        return f"{estado} {self.nombre} ({self.chat_id})"
class Sims(AuditFieldsMixin, models.Model):
    id_sims = models.BigAutoField(primary_key=True)
    instancia = models.TextField(unique=True, blank=True, null=True)
    plan = models.TextField(blank=True, null=True)
    sim_codigo=models.TextField(blank=True, null=True)
    proveedor = models.ForeignKey(Proveedor, models.DO_NOTHING, db_column="proveedor_id", blank=True, null=True)
    region = models.ForeignKey(Regiones, models.DO_NOTHING, db_column="region_id", blank=True, null=True)
    activo = models.BooleanField(default=True)

    id_moch = models.ForeignKey('MochilasUm', models.DO_NOTHING, db_column='id_moch', blank=True, null=True, related_name='sims_mochila')
    id_cam  = models.ForeignKey('Camaras', models.DO_NOTHING, db_column='id_cam', blank=True, null=True, related_name='sims_camara')
    id_cel  = models.ForeignKey('CelularesR', models.DO_NOTHING, db_column='id_cel', blank=True, null=True, related_name='sims_celular')
    id_roumod  = models.ForeignKey('Roumod', models.DO_NOTHING, db_column='id_roumod', blank=True, null=True, related_name='sims_roumod')

    # Sub-ubicación (modem) dentro del dispositivo en la que está esta línea.
    sububicacion = models.ForeignKey(
        'SubUbicacion', models.SET_NULL, db_column='id_sububicacion',
        blank=True, null=True, related_name='sims',
        verbose_name='Sub-ubicación (modem)',
    )

    class Meta:
        permissions = [
            ("run_entel", "Puede ejecutar scraper ENTEL"),
            ("run_tigo",  "Puede ejecutar scraper TIGO"),
        ]
        db_table = "sims"
        verbose_name = "SIM"
        verbose_name_plural = "SIMs"

    def __str__(self):
        return self.instancia or f"SIM {self.id_sims}"
    
    def get_id_disp(self):
        if self.id_moch:
            return self.id_moch.nombre
        elif self.id_cam:
            return f"{self.id_cam.nombre} {self.id_cam.marca}"
        elif self.id_cel:
            return f"{self.id_cel.nombre} {self.id_cel.marca}"
        elif self.id_roumod:
            return f"{self.id_roumod.nombre} {self.id_roumod.marca}"
        else:
            return "No asignado"
    
    def clean(self):
        if (self.id_moch and self.id_cam) or (self.id_moch and self.id_cel) or \
           (self.id_cam and self.id_cel) or (self.id_roumod and self.id_cam) or \
           (self.id_roumod and self.id_cel) or (self.id_roumod and self.id_moch):
            from django.core.exceptions import ValidationError
            raise ValidationError("Un SIM solo puede estar asociado con un único dispositivo.")

class MemoriasRam(AuditFieldsMixin, models.Model):
    id_ram = models.BigAutoField(primary_key=True)
    marca = models.TextField(blank=True, null=True)
    frecuencia = models.TextField(blank=True, null=True)
    tipo = models.TextField(blank=True, null=True)
    capacidad = models.TextField(blank=True, null=True)
    serie = models.TextField(blank=True, null=True)
    estado = models.TextField(blank=True, null=True)
    comprado_en = models.DateField(blank=True, null=True)
    region = models.ForeignKey('Regiones', models.DO_NOTHING, blank=True, null=True)

    class Meta:
        db_table = 'memorias_ram'
    
    def __str__(self):
        return f" {self.marca} {self.capacidad} ({self.estado}) ({self.region})"

class MemoriasRom(AuditFieldsMixin, models.Model):
    id_rom = models.BigAutoField(primary_key=True)
    marca = models.TextField(blank=True, null=True)
    capacidad = models.TextField(blank=True, null=True)
    tipo = models.TextField(blank=True, null=True)
    serie = models.TextField(blank=True, null=True)
    estado = models.TextField(blank=True, null=True)
    comprado_en = models.DateField(blank=True, null=True)
    region = models.ForeignKey('Regiones', models.DO_NOTHING, blank=True, null=True)

    class Meta:
        db_table = 'memorias_rom'
    
    def __str__(self):
        return f" {self.marca} {self.tipo} {self.capacidad} ({self.estado}) ({self.region})"

class Monitores(AuditFieldsMixin, models.Model):
    id_monitor = models.BigAutoField(primary_key=True)
    marca = models.TextField(blank=True, null=True)
    modelo = models.TextField(blank=True, null=True)
    serie = models.TextField(blank=True, null=True)
    estado = models.TextField(blank=True, null=True)
    comprado_en = models.DateField(blank=True, null=True)
    region = models.ForeignKey('Regiones', models.DO_NOTHING, blank=True, null=True)

    class Meta:
        db_table = 'monitores'
    
    def __str__(self):
        return f" {self.marca} {self.modelo} ({self.estado}) ({self.region})"

class Motherboards(AuditFieldsMixin, models.Model):
    id_motherboard = models.BigAutoField(primary_key=True)
    nombre = models.TextField(blank=True, null=True)
    marca = models.TextField(blank=True, null=True)
    serie = models.TextField(blank=True, null=True)
    estado = models.TextField(blank=True, null=True)
    comprado_en = models.DateField(blank=True, null=True)
    region = models.ForeignKey('Regiones', models.DO_NOTHING, blank=True, null=True)

    class Meta:
        db_table = 'motherboards'
    
    def __str__(self):
        return f" {self.marca} {self.nombre} ({self.estado}) ({self.region})"

class Mouses(AuditFieldsMixin, models.Model):
    id_mouse = models.BigAutoField(primary_key=True)
    marca = models.TextField(blank=True, null=True)
    modelo = models.TextField(blank=True, null=True)
    serie = models.TextField(blank=True, null=True)
    estado = models.TextField(blank=True, null=True)
    comprado_en = models.DateField(blank=True, null=True)
    region = models.ForeignKey('Regiones', models.DO_NOTHING, blank=True, null=True)

    class Meta:
        db_table = 'mouses'
    
    def __str__(self):
        return f" {self.marca} {self.modelo} ({self.estado}) ({self.region})"

class Parlantes(AuditFieldsMixin, models.Model):
    id_parlante = models.BigAutoField(primary_key=True)
    marca = models.TextField(blank=True, null=True)
    modelo = models.TextField(blank=True, null=True)
    serie = models.TextField(blank=True, null=True)
    estado = models.TextField(blank=True, null=True)
    comprado_en = models.DateField(blank=True, null=True)
    region = models.ForeignKey('Regiones', models.DO_NOTHING, blank=True, null=True)

    class Meta:
        db_table = 'parlantes'
    
    def __str__(self):
        return f" {self.marca} {self.modelo} ({self.estado}) ({self.region})"

class Responsables(AuditFieldsMixin, models.Model):
    id_responsable = models.BigAutoField(primary_key=True)
    nombre = models.TextField(
        blank=True,
        null=True,
        verbose_name='Nombre completo',
        help_text='Nombre y apellidos en un solo campo.',
    )
    region = models.ForeignKey(Regiones, models.DO_NOTHING, blank=True, null=True)
    cedula = models.CharField(max_length=20, blank=True, null=True)
    cargo = models.TextField(blank=True, null=True)
    area = models.TextField(blank=True, null=True)

    class Meta:
        db_table = 'responsables'
        unique_together = [['nombre', 'region']]

    def __str__(self):
        # Solo nombre y cargo (sin CI ni área), por preferencia de uso.
        base = (self.nombre or '').strip() or '—'
        cargo = (self.cargo or '').strip()
        if cargo:
            return f'{base} · {cargo}'
        return base

class TarjetaVideo(AuditFieldsMixin, models.Model):
    id_tvideo = models.BigAutoField(primary_key=True)
    marca = models.TextField(blank=True, null=True)
    modelo = models.TextField(blank=True, null=True)
    vram = models.TextField(blank=True, null=True)
    serie = models.TextField(blank=True, null=True)
    estado = models.TextField(blank=True, null=True)
    comprado_en = models.DateField(blank=True, null=True)
    region = models.ForeignKey(Regiones, models.DO_NOTHING, blank=True, null=True)

    class Meta:
        db_table = 'tarjetas_videos'
    
    def __str__(self):
        return f" {self.marca} {self.modelo} {self.vram} ({self.estado}) ({self.region})"

class PC(TimeStampedSoftDelete):
    class Meta:
        db_table = 'pcs'
        constraints = [
            models.UniqueConstraint(
                fields=['codigo_qr'],
                condition=Q(is_deleted=False),
                name='pcs_codigo_qr_unq_partial'
            ),
        ]
        indexes = [
            GinIndex(fields=['rams'], name='pcs_rams_gin'),
            GinIndex(fields=['rom'], name='pcs_rom_gin'),
            GinIndex(fields=['software_dedicado'], name='pcs_soft_gin'),
        ]

    id_pc = models.BigAutoField(primary_key=True)
    nombre = models.TextField()
    procesador = models.TextField(blank=True, null=True)
    rams = models.JSONField(blank=True, null=True)
    rom = models.JSONField(blank=True, null=True)
    so = models.TextField(blank=True, null=True)
    software_dedicado = models.JSONField(blank=True, null=True)
    gpu = models.ForeignKey(TarjetaVideo, on_delete=models.SET_NULL, null=True, db_column='gpu_id', related_name='pcs')
    area = models.ForeignKey(Area, on_delete=models.SET_NULL, null=True, db_column='area_id', related_name='pcs')
    tipo = models.TextField(blank=True, null=True)
    responsable = models.ForeignKey(Responsables, on_delete=models.SET_NULL, null=True, db_column='responsable_id', related_name='pcs')
    descripcion = models.TextField(blank=True, null=True)
    estado = models.TextField(blank=True, null=True)
    categoria = models.TextField(blank=True, null=True)
    renovacion = models.TextField(blank=True, null=True)
    antivirus = models.BooleanField(default=False)
    disponibilidad = models.BooleanField(default=True)
    foto = models.BinaryField(blank=True, null=True)
    imagen = models.ImageField(upload_to='inventario/equipos/', blank=True, null=True, verbose_name='Foto')
    comprado_en = models.DateField(blank=True, null=True)
    codigo_qr = models.TextField(blank=True, null=True)
    region = models.ForeignKey(Regiones, on_delete=models.SET_NULL, null=True, db_column='region_id', related_name='pcs')
    ubicacion = models.ForeignKey('inventario.UbicacionSistemas', on_delete=models.SET_NULL, null=True, blank=True, db_column='ubicacion_id', related_name='pcs', verbose_name='Ubicación')

    def __str__(self):
        return self.nombre

class Procesadores(AuditFieldsMixin, models.Model):
    id_cpu = models.BigAutoField(primary_key=True)
    nombre = models.TextField(blank=True, null=True)
    marca = models.TextField(blank=True, null=True)
    estado = models.TextField(blank=True, null=True)
    comprado_en = models.DateField(blank=True, null=True)
    region = models.ForeignKey('Regiones', models.DO_NOTHING, blank=True, null=True)

    class Meta:
        db_table = 'procesadores'
    
    def __str__(self):
        return f" {self.marca} {self.nombre} ({self.estado}) ({self.region})"

class Accesorio(TimeStampedSoftDelete):
    class Meta:
        db_table = 'accesorio'
        constraints = [
            models.UniqueConstraint(
                fields=['codigo_qr'],
                condition=Q(is_deleted=False),
                name='accesorio_codigo_qr_unq_partial'
            ),
        ]

    id = models.BigAutoField(primary_key=True)
    tipo = models.TextField(blank=True, null=True)
    marca = models.TextField(blank=True, null=True)
    modelo = models.TextField(blank=True, null=True)
    serie = models.TextField(blank=True, null=True)
    estado = models.TextField(blank=True, null=True)
    disponible = models.BooleanField(default=True)
    comprado_en = models.DateField(blank=True, null=True)
    region = models.ForeignKey(Regiones, on_delete=models.SET_NULL, null=True, db_column='region_id', related_name='accesorios')
    area = models.ForeignKey(Area, on_delete=models.SET_NULL, null=True, db_column='area_id', related_name='accesorios')
    responsable = models.ForeignKey(Responsables, on_delete=models.SET_NULL, null=True, db_column='responsable_id', related_name='accesorios')
    pc = models.ForeignKey(PC, on_delete=models.SET_NULL, null=True, db_column='pc_id', related_name='accesorios')
    ubicacion = models.ForeignKey('inventario.UbicacionSistemas', on_delete=models.SET_NULL, null=True, blank=True, db_column='ubicacion_id', related_name='accesorios', verbose_name='Ubicación')
    foto = models.BinaryField(blank=True, null=True)
    codigo_qr = models.TextField(blank=True, null=True)
    descripcion = models.TextField(blank=True, null=True)

    def __str__(self):
        return f"{self.tipo or 'Accesorio'} - {self.marca or ''} {self.modelo or ''}".strip()

class Tablet(TimeStampedSoftDelete):
    class Meta:
        db_table = 'tablets'
        constraints = [
            models.UniqueConstraint(
                fields=['codigo_qr'],
                condition=Q(is_deleted=False),
                name='tablets_codigo_qr_unq_partial'
            ),
        ]

    id_tablet = models.BigAutoField(primary_key=True)
    nombre = models.TextField(blank=True, null=True)
    marca = models.TextField(blank=True, null=True)
    modelo = models.TextField(blank=True, null=True)
    serie = models.TextField(blank=True, null=True)
    capacidad = models.TextField(blank=True, null=True)
    ram = models.TextField(blank=True, null=True)
    descripcion = models.TextField(blank=True, null=True)
    region = models.ForeignKey(Regiones, on_delete=models.SET_NULL, null=True, db_column='region_id', related_name='tablets')
    responsable = models.ForeignKey(Responsables, on_delete=models.SET_NULL, null=True, db_column='responsable_id', related_name='tablets')
    area = models.ForeignKey(Area, on_delete=models.SET_NULL, null=True, db_column='area_id', related_name='tablets')
    estado = models.TextField(blank=True, null=True)
    comprado_en = models.DateField(blank=True, null=True)
    disponibilidad = models.BooleanField(default=True)
    foto = models.BinaryField(blank=True, null=True)
    codigo_qr = models.TextField(blank=True, null=True)

    def __str__(self):
        return f"{self.nombre or 'Tablet'} {self.marca or ''} {self.modelo or ''}".strip()

class Switch(TimeStampedSoftDelete):
    class Meta:
        db_table = 'switches'
        constraints = [
            models.UniqueConstraint(
                fields=['codigo_qr'],
                condition=Q(is_deleted=False),
                name='switches_codigo_qr_unq_partial'
            ),
        ]

    id_switch = models.BigAutoField(primary_key=True)
    nombre = models.TextField(blank=True, null=True, verbose_name='Nombre / hostname')
    marca = models.TextField(blank=True, null=True)
    modelo = models.TextField(blank=True, null=True)
    serie = models.TextField(blank=True, null=True)
    ip_gestion = models.GenericIPAddressField(blank=True, null=True, protocol='both', verbose_name='IP de gestión')
    puertos = models.IntegerField(blank=True, null=True)
    estado = models.TextField(blank=True, null=True)
    disponibilidad = models.BooleanField(default=True)
    descripcion = models.TextField(blank=True, null=True)
    comprado_en = models.DateField(blank=True, null=True)
    foto = models.BinaryField(blank=True, null=True)
    codigo_qr = models.TextField(blank=True, null=True)
    region = models.ForeignKey(Regiones, on_delete=models.SET_NULL, null=True, db_column='region_id', related_name='switches')
    responsable = models.ForeignKey(Responsables, on_delete=models.SET_NULL, null=True, db_column='responsable_id', related_name='switches')
    area = models.ForeignKey(Area, on_delete=models.SET_NULL, null=True, db_column='area_id', related_name='switches')
    ubicacion = models.ForeignKey('inventario.UbicacionSistemas', on_delete=models.SET_NULL, null=True, blank=True, db_column='ubicacion_id', related_name='switches', verbose_name='Ubicación')

    def __str__(self):
        return f"Switch {self.nombre or ''} {self.marca or ''} {self.modelo or ''}".strip()

class Router(TimeStampedSoftDelete):
    class Meta:
        db_table = 'routers'
        constraints = [
            models.UniqueConstraint(
                fields=['codigo_qr'],
                condition=Q(is_deleted=False),
                name='routers_codigo_qr_unq_partial'
            ),
        ]

    id_router = models.BigAutoField(primary_key=True)
    nombre = models.TextField(blank=True, null=True, verbose_name='Nombre / hostname')
    marca = models.TextField(blank=True, null=True)
    modelo = models.TextField(blank=True, null=True)
    serie = models.TextField(blank=True, null=True)
    ip_gestion = models.GenericIPAddressField(blank=True, null=True, protocol='both', verbose_name='IP de gestión')
    wifi = models.BooleanField(default=False, verbose_name='WiFi')
    ssid = models.CharField(max_length=50, blank=True, null=True, verbose_name='SSID')
    usr_adm = models.CharField(max_length=100, blank=True, null=True, verbose_name='Usuario admin')
    psw_adm = models.CharField(max_length=100, blank=True, null=True, verbose_name='Contraseña admin')
    pass_wifi = models.CharField(max_length=100, blank=True, null=True, verbose_name='Contraseña WiFi')
    puertos_ether = models.IntegerField(blank=True, null=True)
    puertos_wan = models.IntegerField(blank=True, null=True)
    antenas = models.IntegerField(blank=True, null=True)
    estado = models.TextField(blank=True, null=True)
    disponibilidad = models.BooleanField(default=True)
    descripcion = models.TextField(blank=True, null=True)
    comprado_en = models.DateField(blank=True, null=True)
    foto = models.BinaryField(blank=True, null=True)
    codigo_qr = models.TextField(blank=True, null=True)
    area = models.ForeignKey(Area, on_delete=models.SET_NULL, null=True, db_column='area_id', related_name='routers')
    region = models.ForeignKey(Regiones, on_delete=models.SET_NULL, null=True, db_column='region_id', related_name='routers')
    responsable = models.ForeignKey(Responsables, on_delete=models.SET_NULL, null=True, db_column='responsable_id', related_name='routers')
    red = models.ForeignKey('redes.Red', on_delete=models.SET_NULL, null=True, blank=True, db_column='red_id', related_name='routers', verbose_name='Red LAN principal')
    isp = models.OneToOneField('redes.Isp', on_delete=models.SET_NULL, null=True, blank=True, db_column='isp_id', related_name='router', verbose_name='ISP (1 a 1)')
    ubicacion = models.ForeignKey('inventario.UbicacionSistemas', on_delete=models.SET_NULL, null=True, blank=True, db_column='ubicacion_id', related_name='routers', verbose_name='Ubicación')

    def __str__(self):
        return f"Router {self.nombre or ''} {self.marca or ''} {self.modelo or ''}".strip()

class LectorLTO(TimeStampedSoftDelete):
    class Meta:
        db_table = 'lector_lto'
        constraints = [
            models.UniqueConstraint(
                fields=['codigo_qr'],
                condition=Q(is_deleted=False),
                name='lector_lto_codigo_qr_unq_partial'
            ),
        ]

    id = models.BigAutoField(primary_key=True)
    marca = models.TextField(blank=True, null=True)
    modelo = models.TextField(blank=True, null=True)
    serie = models.TextField(blank=True, null=True)
    capacidad = models.TextField(blank=True, null=True)
    velocidad = models.TextField(blank=True, null=True)
    area = models.ForeignKey(Area, on_delete=models.SET_NULL, null=True, db_column='area_id', related_name='lectores_lto')
    responsable = models.ForeignKey(Responsables, on_delete=models.SET_NULL, null=True, db_column='responsable_id', related_name='lectores_lto')
    region = models.ForeignKey(Regiones, on_delete=models.SET_NULL, null=True, db_column='region_id', related_name='lectores_lto')
    codigo_qr = models.TextField(blank=True, null=True)
    foto = models.BinaryField(blank=True, null=True)
    comprado_en = models.DateField(blank=True, null=True)

    def __str__(self):
        return f"LTO {self.marca or ''} {self.modelo or ''}".strip()

class EnDeCoder(TimeStampedSoftDelete):
    class Meta:
        db_table = 'en_de_coder'
        constraints = [
            models.UniqueConstraint(
                fields=['codigo_qr'],
                condition=Q(is_deleted=False),
                name='en_de_coder_codigo_qr_unq_partial'
            ),
        ]

    id = models.BigAutoField(primary_key=True)
    nombre = models.TextField(blank=True, null=True)
    marca = models.TextField(blank=True, null=True)
    modelo = models.TextField(blank=True, null=True)
    serie = models.TextField(blank=True, null=True)
    descripcion = models.TextField(blank=True, null=True)
    disponibilidad = models.BooleanField(default=True)
    codigo_qr = models.TextField(blank=True, null=True)
    foto = models.BinaryField(blank=True, null=True)
    comprado_en = models.DateField(blank=True, null=True)
    area = models.ForeignKey(Area, on_delete=models.SET_NULL, null=True, db_column='area_id', related_name='en_de_coders')
    region = models.ForeignKey(Regiones, on_delete=models.SET_NULL, null=True, db_column='region_id', related_name='en_de_coders')
    responsable = models.ForeignKey(Responsables, on_delete=models.SET_NULL, null=True, db_column='responsable_id', related_name='en_de_coders')

    def __str__(self):
        base = self.nombre or f"{self.marca or ''} {self.modelo or ''}".strip()
        return f"Encoder/Decoder {base}".strip()

class Impresora(TimeStampedSoftDelete):

    TIPO_CHOICES = [
        ("Toner", "Toner"),
        ("Tinta", "Tinta"),
    ]

    class Meta:
        db_table = 'impresoras'
        constraints = [
            models.UniqueConstraint(
                fields=['codigo_qr'],
                condition=Q(is_deleted=False),
                name='impresoras_codigo_qr_unq_partial'
            ),
        ]

    id = models.BigAutoField(primary_key=True)
    nombre = models.TextField(blank=True, null=True, verbose_name="Nombre")
    marca = models.TextField(blank=True, null=True, verbose_name="Marca")
    modelo = models.TextField(blank=True, null=True, verbose_name="Modelo")
    serie = models.TextField(blank=True, null=True, verbose_name="N° de Serie")
    tipo = models.TextField(
        choices=TIPO_CHOICES,
        blank=True, null=True,
        verbose_name="Tipo (Toner/Tinta)"
    )
    ip = models.GenericIPAddressField(
        blank=True, null=True,
        protocol="both",
        verbose_name="Dirección IP"
    )
    estado = models.TextField(blank=True, null=True, verbose_name="Estado")
    observacion = models.TextField(blank=True, null=True, verbose_name="Observación")
    disponibilidad = models.BooleanField(default=True, verbose_name="Disponible")
    descripcion = models.TextField(blank=True, null=True, verbose_name="Descripción general")
    # --- Asignación general (existente) ---
    area = models.ForeignKey(Area, on_delete=models.SET_NULL, null=True, blank=True, db_column='area_id', related_name='impresoras', verbose_name="Área (general)")
    region = models.ForeignKey(Regiones, on_delete=models.SET_NULL, null=True, blank=True, db_column='region_id', related_name='impresoras', verbose_name="Región")
    responsable = models.ForeignKey(Responsables, on_delete=models.SET_NULL, null=True, blank=True, db_column='responsable_id', related_name='impresoras', verbose_name="Responsable")
    # --- Nuevos: proveedor y área de impresoras ---
    proveedor_imp = models.ForeignKey(
        'impresoras.ProveedorImp',
        on_delete=models.SET_NULL,
        null=True, blank=True,
        db_column='proveedor_imp_id',
        related_name='impresoras',
        verbose_name="Proveedor (toners/impresoras)"
    )
    toneres_compatibles = models.ManyToManyField(
        'impresoras.TonerTinta',
        blank=True,
        verbose_name="Toneres/Tintas Compatibles",
        related_name="impresoras_compatibles"
    )
    # --- Inventario ---
    ubicacion = models.ForeignKey('inventario.UbicacionSistemas', on_delete=models.SET_NULL, null=True, blank=True, db_column='ubicacion_id', related_name='impresoras', verbose_name='Ubicación')
    foto = models.BinaryField(blank=True, null=True)
    comprado_en = models.DateField(blank=True, null=True, verbose_name="Fecha de compra")
    codigo_qr = models.TextField(blank=True, null=True, verbose_name="Código QR")

    def __str__(self):
        base = self.nombre or f"{self.marca or ''} {self.modelo or ''}".strip()
        return f"Impresora {base}".strip()









class ConsumoStarlink(AuditFieldsMixin, models.Model):
    id = models.BigAutoField(primary_key=True)
    fecha = models.DateField()
    hora = models.TimeField()
    consumo_acumulado = models.FloatField(help_text="Consumo total del ciclo (GB)")
    consumo_diario = models.FloatField(help_text="Consumo de las últimas 24h (GB)", default=0.0)
    limite = models.FloatField(default=480.0, help_text="Límite mensual (GB)")
    
    class Meta:
        db_table = "consumo_starlink"
        verbose_name = "Consumo Starlink"
        verbose_name_plural = "Consumos Starlink"
