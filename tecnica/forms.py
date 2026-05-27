from django import forms
from django.contrib.auth.models import User, Group
from django.contrib.auth.forms import UserCreationForm
from .models import Mantenimiento, EquipoTecnica, UbicacionTecnica, MantenimientoTecnicos, FotoMantenimiento
from core.models import Regiones, Area, Responsables
from core.forms import ResponsableModelChoiceField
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
    
    def __init__(self, *args, user=None, **kwargs):
        self._user = user
        super().__init__(*args, **kwargs)
        from tecnica.region_scope import filter_regiones_qs, filter_area_qs, filter_responsables_qs
        if user is not None:
            if 'region' in self.fields:
                self.fields['region'].queryset = filter_regiones_qs(
                    Regiones.objects.filter(activo=True), user
                )
            if 'area' in self.fields:
                self.fields['area'].queryset = filter_area_qs(
                    Area.objects.select_related('region'), user
                )
        _r = self.fields['responsable']
        rq = Responsables.objects.select_related('region').order_by('nombre')
        if user is not None:
            rq = filter_responsables_qs(rq, user)
        self.fields['responsable'] = ResponsableModelChoiceField(
            queryset=rq,
            required=_r.required,
            widget=_r.widget,
            label=_r.label,
        )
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
    """Muestra el nombre completo del usuario de Django (get_full_name) y el username."""
    def label_from_instance(self, obj):
        full = obj.get_full_name()
        return f"{full} ({obj.username})" if full.strip() else obj.username


class ProgramarMantenimientoForm(forms.ModelForm):
    """Solo mantenimientos preventivos (el correctivo se registra en el momento, no se programa)."""
    tecnicos_asignados = TecnicoMultipleChoiceField(
        queryset=User.objects.filter(groups__name='Técnicos').order_by('first_name', 'last_name'),
        widget=forms.SelectMultiple(attrs={'class': 'form-control'}),
        required=False,
        label='Técnicos Asignados'
    )

    class Meta:
        model = Mantenimiento
        fields = [
            'equipo',
            'fecha_asignada',
            'tecnicos_asignados',
            'descripcion_funcionamiento',
        ]
        labels = {
            'fecha_asignada': 'Fecha de Mantenimiento',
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
            'descripcion_funcionamiento': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user is not None and 'equipo' in self.fields:
            from tecnica.region_scope import filter_equipo_qs
            self.fields['equipo'].queryset = filter_equipo_qs(self.fields['equipo'].queryset, user)


class ProgramarMantenimientoTecnicoForm(forms.ModelForm):
    """Solo preventivo programable; el correctivo se abre con la acción rápida del equipo."""
    class Meta:
        model = Mantenimiento
        fields = [
            'equipo',
            'fecha_asignada',
            'descripcion_funcionamiento',
        ]
        labels = {
            'fecha_asignada': 'Fecha de Mantenimiento',
            'equipo': 'Equipo',
            'descripcion_funcionamiento': 'Descripción / motivo del preventivo',
        }
        widgets = {
            'fecha_asignada': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'equipo': forms.Select(attrs={
                'class': 'form-control advanced-select',
                'data-search-url': '/tecnica/api/search/equipo/',
                'data-placeholder': 'Buscar equipo por nombre, código o serie…',
            }),
            'descripcion_funcionamiento': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
        }

    def __init__(self, *args, user=None, **kwargs):
        inst = kwargs.get('instance')
        initial = kwargs.get('initial') or {}
        super().__init__(*args, **kwargs)
        if user is not None and 'equipo' in self.fields:
            from django.db.models import Q
            from tecnica.region_scope import filter_equipo_qs
            base = filter_equipo_qs(EquipoTecnica.objects.all(), user)
            eid = getattr(inst, 'equipo_id', None) if inst else None
            if eid is None and initial.get('equipo') is not None:
                try:
                    eid = int(initial['equipo'])
                except (TypeError, ValueError):
                    eid = None
            if eid is not None:
                base = EquipoTecnica.objects.filter(Q(pk__in=base.values('pk')) | Q(pk=eid))
            self.fields['equipo'].queryset = base


class OpcionalSiguientePreventivoForm(forms.Form):
    """Tras completar un preventivo: programar otro para el mismo equipo (opcional)."""
    fecha_asignada = forms.DateField(
        label='Fecha del próximo preventivo',
        widget=forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
    )
    descripcion_funcionamiento = forms.CharField(
        label='Notas (opcional)',
        required=False,
        widget=forms.Textarea(attrs={'rows': 2, 'class': 'form-control'}),
    )

    def clean_fecha_asignada(self):
        from django.utils import timezone
        d = self.cleaned_data['fecha_asignada']
        if d < timezone.localdate():
            raise forms.ValidationError('La fecha debe ser hoy o una fecha futura.')
        return d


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

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        if user is not None and 'mantenimiento' in self.fields:
            from tecnica.region_scope import filter_mantenimiento_qs
            self.fields['mantenimiento'].queryset = filter_mantenimiento_qs(
                self.fields['mantenimiento'].queryset.select_related('equipo'),
                user,
            )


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
        fields = ['nombre', 'region', 'cedula', 'cargo', 'area']
        widgets = {
            'nombre': forms.TextInput(attrs={
                'class': 'form-control',
                'placeholder': 'Nombre completo (nombres y apellidos)',
            }),
            'region': forms.Select(attrs={'class': 'form-control'}),
            'cedula': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Cédula de identidad'}),
            'cargo': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Cargo'}),
            'area': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Área'}),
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
        fields = ['fecha', 'region', 'turno', 'hora_entrada', 'hora_salida']
        widgets = {
            'fecha': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'region': forms.Select(attrs={'class': 'form-control'}),
            'turno': forms.Select(attrs={'class': 'form-control'}),
            'hora_entrada': forms.TimeInput(attrs={'type': 'time', 'class': 'form-control'}),
            'hora_salida': forms.TimeInput(attrs={'type': 'time', 'class': 'form-control'}),
        }
        labels = {
            'hora_entrada': 'Hora de Entrada',
            'hora_salida': 'Hora de Salida',
        }

    def __init__(self, *args, user=None, **kwargs):
        self._user = user
        super().__init__(*args, **kwargs)
        from .models import ProgramaTurno, TurnoChoices
        from tecnica.region_scope import filter_regiones_qs

        self.fields['region'].empty_label = 'Seleccione una región'
        self.fields['turno'].choices = [('', '— Elija región para ver turnos —')] + list(TurnoChoices.choices)
        self.fields['turno'].required = True
        self.fields['hora_entrada'].required = True
        self.fields['hora_salida'].required = True

        regiones_con_programas = ProgramaTurno.objects.filter(activo=True).values_list(
            'region_id', flat=True
        ).distinct()
        base = self.fields['region'].queryset.filter(region_id__in=regiones_con_programas)
        if user is not None:
            base = filter_regiones_qs(base, user)
        self.fields['region'].queryset = base

    def clean(self):
        cleaned_data = super().clean()
        region = cleaned_data.get('region')
        turno = cleaned_data.get('turno')
        if region and turno:
            from .models import ProgramaTurno
            if not ProgramaTurno.objects.filter(region=region, turno=turno, activo=True).exists():
                raise forms.ValidationError(
                    'El turno elegido no tiene programas activos para la región seleccionada.'
                )
        return cleaned_data

class InformeTurnoUpdateForm(forms.ModelForm):
    """Segundo paso: rellenar los datos (observaciones e inline formsets)"""
    class Meta:
        model = InformeTurno
        fields = ['observaciones_generales', 'adelantos_noticias', 'equipos_en_reparacion']
        widgets = {
            'observaciones_generales': forms.Textarea(attrs={'rows': 4, 'class': 'form-control'}),
            'adelantos_noticias': forms.HiddenInput(attrs={'id': 'id_adelantos_noticias'}),
            'equipos_en_reparacion': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
        }

    def clean_adelantos_noticias(self):
        raw = self.cleaned_data.get('adelantos_noticias')
        if raw is None:
            return []
        if not isinstance(raw, list):
            return []
        out = []
        for item in raw:
            if not isinstance(item, dict):
                continue
            hora = str(item.get('hora', '') or '').strip()[:32]
            obs = str(item.get('observaciones', '') or '').strip()
            if not hora and not obs:
                continue
            out.append({'hora': hora, 'observaciones': obs})
        return out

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

class _DetalleOperadorForm(forms.ModelForm):
    class Meta:
        model = DetalleOperador
        fields = ['cargo', 'responsable_fk', 'responsable', 'estado', 'observacion']
        widgets = {
            'cargo': forms.Select(attrs={
                'class': 'form-control',
                'style': 'pointer-events: none; background-color: #e9ecef;',
            }),
            'responsable_fk': forms.Select(attrs={
                'class': 'form-control op-responsable-fk',
            }),
            'responsable': forms.TextInput(attrs={
                'class': 'form-control op-responsable-texto',
                'placeholder': 'Escriba el nombre o pasante...',
            }),
            'estado': forms.Select(attrs={'class': 'form-control'}),
            'observacion': forms.TextInput(attrs={'class': 'form-control'}),
        }
        labels = {
            'responsable_fk': '',
            'responsable': '',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        _rfk = self.fields.get('responsable_fk')
        if _rfk is not None:
            self.fields['responsable_fk'] = ResponsableModelChoiceField(
                queryset=Responsables.objects.select_related('region').order_by('nombre'),
                required=False,
                widget=forms.Select(attrs={'class': 'form-control op-responsable-fk'}),
                label='',
            )
        self.fields['responsable'].required = False
        
        # Ocultar campos según configuración de cargo si hay instancia
        if self.instance and getattr(self.instance, 'cargo_id', None):
            if self.instance.cargo.usar_texto_libre:
                self.fields['responsable_fk'].widget.attrs['style'] = 'display:none;'
            else:
                self.fields['responsable'].widget.attrs['style'] = 'display:none;'

    def clean(self):
        cleaned = super().clean()
        cargo = cleaned.get('cargo')
        if cargo:
            if cargo.usar_texto_libre:
                cleaned['responsable_fk'] = None
            else:
                cleaned['responsable'] = ''
        return cleaned


DetalleOperadorFormSet = inlineformset_factory(
    InformeTurno, DetalleOperador,
    form=_DetalleOperadorForm,
    fields=['cargo', 'responsable_fk', 'responsable', 'estado', 'observacion'],
    extra=0, can_delete=False,
)

