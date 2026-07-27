# inventario/forms.py
from django import forms

from core.models import Responsables, PC
from core.forms import ResponsableModelChoiceField
from .models import Sucursal, UbicacionSistemas, CategoriaComponente, Componente

_INPUT = {'class': 'form-control'}
_SELECT = {'class': 'form-select select2'}        # FK dropdowns → searchable
_SELECT_PLAIN = {'class': 'form-select'}           # choices simples
_CHECK = {'class': 'form-check-input'}
_TEXTAREA = {'class': 'form-control', 'rows': '3'}
_FILE = {'class': 'form-control'}
_DATE = {'class': 'form-control', 'type': 'date'}


class _ResponsableMixin:
    """Reemplaza el campo `responsable` por uno con etiqueta enriquecida."""

    def _swap_responsable(self):
        _r = self.fields.get('responsable')
        if _r is not None:
            self.fields['responsable'] = ResponsableModelChoiceField(
                queryset=Responsables.objects.select_related('region').order_by('nombre'),
                required=_r.required,
                widget=_r.widget,
                label=_r.label,
            )


class SucursalForm(forms.ModelForm):
    class Meta:
        model = Sucursal
        fields = ['nombre', 'direccion', 'ciudad', 'region', 'activo']
        widgets = {
            'nombre': forms.TextInput(attrs={**_INPUT, 'placeholder': 'Ej: Casa Matriz La Paz'}),
            'direccion': forms.TextInput(attrs={**_INPUT, 'placeholder': 'Dirección'}),
            'ciudad': forms.TextInput(attrs={**_INPUT, 'placeholder': 'Ciudad'}),
            'region': forms.Select(attrs=_SELECT),
            'activo': forms.CheckboxInput(attrs=_CHECK),
        }
        help_texts = {
            'region': 'Región a la que pertenece esta sucursal.',
            'activo': 'Desmárcalo si la sucursal ya no está operativa.',
        }


class UbicacionSistemasForm(_ResponsableMixin, forms.ModelForm):
    class Meta:
        model = UbicacionSistemas
        fields = ['nombre', 'sucursal', 'area', 'responsable']
        widgets = {
            'nombre': forms.TextInput(attrs={**_INPUT, 'placeholder': 'Ej: Rack 1 – Sala de Servidores'}),
            'sucursal': forms.Select(attrs=_SELECT),
            'area': forms.Select(attrs=_SELECT),
            'responsable': forms.Select(attrs=_SELECT),
        }
        help_texts = {
            'nombre': 'Lugar físico concreto dentro de la sucursal.',
            'sucursal': 'La región se hereda de la sucursal.',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._swap_responsable()


class CategoriaComponenteForm(forms.ModelForm):
    class Meta:
        model = CategoriaComponente
        fields = ['nombre']
        widgets = {
            'nombre': forms.TextInput(attrs={**_INPUT, 'placeholder': 'Ej: Memoria RAM, Disco Duro, Fuente'}),
        }


class ComponenteForm(forms.ModelForm):
    class Meta:
        model = Componente
        fields = [
            'codigo', 'nombre', 'categoria', 'marca', 'modelo', 'nserie',
            'estado', 'disponibilidad', 'pc', 'ubicacion', 'imagen', 'descripcion',
        ]
        widgets = {
            'codigo': forms.TextInput(attrs={**_INPUT, 'placeholder': 'Letras del código (ej. MEM)'}),
            'nombre': forms.TextInput(attrs={**_INPUT, 'placeholder': 'Ej: RAM Kingston 8GB'}),
            'categoria': forms.Select(attrs=_SELECT),
            'marca': forms.TextInput(attrs={**_INPUT, 'placeholder': 'Marca'}),
            'modelo': forms.TextInput(attrs={**_INPUT, 'placeholder': 'Modelo'}),
            'nserie': forms.TextInput(attrs={**_INPUT, 'placeholder': 'N° de serie'}),
            'estado': forms.TextInput(attrs={**_INPUT, 'placeholder': 'Nuevo, Usado...'}),
            'disponibilidad': forms.Select(attrs=_SELECT_PLAIN),
            'pc': forms.Select(attrs=_SELECT),
            'ubicacion': forms.Select(attrs=_SELECT),
            'imagen': forms.ClearableFileInput(attrs={**_FILE, 'accept': 'image/*'}),
            'descripcion': forms.Textarea(attrs=_TEXTAREA),
        }
        help_texts = {
            'pc': 'Si lo asignas a una PC, hereda su ubicación (y por ella área, responsable y región) y pasa a "En uso" automáticamente.',
            'ubicacion': 'Ubicación de almacén cuando el componente NO está instalado en una PC.',
            'disponibilidad': 'Se fija sola en "En uso" al asignar una PC.',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # El usuario escribe las letras; los 4 números se generan al guardar.
        self.fields['codigo'].required = False
        self.fields['codigo'].help_text = 'Escribe las letras; los 4 números se generan solos (déjalo vacío para usar la categoría).'
        # Solo equipos vigentes en el selector.
        self.fields['pc'].queryset = PC.objects.filter(is_deleted=False).order_by('nombre')

    def clean(self):
        cleaned = super().clean()
        # Sin PC no hay herencia: la ubicación de almacén es obligatoria.
        if not cleaned.get('pc') and not cleaned.get('ubicacion'):
            self.add_error('ubicacion',
                           'Indica la ubicación del componente (o asígnalo a una PC para que la herede).')
        return cleaned


class EquipoForm(forms.ModelForm):
    """Alta/edición simplificada de equipos (PCs) desde el inventario."""

    class Meta:
        model = PC
        fields = [
            'codigo_qr', 'nombre', 'tipo', 'categoria', 'procesador', 'so',
            'estado', 'disponibilidad', 'region', 'area', 'responsable',
            'ubicacion', 'comprado_en', 'antivirus', 'imagen', 'descripcion',
        ]
        labels = {
            'codigo_qr': 'Código de inventario',
            'so': 'Sistema operativo',
            'disponibilidad': 'Disponible',
            'antivirus': 'Tiene antivirus',
        }
        widgets = {
            'codigo_qr': forms.TextInput(attrs={**_INPUT, 'placeholder': 'Letras del código (ej. PC)'}),
            'nombre': forms.TextInput(attrs={**_INPUT, 'placeholder': 'Ej: PC-Recepción-01'}),
            'tipo': forms.TextInput(attrs={**_INPUT, 'placeholder': 'Ej: Escritorio, Laptop, Servidor'}),
            'categoria': forms.TextInput(attrs={**_INPUT, 'placeholder': 'Ej: Cómputo'}),
            'procesador': forms.TextInput(attrs={**_INPUT, 'placeholder': 'Ej: Intel i5-10400'}),
            'so': forms.TextInput(attrs={**_INPUT, 'placeholder': 'Ej: Windows 11 Pro'}),
            'estado': forms.TextInput(attrs={**_INPUT, 'placeholder': 'Nuevo, Usado...'}),
            'disponibilidad': forms.CheckboxInput(attrs=_CHECK),
            'region': forms.Select(attrs=_SELECT),
            'area': forms.Select(attrs=_SELECT),
            'responsable': forms.Select(attrs=_SELECT),
            'ubicacion': forms.Select(attrs=_SELECT),
            'comprado_en': forms.DateInput(attrs=_DATE, format='%Y-%m-%d'),
            'antivirus': forms.CheckboxInput(attrs=_CHECK),
            'imagen': forms.ClearableFileInput(attrs={**_FILE, 'accept': 'image/*'}),
            'descripcion': forms.Textarea(attrs=_TEXTAREA),
        }
        help_texts = {
            'ubicacion': 'Sus componentes heredarán esta ubicación.',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['codigo_qr'].required = False
        self.fields['codigo_qr'].help_text = 'Escribe las letras; los 4 números se generan solos (déjalo vacío para usar la categoría).'
        # Estas FK no llevan blank=True en el modelo; aquí son opcionales.
        for opt in ('region', 'area', 'responsable', 'ubicacion'):
            if opt in self.fields:
                self.fields[opt].required = False
        self.fields['ubicacion'].queryset = (
            UbicacionSistemas.objects.filter(is_deleted=False)
            .select_related('sucursal').order_by('sucursal__nombre', 'nombre')
        )
        # Etiqueta de responsable enriquecida (solo nombre · cargo).
        _r = self.fields.get('responsable')
        if _r is not None:
            self.fields['responsable'] = ResponsableModelChoiceField(
                queryset=Responsables.objects.select_related('region').order_by('nombre'),
                required=False, widget=_r.widget, label=_r.label,
            )
