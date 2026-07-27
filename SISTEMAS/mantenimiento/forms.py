# mantenimiento/forms.py
from django import forms
from django.contrib.contenttypes.models import ContentType

from core.models import PC, Impresora, Router, Switch
from .models import Mantenimiento

# Equipos seleccionables, en el orden en que aparecen los optgroups.
DEVICE_MODELS = (PC, Impresora, Router, Switch)

_INPUT = {'class': 'form-control'}
_SELECT = {'class': 'form-select select2'}
_SELECT_PLAIN = {'class': 'form-select'}
_TEXTAREA = {'class': 'form-control', 'rows': '3'}
_DATE = {'class': 'form-control', 'type': 'date'}


class MantenimientoForm(forms.ModelForm):
    # Un único select con buscador; el tipo de equipo (content_type) se asigna
    # automáticamente a partir de lo que se escoja. Valor = "<ct_id>:<obj_id>".
    equipo = forms.ChoiceField(
        label="Equipo",
        widget=forms.Select(attrs=_SELECT),
        help_text="Busca y selecciona el equipo; el tipo se asigna solo.",
    )

    class Meta:
        model = Mantenimiento
        # estado y responsable los fija la vista: el responsable siempre es
        # quien está logueado y el estado depende del botón pulsado.
        fields = ['fecha', 'tipo', 'descripcion', 'materiales']
        widgets = {
            'fecha': forms.DateInput(attrs=_DATE),
            'tipo': forms.Select(attrs=_SELECT_PLAIN),
            'descripcion': forms.Textarea(attrs=_TEXTAREA),
            'materiales': forms.Textarea(attrs=_TEXTAREA),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        # Opciones de equipo agrupadas por tipo (optgroup).
        groups = []
        for model in DEVICE_MODELS:
            ct = ContentType.objects.get_for_model(model)
            opts = [
                (f"{ct.pk}:{obj.pk}", str(obj))
                for obj in model.objects.filter(is_deleted=False)
            ]
            if opts:
                groups.append((ct.name.capitalize(), opts))
        self.fields['equipo'].choices = groups

        if self.instance.pk and self.instance.content_type_id:
            self.fields['equipo'].initial = (
                f"{self.instance.content_type_id}:{self.instance.object_id}"
            )

    def clean_equipo(self):
        try:
            ct_id, obj_id = map(int, self.cleaned_data['equipo'].split(':'))
        except (ValueError, AttributeError):
            raise forms.ValidationError('Selección de equipo inválida.')
        self._ct_id, self._obj_id = ct_id, obj_id
        return self.cleaned_data['equipo']

    def save(self, commit=True):
        obj = super().save(commit=False)
        obj.content_type_id = self._ct_id
        obj.object_id = self._obj_id
        if commit:
            obj.save()
        return obj


class ProgramarSiguienteForm(forms.Form):
    """
    Programar el próximo mantenimiento del mismo equipo (al terminar uno).
    Queda sin responsable: es una tarea disponible para todo el grupo Sistemas.
    """
    fecha = forms.DateField(label="Fecha programada", widget=forms.DateInput(attrs=_DATE))
    tipo = forms.ChoiceField(
        label="Tipo", choices=Mantenimiento.TIPO_CHOICES, initial="Preventivo",
        widget=forms.Select(attrs=_SELECT_PLAIN),
    )
    descripcion = forms.CharField(
        label="Trabajos previstos", required=False,
        widget=forms.Textarea(attrs=_TEXTAREA),
    )
