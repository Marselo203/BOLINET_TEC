# core/views.py
"""
Views for authentication utilities that need to live in the core app.
"""
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.forms import PasswordChangeForm
from django.shortcuts import render, redirect
from django.contrib import messages


@login_required
def cambiar_contrasena_forzado(request):
    """
    Forced password-change page.
    Shown automatically when profile.force_password_change is True.
    Resets the flag and keeps the session alive after a successful change.
    """
    # If the flag is already clear (e.g. admin cleared it), just go home
    try:
        if not request.user.profile.force_password_change:
            return redirect('dashboard')
    except Exception:
        return redirect('dashboard')

    if request.method == 'POST':
        form = PasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            # Clear the flag
            try:
                request.user.profile.force_password_change = False
                request.user.profile.save(update_fields=['force_password_change'])
            except Exception:
                pass
            # Keep the user logged in after password change
            update_session_auth_hash(request, user)
            messages.success(
                request,
                '¡Contraseña actualizada correctamente! Ya puedes usar el sistema.'
            )
            return redirect('dashboard')
    else:
        form = PasswordChangeForm(request.user)

    return render(request, 'registration/cambiar_password_forzado.html', {'form': form})
