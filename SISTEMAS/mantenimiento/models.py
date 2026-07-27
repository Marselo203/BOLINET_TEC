# mantenimiento/models.py
"""
Submódulo Mantenimientos (Sistemas).

Registro de mantenimientos aplicable a cualquier equipo (PC, Impresora, Router,
Switch) mediante una relación polimórfica vía content types.
"""
from django.conf import settings
from django.db import models
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType

from core.models import TimeStampedSoftDelete

# Equipos sobre los que se puede registrar un mantenimiento.
DISPOSITIVO_LIMIT = models.Q(app_label="core", model="pc") | \
    models.Q(app_label="core", model="impresora") | \
    models.Q(app_label="core", model="router") | \
    models.Q(app_label="core", model="switch")


class Mantenimiento(TimeStampedSoftDelete, models.Model):
    TIPO_CHOICES = [
        ("Preventivo", "Preventivo"),
        ("Correctivo", "Correctivo"),
    ]
    ESTADO_CHOICES = [
        ("Programado", "Programado"),
        ("En progreso", "En progreso"),
        ("Realizado", "Realizado"),
    ]

    id_mantenimiento = models.AutoField(primary_key=True)
    fecha = models.DateField(verbose_name="Fecha del mantenimiento")
    estado = models.CharField(
        max_length=20, choices=ESTADO_CHOICES, default="Realizado",
        verbose_name="Estado",
        help_text="'Programado' para agendar un mantenimiento futuro.",
    )
    tipo = models.CharField(
        max_length=50, choices=TIPO_CHOICES, verbose_name="Tipo"
    )
    descripcion = models.TextField(
        blank=True, null=True, verbose_name="Trabajos realizados"
    )
    materiales = models.TextField(
        blank=True, null=True,
        verbose_name="Equipo, material e insumos utilizados",
    )
    responsable = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        db_column="responsable_id",
        related_name="mantenimientos_sistemas",
        limit_choices_to={"groups__name": "Sistemas"},
        verbose_name="Técnico / responsable",
    )

    content_type = models.ForeignKey(
        ContentType,
        on_delete=models.CASCADE,
        limit_choices_to=DISPOSITIVO_LIMIT,
        verbose_name="Tipo de equipo",
    )
    object_id = models.PositiveBigIntegerField(verbose_name="ID del equipo")
    dispositivo = GenericForeignKey("content_type", "object_id")

    class Meta:
        db_table = "mantenimientos"
        verbose_name = "Mantenimiento"
        verbose_name_plural = "Mantenimientos"
        ordering = ("-fecha", "-created_at")
        indexes = [
            models.Index(fields=["content_type", "object_id"]),
        ]

    def __str__(self):
        return f"[{self.tipo}] {self.dispositivo} — {self.fecha}"
