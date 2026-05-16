"""Campos de formulario reutilizables para modelos de core."""

from django import forms

from core.models import Responsables


class ResponsableModelChoiceField(forms.ModelChoiceField):
    """
    Opciones de select basadas en el nombre completo (un solo campo `nombre`)
    más la región cuando exista; evita depender de apellido u otros campos.
    """

    def label_from_instance(self, obj: Responsables) -> str:
        if obj is None:
            return ''
        name = (obj.nombre or '').strip() or '—'
        region = getattr(obj, 'region', None)
        if region is not None:
            rname = (getattr(region, 'nombre', None) or '').strip()
            if rname:
                return f'{name} ({rname})'
        return name
