from django import forms
from django.contrib.auth.models import User, Group
from django.contrib.auth.forms import UserCreationForm
from .models import Mantenimiento, EquipoTecnica, UbicacionTecnica, MantenimientoTecnicos, FotoMantenimiento
from core.models import Regiones, Area, Responsables
from django.forms import inlineformset_factory


# ============================================
# UbicacionTecnica Forms
# ============================================

class UbicacionTecnicaForm(forms.ModelForm):
    class Meta:
        model = UbicacionTecnica
        fields = ['nombre', 'locacion']
        widgets = {
            'nombre': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ej: Oficina Central'
            }),
            'locacion': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Ej: Piso 2, Ala Norte'
            }),
        }
        labels = {
            'nombre': 'Nombre de la Ubicación',
            'locacion': 'Descripción de la Locación',
        }


# ============================================
# EquipoTecnica Forms
# ============================================

class EquipoForm(forms.ModelForm):
    class Meta:
        model = EquipoTecnica
        exclude = ['activo']
        widgets = {
            'nombre': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Nombre del equipo'}),
            'ubicacion': forms.Select(attrs={'class': 'form-control advanced-select'}),
            'marca': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Marca'}),
            'modelo': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Modelo'}),
            'serie': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Número de serie'}),
            'codigo': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Código interno'}),
            'categoria': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Categoría'}),
            'sub_categoria': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Subcategoría'}),
            'region': forms.Select(attrs={'class': 'form-control advanced-select'}),
            'area': forms.Select(attrs={'class': 'form-control advanced-select'}),
            'descripcion': forms.Textarea(attrs={'rows': 3, 'class': 'form-control', 'placeholder': 'Descripción detallada'}),
            'estado_equipo': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Estado actual'}),
            'responsable': forms.Select(attrs={'class': 'form-control advanced-select'}),
        }
        labels = {
            'nombre': 'Nombre del Equipo',
            'ubicacion': 'Ubicación',
            'marca': 'Marca',
            'modelo': 'Modelo',
            'serie': 'Número de Serie',
            'codigo': 'Código',
            'categoria': 'Categoría',
            'sub_categoria': 'Subcategoría',
            'region': 'Región/Ciudad',
            'area': 'Área',
            'descripcion': 'Descripción',
            'estado_equipo': 'Estado del Equipo',
            'responsable': 'Responsable',
            'foto': 'Foto del equipo',
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Make foto optional visually too
        self.fields['foto'].required = False
        self.fields['foto'].widget.attrs.update({'class': 'form-control', 'accept': 'image/*'})


# ============================================
# Mantenimiento Forms
# ============================================

class MantenimientoForm(forms.ModelForm):
    class Meta:
        model = Mantenimiento
        fields = '__all__'
        widgets = {
            'fecha_asignada': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'fecha_ejecutada': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'fecha_proxima': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'hora_inicio': forms.TimeInput(attrs={'type': 'time', 'class': 'form-control'}),
            'hora_fin': forms.TimeInput(attrs={'type': 'time', 'class': 'form-control'}),
            'tipo_mantenimiento': forms.Select(attrs={'class': 'form-control'}),
            'estado': forms.Select(attrs={'class': 'form-control'}),
            'equipo': forms.Select(attrs={'class': 'form-control advanced-select'}),
            'usuario_jefe': forms.Select(attrs={'class': 'form-control'}),
            'firma_tecnico': forms.Select(attrs={'class': 'form-control'}),
            'descripcion_funcionamiento': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
            'descripcion_mantenimiento': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
            'equipo_material_insumos': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
            'procedimientos_realizados': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
            'observaciones': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
            'conclusion': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
            'resultados': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
            'estado_recepcion': forms.Textarea(attrs={'rows': 2, 'class': 'form-control'}),
            'estado_entrega': forms.RadioSelect(attrs={'class': 'form-check-input'}),
            'contador_horas': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'firmado_por_jefe': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class TecnicoMultipleChoiceField(forms.ModelMultipleChoiceField):
    """Shows 'Nombre Apellido (username)' in the widget options."""
    def label_from_instance(self, obj):
        full = obj.get_full_name()
        return f"{full} ({obj.username})" if full.strip() else obj.username


class ProgramarMantenimientoForm(forms.ModelForm):
    tecnicos_asignados = TecnicoMultipleChoiceField(
        queryset=User.objects.filter(groups__name='Técnicos').order_by('first_name', 'last_name'),
        widget=forms.SelectMultiple(attrs={'class': 'form-control'}),
        required=False,
        label='Técnicos Asignados'
    )

    class Meta:
        model = Mantenimiento
        fields = [
            'tipo_mantenimiento',
            'equipo',
            'fecha_asignada',
            'tecnicos_asignados',
            'descripcion_funcionamiento',
        ]
        labels = {
            'fecha_asignada': 'Fecha de Mantenimiento',
            'tipo_mantenimiento': 'Tipo de Mantenimiento',
            'equipo': 'Equipo',
            'descripcion_funcionamiento': 'Descripción del Funcionamiento',
        }
        widgets = {
            'fecha_asignada': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'equipo': forms.Select(attrs={
                'class': 'form-control advanced-select',
                'data-search-url': '/tecnica/api/search/equipo/',
                'data-placeholder': 'Buscar equipo por nombre, código o serie…',
            }),
            'tipo_mantenimiento': forms.Select(attrs={'class': 'form-control'}),
            'descripcion_funcionamiento': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
        }


class ProgramarMantenimientoTecnicoForm(forms.ModelForm):
    class Meta:
        model = Mantenimiento
        fields = [
            'tipo_mantenimiento',
            'equipo',
            'fecha_asignada',
            'descripcion_funcionamiento',
        ]
        labels = {
            'fecha_asignada': 'Fecha de Mantenimiento',
            'tipo_mantenimiento': 'Tipo de Mantenimiento',
            'equipo': 'Equipo',
            'descripcion_funcionamiento': 'Descripción del Problema/Motivo',
        }
        widgets = {
            'fecha_asignada': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'equipo': forms.Select(attrs={
                'class': 'form-control advanced-select',
                'data-search-url': '/tecnica/api/search/equipo/',
                'data-placeholder': 'Buscar equipo por nombre, código o serie…',
            }),
            'tipo_mantenimiento': forms.Select(attrs={'class': 'form-control'}),
            'descripcion_funcionamiento': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
        }


class EditarMantenimientoJefeForm(forms.ModelForm):
    """
    Restricted edit form for Jefe:
    Only allows changing the scheduled date and the assigned technicians list.
    All other maintenance fields (status, description, results, etc.) are
    owned by the technician and must not be modified by the Jefe.
    """
    tecnicos_asignados = TecnicoMultipleChoiceField(
        queryset=User.objects.filter(groups__name='Técnicos').order_by('first_name', 'last_name'),
        widget=forms.SelectMultiple(attrs={'class': 'form-control'}),
        required=False,
        label='Técnicos Asignados',
    )

    class Meta:
        model = Mantenimiento
        fields = ['fecha_asignada', 'tecnicos_asignados']
        labels = {
            'fecha_asignada': 'Fecha Programada',
        }
        widgets = {
            'fecha_asignada': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
        }


class MantenimientoTecnicoForm(forms.ModelForm):
    estado_recepcion = forms.MultipleChoiceField(
        choices=[
            ('ALARMAS', 'Alarmas'),
            ('DEFECTUOSO', 'Defectuoso'),
            ('INTERMITENTE', 'Intermitente'),
            ('FUNCIONAL', 'Funcional'),
        ],
        widget=forms.CheckboxSelectMultiple(attrs={'class': 'form-check-input'}),
        required=False,
        label='Estado de Recepción'
    )

    class Meta:
        model = Mantenimiento
        fields = [
            'descripcion_funcionamiento',
            'observaciones',
            'conclusion',
            'resultados',
            'equipo_material_insumos',
            'contador_horas',
            'hora_inicio',
            'hora_fin',
            'procedimientos_realizados',
            'descripcion_mantenimiento',
            'estado_recepcion',
            'estado_entrega',
        ]
        widgets = {
            'descripcion_funcionamiento': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
            'observaciones': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
            'conclusion': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
            'resultados': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
            'equipo_material_insumos': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
            'contador_horas': forms.NumberInput(attrs={'class': 'form-control', 'step': '0.01'}),
            'hora_inicio': forms.TimeInput(attrs={'type': 'time', 'class': 'form-control'}),
            'hora_fin': forms.TimeInput(attrs={'type': 'time', 'class': 'form-control'}),
            'procedimientos_realizados': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
            'descripcion_mantenimiento': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
            'estado_entrega': forms.RadioSelect(attrs={'class': 'form-check-input'}),
        }
    
    def clean_estado_recepcion(self):
        data = self.cleaned_data['estado_recepcion']
        return ",".join(data)  # Store as comma-separated string


# ============================================
# MantenimientoTecnicos Forms
# ============================================

class MantenimientoTecnicosForm(forms.ModelForm):
    class Meta:
        model = MantenimientoTecnicos
        fields = ['mantenimiento', 'tecnico', 'estado', 'fecha_finalizacion']
        widgets = {
            'mantenimiento': forms.Select(attrs={'class': 'form-control advanced-select'}),
            'tecnico': forms.Select(attrs={'class': 'form-control'}),
            'estado': forms.Select(attrs={'class': 'form-control'}),
            'fecha_finalizacion': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
        }
        labels = {
            'mantenimiento': 'Mantenimiento',
            'tecnico': 'Técnico',
            'estado': 'Estado',
            'fecha_finalizacion': 'Fecha de Finalización',
        }


# ============================================
# User Creation Form
# ============================================

class TecnicoCreationForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = UserCreationForm.Meta.fields + ('email', 'first_name', 'last_name')
        widgets = {
            'username': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
            'password1': forms.PasswordInput(attrs={'class': 'form-control'}),
            'password2': forms.PasswordInput(attrs={'class': 'form-control'}),
        }

    def save(self, commit=True):
        user = super().save(commit=False)
        if commit:
            user.save()
            group = Group.objects.get(name='Técnicos')
            user.groups.add(group)
        return user


class TecnicoEditForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ['first_name', 'last_name', 'email', 'is_active']
        widgets = {
            'first_name': forms.TextInput(attrs={'class': 'form-control'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control'}),
            'email': forms.EmailInput(attrs={'class': 'form-control'}),
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }
        labels = {
            'is_active': 'Activo (Puede iniciar sesión)',
        }



# ============================================
# Core Model Forms (for modals)
# ============================================

class RegionesForm(forms.ModelForm):
    class Meta:
        model = Regiones
        fields = ['nombre', 'codigo', 'activo']
        widgets = {
            'nombre': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Nombre de la región'}),
            'codigo': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Código'}),
            'activo': forms.CheckboxInput(attrs={'class': 'form-check-input'}),
        }


class AreaForm(forms.ModelForm):
    class Meta:
        model = Area
        fields = ['nombre', 'codigo', 'region']
        widgets = {
            'nombre': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Nombre del área'}),
            'codigo': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Código'}),
            'region': forms.Select(attrs={'class': 'form-control'}),
        }


class ResponsablesForm(forms.ModelForm):
    class Meta:
        model = Responsables
        fields = ['nombre', 'apellido', 'region']
        widgets = {
            'nombre': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Nombre'}),
            'apellido': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Apellido'}),
            'region': forms.Select(attrs={'class': 'form-control'}),
        }


# ============================================
# Foto Mantenimiento Formset  (max 2)
# ============================================

class _FotoMantenimientoForm(forms.ModelForm):
    """Single photo upload form used inside the formset below."""
    class Meta:
        model = FotoMantenimiento
        fields = ['foto']
        widgets = {
            'foto': forms.ClearableFileInput(attrs={
                'class': 'form-control foto-mant-input',
                'accept': 'image/*',
            }),
        }


FotoMantenimientoFormSet = inlineformset_factory(
    Mantenimiento,
    FotoMantenimiento,
    form=_FotoMantenimientoForm,
    extra=2,          # show 2 empty slots
    max_num=2,        # hard cap
    can_delete=True,
    validate_max=True,
)


# ============================================
# Informes de Turno Forms
# ============================================

from .models import InformeTurno, DetalleSenal, DetallePrograma, DetalleOperador

class InformeTurnoCreateForm(forms.ModelForm):
    """Primer paso: seleccionar los datos base del informe"""
    class Meta:
        model = InformeTurno
        fields = ['fecha', 'region', 'turno']
        widgets = {
            'fecha': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'region': forms.Select(attrs={'class': 'form-control', 'required': 'required'}),
            'turno': forms.Select(attrs={'class': 'form-control', 'required': 'required'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        from .models import ProgramaTurno
        regiones_con_programas = ProgramaTurno.objects.filter(activo=True).values_list('region_id', flat=True).distinct()
        self.fields['region'].queryset = self.fields['region'].queryset.filter(id__in=regiones_con_programas)

class InformeTurnoUpdateForm(forms.ModelForm):
    """Segundo paso: rellenar los datos (observaciones e inline formsets)"""
    class Meta:
        model = InformeTurno
        fields = ['observaciones_generales', 'equipos_en_reparacion']
        widgets = {
            'observaciones_generales': forms.Textarea(attrs={'rows': 4, 'class': 'form-control'}),
            'equipos_en_reparacion': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
        }

DetalleSenalFormSet = inlineformset_factory(
    InformeTurno, DetalleSenal, 
    fields=['senal', 'estado', 'observacion'], 
    extra=0, can_delete=False,
    widgets={
        # Read-only visually using JS or by displaying the instance, but form-control for layout
        'senal': forms.Select(attrs={'class': 'form-control', 'style': 'pointer-events: none; background-color: #e9ecef;'}),
        'estado': forms.Select(attrs={'class': 'form-control'}),
        'observacion': forms.TextInput(attrs={'class': 'form-control'}),
    }
)

DetalleProgramaFormSet = inlineformset_factory(
    InformeTurno, DetallePrograma, 
    fields=['parametro', 'estado', 'observacion'], 
    extra=0, can_delete=False,
    widgets={
        'parametro': forms.Select(attrs={'class': 'form-control', 'style': 'pointer-events: none; background-color: #e9ecef;'}),
        'estado': forms.Select(attrs={'class': 'form-control'}),
        'observacion': forms.TextInput(attrs={'class': 'form-control'}),
    }
)

DetalleOperadorFormSet = inlineformset_factory(
    InformeTurno, DetalleOperador, 
    fields=['cargo', 'responsable', 'estado', 'observacion'], 
    extra=0, can_delete=False,
    widgets={
        'cargo': forms.Select(attrs={'class': 'form-control', 'style': 'pointer-events: none; background-color: #e9ecef;'}),
        'responsable': forms.Select(attrs={'class': 'form-control advanced-select', 'data-placeholder': 'Buscar responsable...'}),
        'estado': forms.Select(attrs={'class': 'form-control'}),
        'observacion': forms.TextInput(attrs={'class': 'form-control'}),
    }
)
