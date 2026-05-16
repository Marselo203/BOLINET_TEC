"""
core/decorators.py
Decoradores de acceso por rol que evitan el bucle de login.

Cuando un usuario YA está autenticado pero no tiene el rol requerido,
en lugar de mandarlo a /accounts/login/ (que produce el bucle), lo
redirigen a su propio dashboard (usando get_login_redirect).

Uso:
    from core.decorators import role_required

    @role_required(lambda u: u.groups.filter(name='Sistemas').exists())
    def mi_vista(request): ...
"""
import logging
from functools import wraps

from django.shortcuts import redirect

logger = logging.getLogger(__name__)

# ─── Helpers de verificación de grupo ───────────────────────────────────────
# Importar desde aquí en las views para centralizar la lógica de roles.

SISTEMAS_GROUPS = {'Sistemas', 'Jefe_de_Sistemas', 'Admin'}
TECNICA_GROUPS  = {'Técnicos', 'Jefe de Técnica'}


def is_sistemas(user):
    """True si el usuario pertenece a Sistemas, Jefe_de_Sistemas o Admin (o es superusuario)."""
    if user.is_superuser or user.is_staff:
        return True
    return user.groups.filter(name__in=SISTEMAS_GROUPS).exists()


def is_tecnica(user):
    """True si el usuario pertenece a Técnicos o Jefe de Técnica."""
    # Jefe_de_Sistemas puede supervisar tecnica también
    if user.is_superuser or user.groups.filter(name='Jefe_de_Sistemas').exists():
        return True
    return user.groups.filter(name__in=TECNICA_GROUPS).exists()


def role_required(test_func, redirect_field_name='next'):
    """
    Decorator similar a @user_passes_test, pero con comportamiento mejorado:
    - Si el usuario NO está autenticado → redirige al login (comportamiento estándar).
    - Si el usuario SÍ está autenticado pero NO pasa el test → redirige a su
      propio dashboard (evita el bucle login → URL protegida → login).

    Args:
        test_func: callable(user) → bool
    """
    def decorator(view_func):
        @wraps(view_func)
        def _wrapped(request, *args, **kwargs):
            # 1. No autenticado → login normal
            if not request.user.is_authenticated:
                from django.conf import settings
                login_url = getattr(settings, 'LOGIN_URL', '/accounts/login/')
                path = request.get_full_path()
                login_redirect = f"{login_url}?{redirect_field_name}={path}"
                return redirect(login_redirect)

            # 2. Autenticado pero sin rol → dashboard propio (sin bucle)
            if not test_func(request.user):
                from core.auth_token import get_login_redirect
                target = get_login_redirect(request.user)
                logger.warning(
                    "Acceso denegado a %s para usuario %s (rol insuficiente). "
                    "Redirigiendo a %s.",
                    request.path,
                    request.user.username,
                    target,
                )
                return redirect(target)

            # 3. Tiene rol → ejecutar vista
            return view_func(request, *args, **kwargs)

        return _wrapped
    return decorator


class RoleRequiredMixin:
    """
    Mixin para CBVs (LoginRequiredMixin + UserPassesTestMixin mejorado).

    Cuando el usuario está autenticado pero no pasa test_func, redirige a su
    propio dashboard en lugar de al login, evitando el bucle.

    Uso:
        class MiVista(RoleRequiredMixin, ListView):
            def test_func(self):
                return is_jefe(self.request.user)
    """

    def handle_no_permission(self):
        user = self.request.user
        if user.is_authenticated:
            from core.auth_token import get_login_redirect
            target = get_login_redirect(user)
            logger.warning(
                "Acceso denegado a %s para usuario %s (CBV, rol insuficiente). "
                "Redirigiendo a %s.",
                self.request.path,
                user.username,
                target,
            )
            return redirect(target)
        # No autenticado → comportamiento estándar (login)
        return super().handle_no_permission()

