# sims/forms.py
from django import forms
from django.forms import modelform_factory, inlineformset_factory

from core.models import (
    Sims, MochilasUm, Camaras, CelularesR, Roumod,
    DispositivoTecnica, SubUbicacion,
)

_SELECT = {'class': 'form-select select2'}
_INPUT = {'class': 'form-control'}


class SubUbicacionSelect(forms.Select):
    """Select de sub-ubicaciones que etiqueta cada opción con su dispositivo
    (data-disp = id_disp) para poder filtrarlas en el cliente según el equipo."""

    def __init__(self, *args, disp_map=None, **kwargs):
        self.disp_map = disp_map or {}
        super().__init__(*args, **kwargs)

    def create_option(self, name, value, *args, **kwargs):
        option = super().create_option(name, value, *args, **kwargs)
        disp = self.disp_map.get(str(getattr(value, 'value', value)))
        if disp is not None:
            option['attrs']['data-disp'] = disp
        return option


class SimsForm(forms.ModelForm):
    """Alta/edición de líneas SIM. El flag `activo` decide si el scraper la procesa."""

    class Meta:
        model = Sims
        fields = [
            'instancia', 'sim_codigo', 'plan', 'proveedor', 'region', 'activo',
            'sububicacion', 'id_moch', 'id_cam', 'id_cel', 'id_roumod',
        ]
        widgets = {
            'instancia': forms.TextInput(attrs=_INPUT),
            'sim_codigo': forms.TextInput(attrs=_INPUT),
            'plan': forms.TextInput(attrs=_INPUT),
            'proveedor': forms.Select(attrs=_SELECT),
            'region': forms.Select(attrs=_SELECT),
            'activo': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
            'sububicacion': forms.Select(attrs=_SELECT),
            'id_moch': forms.Select(attrs=_SELECT),
            'id_cam': forms.Select(attrs=_SELECT),
            'id_cel': forms.Select(attrs=_SELECT),
            'id_roumod': forms.Select(attrs=_SELECT),
        }
        labels = {
            'sububicacion': 'Sub-ubicación (modem)',
            'id_moch': 'Mochila UM', 'id_cam': 'Cámara',
            'id_cel': 'Celular', 'id_roumod': 'Roumod',
        }
        help_texts = {
            'activo': 'Si está activa, el scraper la incluirá en la próxima ejecución.',
            'sububicacion': 'Si la línea está en un modem, elígelo: el dispositivo se asigna solo.',
            'id_moch': 'Úsalo solo si la línea NO está en una sub-ubicación. Un único dispositivo.',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        sub = self.fields['sububicacion']
        subs = SubUbicacion.objects.select_related('dispositivo').order_by(
            'dispositivo__nombre', 'nombre'
        )
        sub.queryset = subs
        sub.label_from_instance = lambda o: (
            f"{(o.dispositivo.nombre or '').strip() or 'Dispositivo'} — {o.nombre}"
        )
        # data-disp por opción para el filtro dependiente del equipo elegido.
        sub.widget = SubUbicacionSelect(
            attrs=_SELECT,
            disp_map={str(s.pk): str(s.dispositivo_id) for s in subs},
        )
        sub.widget.choices = sub.choices

    def save(self, commit=True):
        obj = super().save(commit=False)
        # Al elegir un modem, el dispositivo queda determinado: lo derivamos y
        # limpiamos los demás FK para respetar "una SIM, un dispositivo".
        if obj.sububicacion_id:
            fk_name, device = obj.sububicacion.resolver_dispositivo_sim()
            obj.id_moch = obj.id_cam = obj.id_cel = obj.id_roumod = None
            if fk_name and device is not None:
                setattr(obj, fk_name, device)
        if commit:
            obj.save()
        return obj


# ── CRUD de dispositivos (los 4 subtipos de DispositivoTecnica) ──────────
# slug -> (modelo, etiqueta, campos propios del subtipo)
DISPOSITIVO_TIPOS = {
    "mochila": (MochilasUm, "Mochila UM", ["tipo_sim"]),
    "camara":  (Camaras,    "Cámara",     ["marca", "nro_serie", "tipo_sim"]),
    "celular": (CelularesR, "Celular",    ["marca", "tipo_sim"]),
    "roumod":  (Roumod,     "Roumod",     ["marca", "nro_serie"]),
}

_DISPOSITIVO_COMUNES = ["nombre", "codigo_barra", "estado", "region", "activo"]


def dispositivo_form_class(tipo):
    """ModelForm para el subtipo indicado (campos comunes + propios)."""
    model, _label, extra = DISPOSITIVO_TIPOS[tipo]
    fields = _DISPOSITIVO_COMUNES + extra
    widgets = {f: forms.TextInput(attrs=_INPUT) for f in fields}
    widgets["region"] = forms.Select(attrs=_SELECT)
    widgets["activo"] = forms.CheckboxInput(attrs={"class": "form-check-input"})
    return modelform_factory(model, fields=fields, widgets=widgets)


# Sub-ubicaciones (MODEM 1..N) de un dispositivo. La FK apunta a la tabla base
# DispositivoTecnica, así que sirve para cualquier subtipo.
SubUbicacionFormSet = inlineformset_factory(
    DispositivoTecnica, SubUbicacion,
    fields=["nombre", "activo"],
    widgets={
        "nombre": forms.TextInput(attrs={**_INPUT, "placeholder": "Ej. MODEM 1"}),
        "activo": forms.CheckboxInput(attrs={"class": "form-check-input"}),
    },
    extra=1, can_delete=True,
)
