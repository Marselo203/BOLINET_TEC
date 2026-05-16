# impresoras/forms.py
from django import forms
from core.models import Impresora, Responsables
from core.forms import ResponsableModelChoiceField
from .models import ProveedorImp, TonerTinta, MovimientoToner


_INPUT = {'class': 'form-control'}
_SELECT = {'class': 'form-select select2'}       # FK dropdowns → searchable
_SELECT_PLAIN = {'class': 'form-select'}          # Choices simples (Toner/Tinta, etc.)
_CHECK = {'class': 'form-check-input'}
_TEXTAREA = {'class': 'form-control', 'rows': '3'}
_DATE = {'class': 'form-control', 'type': 'date'}


class ImpresoraForm(forms.ModelForm):
    class Meta:
        model = Impresora
        fields = [
            'nombre', 'marca', 'modelo', 'serie', 'tipo', 'ip',
            'estado', 'disponibilidad', 'descripcion', 'observacion',
            'area', 'region', 'responsable',
            'proveedor_imp', 'toneres_compatibles',
            'comprado_en', 'codigo_qr',
        ]
        widgets = {
            'nombre': forms.TextInput(attrs={**_INPUT, 'placeholder': 'Ej: HP LaserJet Pro'}),
            'marca': forms.TextInput(attrs={**_INPUT, 'placeholder': 'HP, Epson, Canon...'}),
            'modelo': forms.TextInput(attrs={**_INPUT, 'placeholder': 'Modelo'}),
            'serie': forms.TextInput(attrs={**_INPUT, 'placeholder': 'N° de serie'}),
            'tipo': forms.Select(attrs=_SELECT_PLAIN, choices=[('', '-- Seleccionar --')] + Impresora.TIPO_CHOICES),
            'ip': forms.TextInput(attrs={**_INPUT, 'placeholder': '192.168.1.x'}),
            'estado': forms.TextInput(attrs={**_INPUT, 'placeholder': 'Activo, En reparación...'}),
            'disponibilidad': forms.CheckboxInput(attrs=_CHECK),
            'descripcion': forms.Textarea(attrs=_TEXTAREA),
            'observacion': forms.Textarea(attrs=_TEXTAREA),
            'area': forms.Select(attrs=_SELECT),
            'region': forms.Select(attrs=_SELECT),
            'responsable': forms.Select(attrs=_SELECT),
            'proveedor_imp': forms.Select(attrs=_SELECT),
            'toneres_compatibles': forms.SelectMultiple(attrs=_SELECT),
            'comprado_en': forms.DateInput(attrs=_DATE),
            'codigo_qr': forms.TextInput(attrs=_INPUT),
        }
        help_texts = {
            'nombre': 'Nombre o identificador único para ubicar esta impresora',
            'tipo': '¿Es una impresora a base de Toner o de Tinta?',
            'toneres_compatibles': '¿Qué modelos de toner o tinta se le pueden poner a esta impresora? Puedes seleccionar varios.',
            'area': 'El área o departamento donde se encuentra ubicada actualmente',
            'proveedor_imp': 'La empresa que nos vendió o hace el mantenimiento de este equipo'
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _r = self.fields.get('responsable')
        if _r is not None:
            self.fields['responsable'] = ResponsableModelChoiceField(
                queryset=Responsables.objects.select_related('region').order_by('nombre'),
                required=_r.required,
                widget=_r.widget,
                label=_r.label,
            )


class ProveedorImpForm(forms.ModelForm):
    class Meta:
        model = ProveedorImp
        fields = ['nombre', 'fecha_primer_contacto']
        widgets = {
            'nombre': forms.TextInput(attrs={**_INPUT, 'placeholder': 'Nombre del proveedor'}),
            'fecha_primer_contacto': forms.DateInput(attrs=_DATE),
        }


class TonerTintaForm(forms.ModelForm):
    class Meta:
        model = TonerTinta
        fields = ['codigo', 'categoria', 'nombre_pro', 'medida', 'cantidad', 'proveedor']
        widgets = {
            'codigo': forms.TextInput(attrs={**_INPUT, 'placeholder': 'Ej: CF226X'}),
            'categoria': forms.Select(attrs=_SELECT_PLAIN, choices=[('', '-- Seleccionar --')] + TonerTinta.CATEGORIA_CHOICES),
            'nombre_pro': forms.TextInput(attrs={**_INPUT, 'placeholder': 'TONER PRINTPALS CF226X'}),
            'medida': forms.TextInput(attrs={**_INPUT, 'placeholder': 'Und, 500ml, etc.'}),
            'cantidad': forms.NumberInput(attrs={**_INPUT, 'min': '0'}),
            'proveedor': forms.Select(attrs=_SELECT),
        }
        help_texts = {
            'codigo': 'El código que viene en la caja del producto (Ej: CF226X)',
            'categoria': 'Selecciona si este repuesto es Toner o Tinta',
            'nombre_pro': 'El nombre completo tal cual figura en el empaque o factura',
            'proveedor': '¿A qué proveedor solemos comprarle este producto?'
        }



class MovimientoEntradaForm(forms.ModelForm):
    """Formulario para COMPRAS (entradas al stock)."""
    class Meta:
        model = MovimientoToner
        fields = [
            'fecha', 'n_doc', 'toner_tinta', 'cantidad', 'unidad',
            'proveedor', 'precio_unitario', 'comentario',
        ]
        widgets = {
            'fecha': forms.DateInput(attrs=_DATE),
            'n_doc': forms.TextInput(attrs={**_INPUT, 'placeholder': 'N° Factura / Documento'}),
            'toner_tinta': forms.Select(attrs=_SELECT),
            'cantidad': forms.NumberInput(attrs={**_INPUT, 'min': '1'}),
            'unidad': forms.TextInput(attrs={**_INPUT, 'placeholder': 'Und'}),
            'proveedor': forms.Select(attrs=_SELECT),
            'precio_unitario': forms.NumberInput(attrs={**_INPUT, 'step': '0.01', 'placeholder': 'Bs.'}),
            'comentario': forms.Textarea(attrs={**_TEXTAREA, 'placeholder': 'Nro de Factura, observaciones...'}),
        }
        help_texts = {
            'fecha': '¿Cuándo se realizó esta compra?',
            'n_doc': 'El número de la factura o recibo que originó la compra',
            'toner_tinta': '¿Qué modelo de repuesto compramos y está entrando al depósito?',
            'cantidad': '¿Cuántas unidades compramos?',
            'proveedor': '¿Quién nos vendió estos repuestos?'
        }

    def save(self, commit=True):
        obj = super().save(commit=False)
        obj.tipo = 'Compra'
        if commit:
            obj.save()
        return obj


class MovimientoSalidaForm(forms.ModelForm):
    """Formulario para CONSUMOS (salidas del stock)."""
    class Meta:
        model = MovimientoToner
        fields = [
            'fecha', 'n_doc', 'toner_tinta', 'cantidad', 'unidad',
            'area', 'impresora', 'comentario',
        ]
        widgets = {
            'fecha': forms.DateInput(attrs=_DATE),
            'n_doc': forms.TextInput(attrs={**_INPUT, 'placeholder': 'N° Documento'}),
            'toner_tinta': forms.Select(attrs=_SELECT),
            'cantidad': forms.NumberInput(attrs={**_INPUT, 'min': '1'}),
            'unidad': forms.TextInput(attrs={**_INPUT, 'placeholder': 'Und'}),
            'area': forms.Select(attrs=_SELECT),
            'impresora': forms.Select(attrs=_SELECT),
            'comentario': forms.Textarea(attrs={**_TEXTAREA, 'placeholder': 'SOLICITUD POR CORREO, etc.'}),
        }
        help_texts = {
            'fecha': '¿En qué fecha se entregó o instaló este repuesto?',
            'n_doc': 'Número del comprobante de salida o solicitud (si existe)',
            'toner_tinta': 'El repuesto exacto que se está retirando del depósito',
            'cantidad': '¿Cuántos sacamos del depósito?',
            'area': '¿A qué sucursal o área se le está dando este toner?',
            'impresora': 'Dinos en cuál impresora física lo vas a poner (Importante)',
            'comentario': 'Cualquier detalle (Quién lo pidió, por qué medio, etc.)'
        }

    def save(self, commit=True):
        obj = super().save(commit=False)
        obj.tipo = 'Consumo'
        if commit:
            obj.save()
        return obj
