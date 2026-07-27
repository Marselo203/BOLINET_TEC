"""Campos de formulario reutilizables para modelos de core."""

from django import forms

from core.models import Responsables


class ResponsableModelChoiceField(forms.ModelChoiceField):
    """
    Opciones de select basadas en el nombre y el cargo del responsable
    (sin CI ni área), para mantener las etiquetas limpias y consistentes.
    """

    def label_from_instance(self, obj: Responsables) -> str:
        if obj is None:
            return ''
        name = (obj.nombre or '').strip() or '—'
        cargo = (getattr(obj, 'cargo', None) or '').strip()
        if cargo:
            return f'{name} · {cargo}'
        return name
