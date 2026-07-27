# inventario/models.py
"""
Submódulo Inventario (Sistemas).

Capa de localización física reutilizable por todo el inventario:
    Region (core.Regiones) → Sucursal → UbicacionSistemas → equipos/componentes.

Reutiliza core.Regiones, core.Area y core.Responsables (no se duplican).
"""
import random
import re

from django.conf import settings
from django.db import models

from core.models import TimeStampedSoftDelete


_CODIGO_COMPLETO = re.compile(r'-\d{4}$')


def generar_codigo_inventario(fuente, *, modelo, campo='codigo', filtros_extra=None, truncar=True):
    """
    Código de inventario único: un prefijo + guion + 4 dígitos aleatorios.
    Ej: ``MEM-4821``.

    `fuente` es el prefijo (lo que escribe el usuario) o, si va vacío, la
    categoría/nombre del ítem. Con `truncar=True` se toman solo las 3 primeras
    letras (derivado); con `truncar=False` se respeta el prefijo escrito.
    """
    base = re.sub(r'[^A-Za-z0-9]', '', (fuente or '')).upper()
    prefijo = (base[:3] if truncar else base) or 'INV'
    filtros_extra = filtros_extra or {}
    for _ in range(60):
        candidato = f"{prefijo}-{random.randint(1000, 9999)}"
        if not modelo.objects.filter(**{campo: candidato}, **filtros_extra).exists():
            return candidato
    # Salida de emergencia (extremadamente improbable): más dígitos.
    return f"{prefijo}-{random.randint(100000, 999999)}"


def resolver_codigo_inventario(actual, derivado, *, modelo, campo='codigo', filtros_extra=None):
    """
    Decide el código final a partir de lo que hay en el campo (`actual`):
    - ya termina en ``-NNNN`` → se respeta tal cual (edición / valor manual);
    - trae letras (prefijo escrito) → se le añaden los 4 números;
    - vacío → se deriva de `derivado` (categoría/nombre).
    """
    actual = (actual or '').strip()
    if actual and _CODIGO_COMPLETO.search(actual):
        return actual
    if actual:
        return generar_codigo_inventario(actual, modelo=modelo, campo=campo,
                                          filtros_extra=filtros_extra, truncar=False)
    return generar_codigo_inventario(derivado, modelo=modelo, campo=campo,
                                     filtros_extra=filtros_extra, truncar=True)


class Sucursal(TimeStampedSoftDelete, models.Model):
    """Sede/oficina de la organización. Pertenece a una región."""
    id_sucursal = models.AutoField(primary_key=True)
    nombre = models.CharField(max_length=100, verbose_name="Nombre")
    direccion = models.CharField(
        max_length=255, blank=True, null=True, verbose_name="Dirección"
    )
    ciudad = models.CharField(max_length=100, blank=True, null=True, verbose_name="Ciudad")
    region = models.ForeignKey(
        "core.Regiones",
        on_delete=models.SET_NULL,
        null=True, blank=True,
        db_column="region_id",
        related_name="sucursales",
        verbose_name="Región",
    )
    activo = models.BooleanField(default=True)

    class Meta:
        db_table = "sucursales"
        verbose_name = "Sucursal"
        verbose_name_plural = "Sucursales"
        ordering = ("nombre",)

    def __str__(self):
        if self.region_id:
            return f"{self.nombre} ({self.region})"
        return self.nombre


class UbicacionSistemas(TimeStampedSoftDelete, models.Model):
    """
    Lugar físico concreto dentro de una sucursal (sala, rack, oficina).
    Los equipos y componentes heredan de aquí su área, responsable y, a
    través de la sucursal, su región.
    """
    id_ubicacion = models.AutoField(primary_key=True)
    nombre = models.CharField(
        max_length=100,
        verbose_name="Nombre",
        help_text="Ej: 'Rack 1 – Sala de Servidores', 'Oficina 302'",
    )
    sucursal = models.ForeignKey(
        Sucursal,
        on_delete=models.CASCADE,
        db_column="sucursal_id",
        related_name="ubicaciones",
        verbose_name="Sucursal",
    )
    area = models.ForeignKey(
        "core.Area",
        on_delete=models.SET_NULL,
        null=True, blank=True,
        db_column="area_id",
        related_name="ubicaciones_sistemas",
        verbose_name="Área",
    )
    responsable = models.ForeignKey(
        "core.Responsables",
        on_delete=models.SET_NULL,
        null=True, blank=True,
        db_column="responsable_id",
        related_name="ubicaciones_sistemas",
        verbose_name="Responsable",
    )

    class Meta:
        db_table = "ubicaciones_sistemas"
        verbose_name = "Ubicación (Sistemas)"
        verbose_name_plural = "Ubicaciones (Sistemas)"
        ordering = ("sucursal__nombre", "nombre")

    @property
    def region(self):
        """Región heredada a través de la sucursal."""
        return self.sucursal.region if self.sucursal_id else None

    def __str__(self):
        if self.sucursal_id:
            return f"{self.nombre} — {self.sucursal.nombre}"
        return self.nombre


class CategoriaComponente(TimeStampedSoftDelete, models.Model):
    """Ej: Procesador, RAM, Disco Duro, Teclado, Mouse, Monitor, Fuente, etc."""
    id_categoria = models.AutoField(primary_key=True)
    nombre = models.CharField(max_length=100, unique=True, verbose_name="Nombre")

    class Meta:
        db_table = "categorias_componente"
        verbose_name = "Categoría de componente"
        verbose_name_plural = "Categorías de componente"
        ordering = ("nombre",)

    def __str__(self):
        return self.nombre


class Componente(TimeStampedSoftDelete, models.Model):
    """
    Pieza interna o periférico. Si está montado en una PC, hereda su ubicación;
    si está en almacén (pc=None) conserva la ubicación de depósito asignada.
    """
    DISPONIBILIDAD_CHOICES = [
        ("En uso", "En uso"),
        ("Stock", "Stock"),
        ("Averiado", "Averiado"),
    ]

    id_componente = models.AutoField(primary_key=True)
    codigo = models.CharField(
        max_length=50, blank=True, null=True, unique=True,
        verbose_name="Código de inventario",
        help_text="Se genera automáticamente al crear el componente.",
    )
    nombre = models.CharField(max_length=100, verbose_name="Nombre")
    descripcion = models.TextField(blank=True, null=True, verbose_name="Descripción")
    nserie = models.CharField(max_length=100, blank=True, null=True, verbose_name="N° de serie")
    modelo = models.CharField(max_length=100, blank=True, null=True, verbose_name="Modelo")
    marca = models.CharField(max_length=100, blank=True, null=True, verbose_name="Marca")
    estado = models.CharField(max_length=50, blank=True, null=True, verbose_name="Estado")
    categoria = models.ForeignKey(
        CategoriaComponente,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        db_column="categoria_id",
        related_name="componentes",
        verbose_name="Categoría",
    )
    ubicacion = models.ForeignKey(
        UbicacionSistemas,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        db_column="ubicacion_id",
        related_name="componentes",
        verbose_name="Ubicación",
        help_text="Se sincroniza con la PC cuando el componente está instalado.",
    )
    disponibilidad = models.CharField(
        max_length=50,
        choices=DISPONIBILIDAD_CHOICES,
        default="Stock",
        verbose_name="Disponibilidad",
    )
    foto = models.CharField(
        max_length=255, blank=True, null=True, verbose_name="Ruta de imagen (legacy)"
    )
    imagen = models.ImageField(
        upload_to='inventario/componentes/', blank=True, null=True,
        verbose_name="Foto", help_text="Opcional.",
    )
    pc = models.ForeignKey(
        "core.PC",
        on_delete=models.SET_NULL,
        null=True, blank=True,
        db_column="pc_id",
        related_name="componentes",
        verbose_name="PC (si está instalado)",
        help_text="Vacío = en almacén. Al asignar una PC, hereda su ubicación.",
    )

    class Meta:
        db_table = "componentes"
        verbose_name = "Componente"
        verbose_name_plural = "Componentes"
        ordering = ("nombre",)

    def save(self, *args, **kwargs):
        # Regla de herencia: un componente instalado toma la ubicación de su PC.
        if self.pc_id and getattr(self.pc, "ubicacion_id", None):
            self.ubicacion_id = self.pc.ubicacion_id
        # Asignado a una PC ⇒ inmediatamente "En uso". Si se retira de la PC
        # y estaba "En uso", vuelve a Stock (Averiado se respeta).
        if self.pc_id:
            self.disponibilidad = "En uso"
        elif self.disponibilidad == "En uso":
            self.disponibilidad = "Stock"
        # Código de inventario: respeta el prefijo escrito y añade 4 números;
        # si va vacío, lo deriva de la categoría/nombre. Solo se asigna una vez.
        derivado = (self.categoria.nombre if self.categoria_id else None) or self.nombre
        self.codigo = resolver_codigo_inventario(self.codigo, derivado, modelo=Componente)
        super().save(*args, **kwargs)

    def __str__(self):
        base = self.nombre or self.codigo or f"Componente {self.pk}"
        return f"{base} ({self.disponibilidad})"


class Movimiento(models.Model):
    """
    Bitácora (append-only) de movimientos y cambios del inventario:
    cambios de ubicación/área/región/responsable de un equipo, e
    instalación/retiro de componentes. No usa soft delete: es auditoría.
    """
    id_movimiento = models.AutoField(primary_key=True)
    equipo = models.ForeignKey(
        "core.PC", on_delete=models.CASCADE,
        null=True, blank=True, db_column="equipo_id",
        related_name="movimientos", verbose_name="Equipo",
    )
    componente = models.ForeignKey(
        Componente, on_delete=models.CASCADE,
        null=True, blank=True, db_column="componente_id",
        related_name="movimientos", verbose_name="Componente",
    )
    campo = models.CharField(max_length=50, verbose_name="Cambio")
    anterior = models.CharField(max_length=255, blank=True, verbose_name="Antes")
    nuevo = models.CharField(max_length=255, blank=True, verbose_name="Después")
    usuario = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL,
        null=True, blank=True, db_column="usuario_id",
        related_name="movimientos_inventario", verbose_name="Usuario",
    )
    fecha = models.DateTimeField(auto_now_add=True, verbose_name="Fecha")

    class Meta:
        db_table = "movimientos_inventario"
        verbose_name = "Movimiento"
        verbose_name_plural = "Movimientos"
        ordering = ("-fecha",)

    def __str__(self):
        objeto = self.equipo or self.componente
        return f"{self.campo}: {objeto} ({self.anterior or '—'} → {self.nuevo or '—'})"


def registrar_movimientos(user, antes, obj, campos, *, equipo=None, componente=None):
    """
    Compara un snapshot previo (`antes`: dict campo→valor) contra `obj` y crea
    un Movimiento por cada campo que cambió. `campos` = [(attr, etiqueta), ...].
    """
    for attr, etiqueta in campos:
        va, vn = antes.get(attr), getattr(obj, attr, None)
        if va != vn:
            Movimiento.objects.create(
                equipo=equipo, componente=componente, campo=etiqueta,
                anterior=str(va) if va else "", nuevo=str(vn) if vn else "",
                usuario=user,
            )
