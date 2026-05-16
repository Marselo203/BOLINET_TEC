"""
core/auth_token.py
Session-based permission token generator.
Generates a structured dict stored in request.session on login.
"""
from django.utils.timezone import now


# ── Scalable Group → Post-Login Redirect Map ──
# To add a new area (e.g. Contabilidad), just add ONE line here.
# Priority order: first match wins (top = highest priority).
GROUP_REDIRECT_MAP = [
    # (group_name,         redirect_url_name,             is_role_jefe)
    ('Jefe de Técnica',    'tecnica:jefe_dashboard',       True),
    ('Técnicos',           'tecnica:tecnico_dashboard',    False),
    ('Visualizadores',     'tecnica:tecnico_dashboard',    False),
    ('Jefe_de_Sistemas',   'dashboard',                    True),
    ('Sistemas',           'dashboard',                    False),
    # ── Add new areas below ──
    # ('Jefe_de_Contabilidad', 'contabilidad:jefe_dashboard', True),
    # ('Contabilidad',         'contabilidad:dashboard',      False),
]


def get_login_redirect(user):
    """
    Determine the correct redirect URL name for a user after login.
    Returns a URL name string.
    
    Priority:
    1. Staff/superuser → module_hub
    2. First matching group from GROUP_REDIRECT_MAP (jefe roles checked first)
    3. Fallback → module_hub
    """
    if user.is_staff or user.is_superuser:
        return 'module_hub'

    user_groups = set(user.groups.values_list('name', flat=True))

    # Check jefe roles first (higher priority)
    for group_name, url_name, is_jefe in GROUP_REDIRECT_MAP:
        if is_jefe and group_name in user_groups:
            return url_name

    # Then check regular roles
    for group_name, url_name, is_jefe in GROUP_REDIRECT_MAP:
        if not is_jefe and group_name in user_groups:
            return url_name

    # Fallback: module hub
    return 'module_hub'
ALL_MODULES = [
    {
        'key': 'tecnica',
        'name': 'Técnica',
        'icon': 'fas fa-network-wired',
        'url': '/tecnica/',
        'description': 'Gestión técnica, inventario y mantenimientos.',
        'color': '#5E2D96',
    },
    {
        'key': 'sistemas',
        'name': 'SISTEMAS',
        'icon': 'fas fa-cube',
        'url': '/',
        'description': 'Dashboard de sistemas, inventario y reportes.',
        'color': '#00A7FF',
        # Sub-módulos agrupados bajo SISTEMAS
        'submodules': [
            {
                'key': 'mantenimiento',
                'name': 'Mantenimiento',
                'icon': 'fas fa-tools',
                'url': '/mantenimiento/',
                'description': 'Control y registro de mantenimientos.',
                'color': '#00D17A',
            },
            {
                'key': 'sims',
                'name': 'Consumos SIMs',
                'icon': 'fas fa-sim-card',
                'url': '/reportes/sims/',
                'description': 'Scraping, consumo de datos y reportes.',
                'color': '#FFB800',
            },
            {
                'key': 'monitores',
                'name': 'Monitores',
                'icon': 'fas fa-tv',
                'url': '/monitor/',
                'description': 'Monitoreo de servicios RTMP y streaming.',
                'color': '#E60012',
            },
        ],
    },
    {
        'key': 'admin',
        'name': 'Administración',
        'icon': 'fas fa-cog',
        'url': '/admin/',
        'description': 'Panel de administración Django.',
        'color': '#6b7280',
    },
]

# Group → module mapping
# Acceso a 'sistemas' implica automáticamente ver sus sub-módulos (mantenimiento, sims, monitores)
# Jefe_de_Sistemas: acceso a TODO (supervisa todas las áreas)
# Sistemas: solo módulos del directorio SISTEMAS (no tecnica)
GROUP_MODULE_MAP = {
    'Jefe_de_Sistemas': ['sistemas', 'tecnica', 'admin'],
    'Sistemas':          ['sistemas'],
    'Admin':             ['sistemas', 'tecnica', 'admin'],
    'Administradores':   ['sistemas', 'tecnica', 'admin'],
    'Jefe de Técnica':   ['tecnica'],
    'Técnicos':          ['tecnica'],
    'Visualizadores':    ['tecnica'],
}


def get_allowed_modules(user, groups, is_staff):
    """
    Return list of module dicts the user can access.
    Modules that have 'submodules' are returned as-is (sub-módulos van incluidos).
    """
    if is_staff or user.is_superuser:
        return ALL_MODULES

    allowed_keys = set()
    for group_name in groups:
        keys = GROUP_MODULE_MAP.get(group_name, [])
        allowed_keys.update(keys)

    return [m for m in ALL_MODULES if m['key'] in allowed_keys]


def generate_user_token(user):
    """
    Generate a permission token dict and store it in session.
    Returns the token dict.
    """
    groups = list(user.groups.values_list('name', flat=True))
    perms = list(user.get_all_permissions())
    is_staff = user.is_staff

    token = {
        'user_id': user.pk,
        'username': user.username,
        'groups': groups,
        'permissions': perms,
        'is_staff': is_staff,
        'is_superuser': user.is_superuser,
        'modules': get_allowed_modules(user, groups, is_staff),
        'generated_at': now().isoformat(),
    }
    return token
