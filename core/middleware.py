"""
core/middleware.py
TokenMiddleware — Generates, validates, and expires session-based permission tokens.
Also handles unauthorized access redirect (sends users back to their own dashboard).
"""
import logging
from datetime import datetime, timedelta

from django.shortcuts import redirect
from django.utils.timezone import now
from django.contrib.auth.signals import user_logged_out
from django.dispatch import receiver

from .auth_token import generate_user_token, get_login_redirect, GROUP_MODULE_MAP

logger = logging.getLogger(__name__)

SESSION_TOKEN_KEY = 'user_token'
TOKEN_MAX_AGE_HOURS = 8


class TokenMiddleware:
    """
    On each request:
    - If user is authenticated but has no session token → generate one
    - If user's groups have changed since token was generated → regenerate
    - If token is older than TOKEN_MAX_AGE_HOURS → regenerate
    - Attach token to request.user_token for easy template access
    - On unauthenticated: clean up stale token
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if request.user.is_authenticated:
            token = request.session.get(SESSION_TOKEN_KEY)
            regenerate = False

            if token is None:
                regenerate = True
                reason = "first request after login"
            else:
                # Check expiry (8 hours)
                generated_at = token.get('generated_at')
                if generated_at:
                    try:
                        gen_time = datetime.fromisoformat(generated_at)
                        if now() - gen_time > timedelta(hours=TOKEN_MAX_AGE_HOURS):
                            regenerate = True
                            reason = f"token expired (>{TOKEN_MAX_AGE_HOURS}h)"
                    except (ValueError, TypeError):
                        regenerate = True
                        reason = "invalid generated_at"
                else:
                    regenerate = True
                    reason = "missing generated_at"

                # Check groups haven't changed
                if not regenerate:
                    current_groups = sorted(
                        request.user.groups.values_list('name', flat=True)
                    )
                    if sorted(token.get('groups', [])) != current_groups:
                        regenerate = True
                        reason = f"groups changed to {current_groups}"

            if regenerate:
                token = generate_user_token(request.user)
                request.session[SESSION_TOKEN_KEY] = token
                logger.info(
                    "Generated token for %s — %s (groups: %s)",
                    request.user.username,
                    reason,
                    token['groups'],
                )

            request.user_token = token
        else:
            request.user_token = None
            # Clean up stale token if user logged out
            if SESSION_TOKEN_KEY in request.session:
                del request.session[SESSION_TOKEN_KEY]

        response = self.get_response(request)
        return response


class UnauthorizedRedirectMiddleware:
    """
    When a logged-in user tries to access a URL they don't have permission for,
    Django's @user_passes_test redirects them to LOGIN_URL, which shows login
    even though they ARE logged in. This middleware intercepts that and sends
    them back to their own dashboard instead.

    Detects the pattern: user IS authenticated + redirect target is login page.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        # If it's a redirect to login and user IS authenticated → send to their dashboard
        if (response.status_code == 302
                and request.user.is_authenticated
                and '/accounts/login/' in response.get('Location', '')):
            target = get_login_redirect(request.user)
            logger.info(
                "Blocked unauthorized access for %s → redirecting to %s",
                request.user.username,
                target,
            )
            return redirect(target)

        return response


# ── Logout signal: clean session token ──
@receiver(user_logged_out)
def clear_session_token(sender, request, user, **kwargs):
    """Remove the permission token from the session on logout."""
    if request and SESSION_TOKEN_KEY in request.session:
        del request.session[SESSION_TOKEN_KEY]
        logger.info("Cleared session token for user %s on logout", user)


class ForcePasswordChangeMiddleware:
    """
    If a logged-in user has profile.force_password_change = True,
    redirect every request to the forced-change page until they comply.
    Allows through: admin, login, logout, the forced-change URL itself,
    and static/media files.
    """
    EXEMPT_PREFIXES = (
        '/admin/',
        '/accounts/login/',
        '/accounts/logout/',
        '/accounts/cambiar-password-forzado/',
        '/static/',
        '/media/',
    )

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if (
            request.user.is_authenticated
            and not any(request.path.startswith(p) for p in self.EXEMPT_PREFIXES)
        ):
            try:
                profile = request.user.profile
                if profile.force_password_change:
                    from django.urls import reverse
                    forced_url = reverse('cambiar_contrasena_forzado')
                    if request.path != forced_url:
                        return redirect(forced_url)
            except Exception:
                # profile might not exist yet for very old users
                pass

        return self.get_response(request)


class LoginRequiredMiddleware:
    """
    Redirige a la página de login a cualquier usuario NO autenticado que intente
    acceder a cualquier URL del proyecto, excepto las URLs públicas exentas.

    Para evitar el bucle infinito de redirección, resolvemos la URL real del
    login durante la inicialización (usando reverse_lazy) en lugar de usar el
    nombre de URL directamente como cadena de texto.
    """

    # Prefijos de URL adicionales que nunca requieren login
    EXTRA_EXEMPT_PREFIXES = (
        '/admin/',
        '/static/',
        '/media/',
    )

    def __init__(self, get_response):
        self.get_response = get_response
        # Resolvemos el path real de login y logout durante la inicialización
        # para evitar comparar contra un nombre simbólico como "login"
        from django.urls import reverse_lazy
        self._login_path  = str(reverse_lazy('login'))
        self._logout_path = str(reverse_lazy('logout'))

    def __call__(self, request):
        if not request.user.is_authenticated:
            path = request.path_info

            # ¿Es la URL de login o logout? → siempre exenta
            if path.startswith(self._login_path) or path.startswith(self._logout_path):
                return self.get_response(request)

            # ¿Es una URL extra exenta (admin, /static/, /media/)?
            if any(path.startswith(p) for p in self.EXTRA_EXEMPT_PREFIXES):
                return self.get_response(request)

            # Usuario no autenticado intentando acceder a ruta protegida → login
            from urllib.parse import quote
            next_url = quote(request.get_full_path())
            return redirect(f"{self._login_path}?next={next_url}")

        return self.get_response(request)


class NoCacheMiddleware:
    """
    Evita que el navegador cachee páginas de sesión.
    Agrega 'Cache-Control: no-store' a todas las respuestas,
    lo que hace que el botón Atrás siempre fuerce una llamada
    al servidor (que redirigirá al login si la sesión expiró).
    """

    # Extensiones que NO necesitan no-cache (assets estáticos)
    _STATIC_EXTS = (
        '.css', '.js', '.png', '.jpg', '.jpeg',
        '.gif', '.ico', '.svg', '.woff', '.woff2', '.ttf',
    )

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)

        # No aplicar a assets estáticos
        path = request.path_info
        if any(path.endswith(ext) for ext in self._STATIC_EXTS):
            return response

        # Agregar headers de no-cache
        response['Cache-Control'] = 'no-store, no-cache, must-revalidate, max-age=0'
        response['Pragma'] = 'no-cache'
        response['Expires'] = '0'
        return response
