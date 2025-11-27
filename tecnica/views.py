from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.models import Group
from .models import Mantenimiento
from .forms import MantenimientoForm, MantenimientoTecnicoForm, TecnicoCreationForm
from django.db.models import Q

def is_jefe(user):
    return user.groups.filter(name='Tecnica_Jefe').exists()

def is_tecnico(user):
    return user.groups.filter(name='Tecnicos').exists()

@login_required
def redirect_portal(request):
    # Prioritize Jefe dashboard if user has both roles
    if is_jefe(request.user):
        return redirect('tecnica:jefe_dashboard')
    elif is_tecnico(request.user):
        return redirect('tecnica:tecnico_dashboard')
    else:
        # Fallback or error page if user has no group
        return redirect('home') 

@login_required
@user_passes_test(is_jefe)
def jefe_dashboard(request):
    mantenimientos = Mantenimiento.objects.all().order_by('-fecha_asignada')
    return render(request, 'tecnica/jefe_dashboard.html', {'mantenimientos': mantenimientos})

@login_required
@user_passes_test(is_jefe)
def crear_usuario_tecnico(request):
    if request.method == 'POST':
        form = TecnicoCreationForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('tecnica:jefe_dashboard')
    else:
        form = TecnicoCreationForm()
    return render(request, 'tecnica/crear_usuario.html', {'form': form})

from .forms import MantenimientoForm, MantenimientoTecnicoForm, TecnicoCreationForm, ProgramarMantenimientoForm

# ... (imports remain the same)

@login_required
@user_passes_test(is_jefe)
def programar_mantenimiento(request):
    if request.method == 'POST':
        form = ProgramarMantenimientoForm(request.POST)
        if form.is_valid():
            mantenimiento = form.save(commit=False)
            mantenimiento.usuario_jefe = request.user
            mantenimiento.estado = Mantenimiento.PENDIENTE # Ensure default
            mantenimiento.save()
            form.save_m2m() # Save many-to-many data
            return redirect('tecnica:jefe_dashboard')
    else:
        form = ProgramarMantenimientoForm()
    return render(request, 'tecnica/programar_mantenimiento.html', {'form': form})

@login_required
@user_passes_test(is_jefe)
def detalle_mantenimiento(request, pk):
    mantenimiento = get_object_or_404(Mantenimiento, pk=pk)
    return render(request, 'tecnica/detalle_mantenimiento.html', {'mantenimiento': mantenimiento})

@login_required
@user_passes_test(is_jefe)
def editar_mantenimiento(request, pk):
    mantenimiento = get_object_or_404(Mantenimiento, pk=pk)
    if request.method == 'POST':
        form = MantenimientoForm(request.POST, instance=mantenimiento)
        if form.is_valid():
            form.save()
            return redirect('tecnica:detalle_mantenimiento', pk=pk)
    else:
        form = MantenimientoForm(instance=mantenimiento)
    return render(request, 'tecnica/editar_mantenimiento.html', {'form': form, 'mantenimiento': mantenimiento})

@login_required
@user_passes_test(is_tecnico)
def tecnico_dashboard(request):
    # Filter maintenances assigned to this technician
    mantenimientos = Mantenimiento.objects.filter(tecnicos_asignados=request.user).order_by('fecha_asignada')
    return render(request, 'tecnica/tecnico_dashboard.html', {'mantenimientos': mantenimientos})

from datetime import date
from dateutil.relativedelta import relativedelta

@login_required
@user_passes_test(is_tecnico)
def llenar_mantenimiento(request, pk):
    mantenimiento = get_object_or_404(Mantenimiento, pk=pk)
    # Ensure the technician is assigned to this maintenance
    if request.user not in mantenimiento.tecnicos_asignados.all():
         return redirect('tecnica:tecnico_dashboard')

    # Check if maintenance is already completed
    if mantenimiento.estado in [Mantenimiento.COMPLETADO, Mantenimiento.COMPLETADO_CON_RETRASO]:
        # If completed, render as read-only or redirect
        # For now, let's render the same template but with a flag to disable fields
        form = MantenimientoTecnicoForm(instance=mantenimiento)
        for field in form.fields:
            form.fields[field].disabled = True
        return render(request, 'tecnica/llenar_mantenimiento.html', {'form': form, 'mantenimiento': mantenimiento, 'readonly': True})

    if request.method == 'POST':
        form = MantenimientoTecnicoForm(request.POST, instance=mantenimiento)
        if form.is_valid():
            mant = form.save(commit=False)
            
            if 'completar' in request.POST:
                # Logic for completion
                mant.fecha_ejecutada = date.today()
                if mant.fecha_ejecutada > mant.fecha_asignada:
                    mant.estado = Mantenimiento.COMPLETADO_CON_RETRASO
                else:
                    mant.estado = Mantenimiento.COMPLETADO
                mant.save()
                
                # Auto-schedule next maintenance
                next_date = mant.fecha_asignada + relativedelta(months=1)
                
                # Create new maintenance
                nuevo_mant = Mantenimiento.objects.create(
                    tipo_mantenimiento=mant.tipo_mantenimiento,
                    estado=Mantenimiento.PENDIENTE,
                    equipo=mant.equipo,
                    usuario_jefe=mant.usuario_jefe, # Assign same boss
                    fecha_asignada=next_date,
                    fecha_proxima=next_date + relativedelta(months=1), # Optional logic
                )
                # Assign same technicians
                nuevo_mant.tecnicos_asignados.set(mant.tecnicos_asignados.all())
                
            else:
                # Logic for just saving (in progress)
                if mant.estado == Mantenimiento.PENDIENTE:
                    mant.estado = Mantenimiento.EN_CURSO
                mant.save()

            return redirect('tecnica:tecnico_dashboard')
    else:
        form = MantenimientoTecnicoForm(instance=mantenimiento)
    return render(request, 'tecnica/llenar_mantenimiento.html', {'form': form, 'mantenimiento': mantenimiento})

from .models import EquipoTecnica
from .forms import EquipoForm

@login_required
@user_passes_test(is_jefe)
def inventario_list(request):
    equipos = EquipoTecnica.objects.all()
    return render(request, 'tecnica/inventario_list.html', {'equipos': equipos})

@login_required
@user_passes_test(is_jefe)
def crear_equipo(request):
    if request.method == 'POST':
        form = EquipoForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('tecnica:inventario_list')
    else:
        form = EquipoForm()
    return render(request, 'tecnica/equipo_form.html', {'form': form, 'titulo': 'Crear Equipo'})

@login_required
@user_passes_test(is_jefe)
def editar_equipo(request, pk):
    equipo = get_object_or_404(EquipoTecnica, pk=pk)
    if request.method == 'POST':
        form = EquipoForm(request.POST, instance=equipo)
        if form.is_valid():
            form.save()
            return redirect('tecnica:inventario_list')
    else:
        form = EquipoForm(instance=equipo)
    return render(request, 'tecnica/equipo_form.html', {'form': form, 'titulo': 'Editar Equipo'})

@login_required
@user_passes_test(is_jefe)
def eliminar_equipo(request, pk):
    equipo = get_object_or_404(EquipoTecnica, pk=pk)
    if request.method == 'POST':
        equipo.delete()
        return redirect('tecnica:inventario_list')
    return render(request, 'tecnica/eliminar_equipo.html', {'equipo': equipo})

# Technician Inventory Views

@login_required
@user_passes_test(is_tecnico)
def tecnico_inventario_list(request):
    equipos = EquipoTecnica.objects.all()
    return render(request, 'tecnica/inventario_list.html', {'equipos': equipos, 'is_tecnico': True})

@login_required
@user_passes_test(is_tecnico)
def tecnico_crear_equipo(request):
    if request.method == 'POST':
        form = EquipoForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('tecnica:tecnico_inventario_list')
    else:
        form = EquipoForm()
    return render(request, 'tecnica/equipo_form.html', {'form': form, 'titulo': 'Crear Equipo', 'is_tecnico': True})

@login_required
@user_passes_test(is_tecnico)
def tecnico_editar_equipo(request, pk):
    equipo = get_object_or_404(EquipoTecnica, pk=pk)
    if request.method == 'POST':
        form = EquipoForm(request.POST, instance=equipo)
        if form.is_valid():
            form.save()
            return redirect('tecnica:tecnico_inventario_list')
    else:
        form = EquipoForm(instance=equipo)
    return render(request, 'tecnica/equipo_form.html', {'form': form, 'titulo': 'Editar Equipo', 'is_tecnico': True})

@login_required
@user_passes_test(is_tecnico)
def tecnico_eliminar_equipo(request, pk):
    equipo = get_object_or_404(EquipoTecnica, pk=pk)
    if request.method == 'POST':
        equipo.delete()
        return redirect('tecnica:tecnico_inventario_list')
    return render(request, 'tecnica/eliminar_equipo.html', {'equipo': equipo, 'is_tecnico': True})
