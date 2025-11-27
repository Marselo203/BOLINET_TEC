from django import forms
from django.contrib.auth.models import User, Group
from django.contrib.auth.forms import UserCreationForm
from .models import Mantenimiento

class MantenimientoForm(forms.ModelForm):
    class Meta:
        model = Mantenimiento
        fields = '__all__'
        widgets = {
            'fecha_asignada': forms.DateInput(attrs={'type': 'date'}),
            'fecha_ejecutada': forms.DateInput(attrs={'type': 'date'}),
            'fecha_proxima': forms.DateInput(attrs={'type': 'date'}),
        }

class ProgramarMantenimientoForm(forms.ModelForm):
    tecnicos_asignados = forms.ModelMultipleChoiceField(
        queryset=User.objects.filter(groups__name='Tecnicos'),
        widget=forms.SelectMultiple(attrs={'class': 'form-control'}),
        required=False
    )

    class Meta:
        model = Mantenimiento
        fields = [
            'tipo_mantenimiento',
            'equipo',
            'fecha_asignada',
            'tecnicos_asignados',
        ]
        labels = {
            'fecha_asignada': 'Fecha de Mantenimiento',
        }
        widgets = {
            'fecha_asignada': forms.DateInput(attrs={'type': 'date', 'class': 'form-control'}),
            'equipo': forms.Select(attrs={'class': 'form-control'}),
            'tipo_mantenimiento': forms.Select(attrs={'class': 'form-control'}),
        }

class MantenimientoTecnicoForm(forms.ModelForm):
    class Meta:
        model = Mantenimiento
        fields = [
            'descripcion_funcionamiento',
            'observaciones',
            'conclusion',
            'resultados',
            'equipo_material_insumos',
            'contador_horas',]
    estado_recepcion = forms.MultipleChoiceField(
        choices=[
            ('ALARMAS', 'Alarmas'),
            ('DEFECTUOSO', 'Defectuoso'),
            ('INTERMITENTE', 'Intermitente'),
            ('FUNCIONAL', 'Funcional'),
        ],
        widget=forms.CheckboxSelectMultiple(attrs={'class': 'form-check-input'}),
        required=False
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
            'contador_horas': forms.NumberInput(attrs={'class': 'form-control'}),
            'hora_inicio': forms.TimeInput(attrs={'type': 'time', 'class': 'form-control'}),
            'hora_fin': forms.TimeInput(attrs={'type': 'time', 'class': 'form-control'}),
            'procedimientos_realizados': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
            'descripcion_mantenimiento': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
            # 'estado_recepcion': forms.CheckboxSelectMultiple(attrs={'class': 'form-check-input'}), # Handled above
            'estado_entrega': forms.RadioSelect(attrs={'class': 'form-check-input'}),
        }
    
    def clean_estado_recepcion(self):
        data = self.cleaned_data['estado_recepcion']
        return ",".join(data) # Store as comma-separated string

class TecnicoCreationForm(UserCreationForm):
    class Meta(UserCreationForm.Meta):
        model = User
        fields = UserCreationForm.Meta.fields + ('email', 'first_name', 'last_name')

    def save(self, commit=True):
        user = super().save(commit=False)
        if commit:
            user.save()
            group = Group.objects.get(name='Tecnicos')
            user.groups.add(group)
        return user

from .models import EquipoTecnica

class EquipoForm(forms.ModelForm):
    class Meta:
        model = EquipoTecnica
        fields = '__all__'
        widgets = {
            'nombre': forms.TextInput(attrs={'class': 'form-control'}),
            'ubicacion': forms.Select(attrs={'class': 'form-control'}),
            'marca': forms.TextInput(attrs={'class': 'form-control'}),
            'modelo': forms.TextInput(attrs={'class': 'form-control'}),
            'serie': forms.TextInput(attrs={'class': 'form-control'}),
            'codigo': forms.TextInput(attrs={'class': 'form-control'}),
            'categoria': forms.TextInput(attrs={'class': 'form-control'}),
            'sub_categoria': forms.TextInput(attrs={'class': 'form-control'}),
            'region': forms.Select(attrs={'class': 'form-control'}),
            'area': forms.Select(attrs={'class': 'form-control'}),
            'descripcion': forms.Textarea(attrs={'rows': 3, 'class': 'form-control'}),
            'estado_equipo': forms.TextInput(attrs={'class': 'form-control'}),
            'responsable': forms.Select(attrs={'class': 'form-control'}),
        }
