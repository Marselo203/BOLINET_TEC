# redes/forms.py
from django import forms
from django.contrib.contenttypes.models import ContentType

from .models import Isp, IpPublica, Red, Vlan, IpDispositivo, DISPOSITIVO_LIMIT

_INPUT = {'class': 'form-control'}
_SELECT = {'class': 'form-select select2'}
_SELECT_PLAIN = {'class': 'form-select'}
_CHECK = {'class': 'form-check-input'}
_TEXTAREA = {'class': 'form-control', 'rows': '3'}


def _dispositivo_ct_queryset():
    """ContentTypes permitidos como dispositivo (PC/Impresora/Router/Switch)."""
    return ContentType.objects.filter(DISPOSITIVO_LIMIT).order_by('model')


class IspForm(forms.ModelForm):
    class Meta:
        model = Isp
        fields = [
            'nombre', 'codigo', 'proveedor', 'velocidad',
            'ip_servicio_notacion', 'es_publica', 'region', 'descripcion',
        ]
        widgets = {
            'nombre': forms.TextInput(attrs={**_INPUT, 'placeholder': 'Ej: Enlace dedicado Tigo'}),
            'codigo': forms.TextInput(attrs={**_INPUT, 'placeholder': 'Código interno'}),
            'proveedor': forms.TextInput(attrs={**_INPUT, 'placeholder': 'Tigo, Entel, AXS…'}),
            'velocidad': forms.TextInput(attrs={**_INPUT, 'placeholder': 'Ej: 100 Mbps'}),
            'ip_servicio_notacion': forms.TextInput(attrs={**_INPUT, 'placeholder': '200.1.1.10/30'}),
            'es_publica': forms.CheckboxInput(attrs=_CHECK),
            'region': forms.Select(attrs=_SELECT),
            'descripcion': forms.Textarea(attrs=_TEXTAREA),
        }


class IpPublicaForm(forms.ModelForm):
    class Meta:
        model = IpPublica
        fields = ['direccion_ip', 'isp', 'descripcion_asignacion']
        widgets = {
            'direccion_ip': forms.TextInput(attrs={**_INPUT, 'placeholder': 'Ej: 200.1.1.20'}),
            'isp': forms.Select(attrs=_SELECT),
            'descripcion_asignacion': forms.Textarea(attrs=_TEXTAREA),
        }


class RedForm(forms.ModelForm):
    class Meta:
        model = Red
        fields = ['nombre', 'ip_subred', 'isp', 'dhcp', 'descripcion']
        widgets = {
            'nombre': forms.TextInput(attrs={**_INPUT, 'placeholder': 'Ej: LAN Administración'}),
            'ip_subred': forms.TextInput(attrs={**_INPUT, 'placeholder': '192.168.1.0/24'}),
            'isp': forms.Select(attrs=_SELECT),
            'dhcp': forms.CheckboxInput(attrs=_CHECK),
            'descripcion': forms.Textarea(attrs=_TEXTAREA),
        }


class VlanForm(forms.ModelForm):
    class Meta:
        model = Vlan
        fields = ['switch', 'numero_vlan', 'nombre', 'red', 'isp', 'descripcion']
        widgets = {
            'switch': forms.Select(attrs=_SELECT),
            'numero_vlan': forms.NumberInput(attrs={**_INPUT, 'min': '1', 'max': '4094'}),
            'nombre': forms.TextInput(attrs={**_INPUT, 'placeholder': 'Ej: VLAN_VOZ'}),
            'red': forms.Select(attrs=_SELECT),
            'isp': forms.Select(attrs=_SELECT),
            'descripcion': forms.Textarea(attrs=_TEXTAREA),
        }
        help_texts = {
            'numero_vlan': 'Único por switch (1–4094).',
        }


class IpDispositivoForm(forms.ModelForm):
    class Meta:
        model = IpDispositivo
        fields = ['direccion_ip', 'red', 'es_publica', 'content_type', 'object_id']
        widgets = {
            'direccion_ip': forms.TextInput(attrs={**_INPUT, 'placeholder': '192.168.1.10/24'}),
            'red': forms.Select(attrs=_SELECT),
            'es_publica': forms.CheckboxInput(attrs=_CHECK),
            'content_type': forms.Select(attrs=_SELECT_PLAIN),
            'object_id': forms.NumberInput(attrs={**_INPUT, 'min': '1'}),
        }
        help_texts = {
            'content_type': 'Tipo de equipo (PC, Impresora, Router o Switch).',
            'object_id': 'ID del equipo en su tabla (visible en el listado del módulo correspondiente).',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['content_type'].queryset = _dispositivo_ct_queryset()
        self.fields['content_type'].label_from_instance = lambda obj: obj.name.capitalize()
