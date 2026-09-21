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
    ('Jefe_de_Operaciones', 'operaciones:dashboard',       True),
    ('Operaciones',        'operaciones:dashboard',        False),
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
        'app_label': 'tecnica',
        'icon': 'fas fa-network-wired',
        'url': '/tecnica/',
        'description': 'Portal de Gestión Técnica',
        'color': '#5E2D96',
        'submodules': [
            {
                'key': 'tecnica_jefe',
                'name': 'Jefatura Técnica',
                'icon': 'fas fa-user-tie',
                'url': '/tecnica/jefe/dashboard/',
                'description': 'Panel administrativo de jefatura.',
                'color': '#5E2D96',
                'roles': ['Jefe de Técnica']
            },
            {
                'key': 'tecnica_tecnico',
                'name': 'Técnicos de Turno',
                'icon': 'fas fa-tools',
                'url': '/tecnica/tecnico/dashboard/',
                'description': 'Panel operativo para técnicos.',
                'color': '#8B5CF6',
                'roles': ['Técnicos', 'Visualizadores']
            }
        ]
    },
    {
        'key': 'sistemas',
        'name': 'SISTEMAS',
        'app_label': 'core',
        'icon': 'fas fa-cube',
        'url': '/',
        'description': 'Dashboard de sistemas, inventario y reportes.',
        'color': '#00A7FF',
        # Sub-módulos agrupados bajo SISTEMAS
        'submodules': [
            {
                'key': 'inventario',
                'name': 'Inventario',
                'icon': 'fas fa-boxes',
                'url': '/inventario/',
                'description': 'Sucursales, ubicaciones y componentes.',
                'color': '#00A7FF',
            },
            {
                'key': 'redes',
                'name': 'Redes',
                'icon': 'fas fa-network-wired',
                'url': '/redes/',
                'description': 'ISP, redes LAN, VLANs e IPs de equipos.',
                'color': '#6366F1',
            },
            {
                'key': 'mantenimiento',
                'name': 'Mantenimiento',
                'icon': 'fas fa-tools',
                'url': '/mantenimiento/registros/',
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
        'app_label': 'auth',
        'icon': 'fas fa-cog',
        'url': '/admin/',
        'description': 'Panel de administración Django.',
        'color': '#6b7280',
    },
    {
        'key': 'operaciones',
        'name': 'Operaciones',
        'app_label': 'operaciones',
        'icon': 'fas fa-clipboard-check',
        'url': '/operaciones/dashboard/',
        'description': 'Gestión del área de Operaciones.',
        'color': '#FFC107',
        'submodules': [
            {
                'key': 'operaciones_reportes',
                'name': 'Reportes de Seguridad',
                'icon': 'fas fa-shield-alt',
                'url': '/operaciones/dashboard/',
                'description': 'Panel de reportes diarios de seguridad.',
                'color': '#FFC107',
            }
        ]
    },
]

# Group → module mapping
# Acceso a 'sistemas' implica automáticamente ver sus sub-módulos (mantenimiento, sims, monitores)
# Jefe_de_Sistemas: acceso a TODO (supervisa todas las áreas)
# Sistemas: solo módulos del directorio SISTEMAS (no tecnica)
GROUP_MODULE_MAP = {
    'Jefe_de_Sistemas': ['sistemas', 'tecnica', 'operaciones', 'admin'],
    'Sistemas':          ['sistemas'],
    'Admin':             ['sistemas', 'tecnica', 'operaciones', 'admin'],
    'Administradores':   ['sistemas', 'tecnica', 'operaciones', 'admin'],
    'Jefe de Técnica':   ['tecnica'],
    'Técnicos':          ['tecnica'],
    'Visualizadores':    ['tecnica'],
    'Jefe_de_Operaciones': ['operaciones'],
    'Operaciones':       ['operaciones'],
}


def get_allowed_modules(user, groups, is_staff):
    """
    Return list of module dicts the user can access.
    Modules that have 'submodules' are filtered based on roles.
    """
    allowed_keys = set()
    for group_name in groups:
        keys = GROUP_MODULE_MAP.get(group_name, [])
        allowed_keys.update(keys)

    filtered_modules = []
    
    for m in ALL_MODULES:
        # Verifica si el usuario tiene algún permiso a nivel de modelo para la app asociada a este módulo
        app_label = m.get('app_label')
        has_django_perm = user.has_module_perms(app_label) if app_label else False
        
        # Check if user has access to the main module
        has_main_access = is_staff or user.is_superuser or (m['key'] in allowed_keys) or has_django_perm
        
        if has_main_access:
            m_copy = dict(m)
            if 'submodules' in m_copy:
                if is_staff or user.is_superuser:
                    m_copy['submodules'] = list(m_copy['submodules'])
                else:
                    m_copy['submodules'] = [
                        sub for sub in m_copy['submodules'] 
                        if not sub.get('roles') or any(g in sub.get('roles', []) for g in groups) or has_django_perm
                    ]
                
                # Only include the group module if there are submodules available, 
                # or if it originally had no role restrictions on its submodules.
                if m_copy['submodules'] or not any('roles' in sub for sub in m['submodules']):
                    filtered_modules.append(m_copy)
            else:
                filtered_modules.append(m_copy)

    return filtered_modules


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
