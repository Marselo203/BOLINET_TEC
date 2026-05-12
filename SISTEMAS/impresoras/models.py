# impresoras/models.py
from django.db import models
from core.models import AuditFieldsMixin, Regiones


class ProveedorImp(AuditFieldsMixin, models.Model):
    """Proveedores de toners, tintas e impresoras."""
    nombre = models.TextField(verbose_name="Nombre del proveedor")
    fecha_primer_contacto = models.DateField(
        blank=True, null=True,
        verbose_name="Fecha de primer contacto"
    )

    class Meta:
        db_table = "imp_proveedores"
        verbose_name = "Proveedor (Impresoras)"
        verbose_name_plural = "Proveedores (Impresoras)"
        ordering = ("nombre",)

    def __str__(self):
        return self.nombre


class TonerTinta(AuditFieldsMixin, models.Model):
    """Stock de toners y tintas de la empresa."""

    CATEGORIA_CHOICES = [
        ("Toner", "Toner"),
        ("Tinta", "Tinta"),
    ]

    codigo = models.TextField(
        verbose_name="Código del producto",
        help_text="Código único del toner/tinta"
    )
    categoria = models.TextField(
        choices=CATEGORIA_CHOICES,
        verbose_name="Categoría"
    )
    nombre_pro = models.TextField(verbose_name="Nombre del producto")
    medida = models.TextField(
        blank=True, null=True,
        verbose_name="Medida / Presentación",
        help_text="Ej: 500ml, 200g, etc."
    )
    cantidad = models.IntegerField(
        default=0,
        verbose_name="Cantidad en stock"
    )
    proveedor = models.ForeignKey(
        ProveedorImp,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        db_column="proveedor_id",
        related_name="toneres_tintas",
        verbose_name="Proveedor"
    )

    class Meta:
        db_table = "imp_toneres_tintas"
        verbose_name = "Toner / Tinta"
        verbose_name_plural = "Toneres / Tintas"
        ordering = ("categoria", "nombre_pro")

    def __str__(self):
        return f"[{self.categoria}] {self.nombre_pro} ({self.codigo})"



class MovimientoToner(AuditFieldsMixin, models.Model):
    """
    Registro de movimientos de stock de toners/tintas.

    SALIDA (Consumo): N_Doc, Cliente/Área, Código, Producto, Comentario, Cantidad
    ENTRADA (Compra): N_Doc, Proveedor,    Código, Producto, Und, Comentario, Cantidad
    """

    TIPO_CHOICES = [
        ("Compra",     "Compra (Entrada)"),
        ("Consumo",    "Consumo (Salida)"),
        ("Ajuste",     "Ajuste"),
        ("Reposicion", "Reposición"),
    ]

    # ── Campos comunes ────────────────────────────────────────────────
    fecha = models.DateField(
        verbose_name="Fecha",
        help_text="Fecha del documento"
    )
    n_doc = models.TextField(
        blank=True, null=True,
        verbose_name="N° Documento",
        help_text="Número de factura, remisión u orden (ej: 177, 541)"
    )
    tipo = models.TextField(
        choices=TIPO_CHOICES,
        verbose_name="Tipo de movimiento"
    )
    toner_tinta = models.ForeignKey(
        TonerTinta,
        on_delete=models.PROTECT,
        db_column="toner_tinta_id",
        related_name="movimientos",
        verbose_name="Toner / Tinta"
    )
    cantidad = models.IntegerField(
        verbose_name="Cantidad",
        help_text="Siempre positivo; el tipo determina si suma o resta al stock."
    )
    unidad = models.TextField(
        blank=True, null=True,
        default="Und",
        verbose_name="Unidad",
        help_text="Ej: Und, Caja, etc."
    )
    comentario = models.TextField(
        blank=True, null=True,
        verbose_name="Comentario",
        help_text="Ej: SOLICITUD POR CORREO, Nro de Factura 541"
    )

    # ── Campos de SALIDA (Consumo) ────────────────────────────────────
    area = models.ForeignKey(
        "core.Area",
        on_delete=models.SET_NULL,
        null=True, blank=True,
        db_column="area_id",
        related_name="movimientos_toner",
        verbose_name="Cliente / Área destino",
        help_text="Área o cliente al que se entrega el insumo"
    )
    impresora = models.ForeignKey(
        "core.Impresora",
        on_delete=models.SET_NULL,
        null=True, blank=True,
        db_column="impresora_id",
        related_name="movimientos_toner",
        verbose_name="Impresora"
    )

    # ── Campos de ENTRADA (Compra) ────────────────────────────────────
    proveedor = models.ForeignKey(
        ProveedorImp,
        on_delete=models.SET_NULL,
        null=True, blank=True,
        db_column="proveedor_id",
        related_name="movimientos",
        verbose_name="Proveedor",
        help_text="Solo para movimientos de tipo Compra"
    )
    precio_unitario = models.DecimalField(
        max_digits=10, decimal_places=2,
        null=True, blank=True,
        verbose_name="Precio unitario (Bs.)",
        help_text="Solo para movimientos de tipo Compra"
    )

    class Meta:
        db_table = "imp_movimientos"
        verbose_name = "Movimiento de Toner/Tinta"
        verbose_name_plural = "Movimientos de Toneres/Tintas"
        ordering = ("-fecha", "-created_at")

    def __str__(self):
        return (
            f"[{self.tipo}] {self.toner_tinta} | "
            f"x{self.cantidad} | {self.fecha}"
        )

    # ── Actualización automática del stock ──────────────────────────
    def _delta(self):
        """Devuelve +cantidad para entradas, -cantidad para salidas."""
        return self.cantidad if self.tipo in ("Compra", "Reposicion") else -self.cantidad

    def save(self, *args, **kwargs):
        is_new = self._state.adding
        if not is_new:
            # Si estamos editando, primero revertimos el efecto anterior
            old = MovimientoToner.objects.get(pk=self.pk)
            TonerTinta.objects.filter(pk=old.toner_tinta_id).update(
                cantidad=models.F("cantidad") - old._delta()
            )
        super().save(*args, **kwargs)
        # Aplicar el nuevo efecto
        TonerTinta.objects.filter(pk=self.toner_tinta_id).update(
            cantidad=models.F("cantidad") + self._delta()
        )

    def delete(self, *args, **kwargs):
        # Revertir el efecto en el stock antes de eliminar
        TonerTinta.objects.filter(pk=self.toner_tinta_id).update(
            cantidad=models.F("cantidad") - self._delta()
        )
        super().delete(*args, **kwargs)

