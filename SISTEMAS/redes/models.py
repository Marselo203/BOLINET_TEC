# redes/models.py
"""
Submódulo Redes (Sistemas).

Modela el servicio de Internet (ISP / IPs públicas), las subredes LAN, las VLANs
sobre los switches existentes (core.Switch) y las IPs de cualquier dispositivo
(PC, Impresora, Router, Switch) mediante una relación polimórfica.
"""
from django.db import models
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType

from core.models import TimeStampedSoftDelete

# content_type permitidos para IPs polimórficas.
DISPOSITIVO_LIMIT = models.Q(app_label="core", model="pc") | \
    models.Q(app_label="core", model="impresora") | \
    models.Q(app_label="core", model="router") | \
    models.Q(app_label="core", model="switch")


class Isp(TimeStampedSoftDelete, models.Model):
    """Proveedor de servicio de Internet con alcance regional."""
    id_isp = models.AutoField(primary_key=True)
    nombre = models.CharField(max_length=100, verbose_name="Nombre del servicio")
    codigo = models.CharField(max_length=50, blank=True, null=True, verbose_name="Código interno")
    velocidad = models.CharField(
        max_length=50, blank=True, null=True, verbose_name="Velocidad", help_text="Ej: '100 Mbps'"
    )
    descripcion = models.TextField(blank=True, null=True, verbose_name="Descripción")
    proveedor = models.CharField(max_length=100, blank=True, null=True, verbose_name="Proveedor")
    ip_servicio_notacion = models.CharField(
        max_length=45, blank=True, null=True,
        verbose_name="IP del enlace (CIDR)", help_text="Ej: '200.1.1.10/30'",
    )
    es_publica = models.BooleanField(
        default=False, verbose_name="IP de servicio pública"
    )
    region = models.ForeignKey(
        "core.Regiones",
        on_delete=models.SET_NULL,
        null=True, blank=True,
        db_column="region_id",
        related_name="isps",
        verbose_name="Región a la que sirve",
    )

    class Meta:
        db_table = "isps"
        verbose_name = "ISP"
        verbose_name_plural = "ISPs"
        ordering = ("nombre",)

    def __str__(self):
        return self.nombre


class IpPublica(TimeStampedSoftDelete, models.Model):
    """IP pública asociada a un ISP."""
    id_ip_publica = models.AutoField(primary_key=True)
    direccion_ip = models.CharField(max_length=45, verbose_name="Dirección IP")
    isp = models.ForeignKey(
        Isp,
        on_delete=models.CASCADE,
        db_column="isp_id",
        related_name="ips_publicas",
        verbose_name="ISP",
    )
    descripcion_asignacion = models.TextField(
        blank=True, null=True, verbose_name="Descripción de asignación"
    )

    class Meta:
        db_table = "ips_publicas"
        verbose_name = "IP pública"
        verbose_name_plural = "IPs públicas"
        ordering = ("direccion_ip",)

    def __str__(self):
        return f"{self.direccion_ip} ({self.isp})"


class Red(TimeStampedSoftDelete, models.Model):
    """Subred LAN (notación CIDR)."""
    id_red = models.AutoField(primary_key=True)
    nombre = models.CharField(max_length=100, verbose_name="Nombre")
    ip_subred = models.CharField(
        max_length=45, blank=True, null=True,
        verbose_name="Subred (CIDR)", help_text="Ej: '192.168.1.0/24'",
    )
    isp = models.ForeignKey(
        Isp,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        db_column="isp_id",
        related_name="redes",
        verbose_name="ISP",
    )
    dhcp = models.BooleanField(default=False, verbose_name="DHCP activo")
    descripcion = models.TextField(blank=True, null=True, verbose_name="Descripción")

    class Meta:
        db_table = "redes_lan"
        verbose_name = "Red (LAN)"
        verbose_name_plural = "Redes (LAN)"
        ordering = ("nombre",)

    def __str__(self):
        return f"{self.nombre} ({self.ip_subred})" if self.ip_subred else self.nombre


class Vlan(TimeStampedSoftDelete, models.Model):
    """VLAN definida sobre un switch."""
    id_vlan = models.AutoField(primary_key=True)
    switch = models.ForeignKey(
        "core.Switch",
        on_delete=models.CASCADE,
        db_column="switch_id",
        related_name="vlans",
        verbose_name="Switch",
    )
    numero_vlan = models.IntegerField(verbose_name="N° de VLAN")
    nombre = models.CharField(max_length=100, blank=True, null=True, verbose_name="Nombre")
    red = models.ForeignKey(
        Red,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        db_column="red_id",
        related_name="vlans",
        verbose_name="Red asociada",
    )
    isp = models.ForeignKey(
        Isp,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        db_column="isp_id",
        related_name="vlans",
        verbose_name="ISP (salida WAN directa)",
    )
    descripcion = models.TextField(blank=True, null=True, verbose_name="Descripción")

    class Meta:
        db_table = "vlans"
        verbose_name = "VLAN"
        verbose_name_plural = "VLANs"
        ordering = ("switch", "numero_vlan")
        unique_together = [["switch", "numero_vlan"]]

    def __str__(self):
        etiqueta = self.nombre or f"VLAN {self.numero_vlan}"
        return f"{etiqueta} @ {self.switch}"


class IpDispositivo(TimeStampedSoftDelete, models.Model):
    """
    IP de un dispositivo cualquiera (PC, Impresora, Router, Switch) dentro de una red.
    Relación polimórfica vía content types.
    """
    id_ip = models.AutoField(primary_key=True)
    direccion_ip = models.CharField(
        max_length=45, verbose_name="Dirección IP", help_text="Ej: '192.168.1.10/24'"
    )
    red = models.ForeignKey(
        Red,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        db_column="red_id",
        related_name="ips_dispositivo",
        verbose_name="Red",
    )
    es_publica = models.BooleanField(default=False, verbose_name="¿IP pública?")

    content_type = models.ForeignKey(
        ContentType,
        on_delete=models.CASCADE,
        limit_choices_to=DISPOSITIVO_LIMIT,
        verbose_name="Tipo de dispositivo",
    )
    object_id = models.PositiveBigIntegerField(verbose_name="ID del dispositivo")
    dispositivo = GenericForeignKey("content_type", "object_id")

    class Meta:
        db_table = "ips_dispositivo"
        verbose_name = "IP de dispositivo"
        verbose_name_plural = "IPs de dispositivos"
        ordering = ("direccion_ip",)
        indexes = [
            models.Index(fields=["content_type", "object_id"]),
        ]

    def __str__(self):
        return f"{self.direccion_ip} → {self.dispositivo}"
