# core/management/commands/setup_permissions.py
"""
Django management command to set up user groups and permissions.

Usage:
    python manage.py setup_permissions
    python manage.py setup_permissions --add-user username --to-group "Administradores"
"""
from django.core.management.base import BaseCommand
from django.contrib.auth.models import Group, Permission, User
from django.contrib.contenttypes.models import ContentType
from django.apps import apps


class Command(BaseCommand):
    help = 'Configura grupos de usuarios y asigna permisos para el admin de Django'

    def add_arguments(self, parser):
        parser.add_argument(
            '--add-user',
            type=str,
            help='Nombre de usuario para agregar a un grupo',
        )
        parser.add_argument(
            '--to-group',
            type=str,
            help='Nombre del grupo al que agregar el usuario',
        )
        parser.add_argument(
            '--list-users',
            action='store_true',
            help='Lista todos los usuarios del sistema',
        )
        parser.add_argument(
            '--list-groups',
            action='store_true',
            help='Lista todos los grupos y sus permisos',
        )

    def handle(self, *args, **options):
        # Handle list users
        if options['list_users']:
            self.list_users()
            return

        # Handle list groups
        if options['list_groups']:
            self.list_groups()
            return

        # Handle add user to group
        if options['add_user'] and options['to_group']:
            self.add_user_to_group(options['add_user'], options['to_group'])
            return

        # Default: Create groups and assign permissions
        self.stdout.write(self.style.SUCCESS('=== Configurando Grupos y Permisos ===\n'))
        
        # Create groups
        administradores = self.create_group_administradores()
        sistemas = self.create_group_sistemas()
        jefe_tecnica = self.create_group_jefe_tecnica()
        tecnicos = self.create_group_tecnicos()
        visualizadores = self.create_group_visualizadores()

        self.stdout.write(self.style.SUCCESS('\n✓ Grupos creados y permisos asignados exitosamente!\n'))
        self.stdout.write(self.style.WARNING('Para agregar un usuario a un grupo, usa:'))
        self.stdout.write('  python manage.py setup_permissions --add-user <username> --to-group "<nombre_grupo>"')
        self.stdout.write(self.style.WARNING('\nPara listar usuarios:'))
        self.stdout.write('  python manage.py setup_permissions --list-users')
        self.stdout.write(self.style.WARNING('\nPara listar grupos:'))
        self.stdout.write('  python manage.py setup_permissions --list-groups\n')

    def create_group_administradores(self):
        """Crea el grupo Administradores con permisos completos"""
        group, created = Group.objects.get_or_create(name='Administradores')
        
        if created:
            self.stdout.write(self.style.SUCCESS('✓ Grupo "Administradores" creado'))
        else:
            self.stdout.write('  Grupo "Administradores" ya existe, actualizando permisos...')
        
        # Get all permissions
        all_permissions = Permission.objects.all()
        group.permissions.set(all_permissions)
        
        self.stdout.write(f'  → {all_permissions.count()} permisos asignados (todos)')
        return group

    def create_group_sistemas(self):
        """Crea el grupo Sistemas con permisos completos (equivalente a Administradores)"""
        group, created = Group.objects.get_or_create(name='Sistemas')
        
        if created:
            self.stdout.write(self.style.SUCCESS('✓ Grupo "Sistemas" creado'))
        else:
            self.stdout.write('  Grupo "Sistemas" ya existe, actualizando permisos...')
        
        # Get all permissions
        all_permissions = Permission.objects.all()
        group.permissions.set(all_permissions)
        
        self.stdout.write(f'  → {all_permissions.count()} permisos asignados (todos)')
        return group

    def create_group_jefe_tecnica(self):
        """Crea el grupo Jefe de Técnica con permisos completos en tecnica y visualización en core"""
        group, created = Group.objects.get_or_create(name='Jefe de Técnica')
        
        if created:
            self.stdout.write(self.style.SUCCESS('✓ Grupo "Jefe de Técnica" creado'))
        else:
            self.stdout.write('  Grupo "Jefe de Técnica" ya existe, actualizando permisos...')
        
        # Clear existing permissions
        group.permissions.clear()
        
        # Models with full permissions (add, change, delete, view)
        full_access_models = [
            ('tecnica', 'mantenimiento'),
            ('tecnica', 'mantenimientotecnicos'),
            ('tecnica', 'equipotecnica'),
            ('tecnica', 'ubicaciontecnica'),
        ]
        
        # Models with view and change permissions
        view_change_models = [
            ('core', 'sims'),
            ('core', 'consumos'),
            ('core', 'regiones'),
            ('core', 'area'),
            ('core', 'responsables'),
            ('core', 'proveedor'),
            ('core', 'cuenta'),
            ('core', 'pc'),
            ('core', 'accesorio'),
            ('core', 'tablet'),
            ('core', 'switch'),
            ('core', 'router'),
            ('core', 'impresora'),
        ]
        
        # User management permissions
        user_permissions = [
            ('auth', 'user'),
            ('auth', 'group'),
        ]
        
        permissions_count = 0
        
        # Add full permissions for tecnica models
        for app_label, model_name in full_access_models:
            try:
                content_type = ContentType.objects.get(app_label=app_label, model=model_name)
                perms = Permission.objects.filter(content_type=content_type)
                group.permissions.add(*perms)
                permissions_count += perms.count()
            except ContentType.DoesNotExist:
                self.stdout.write(self.style.WARNING(f'    ⚠ Modelo {app_label}.{model_name} no encontrado'))
        
        # Add view and change permissions for core models
        for app_label, model_name in view_change_models:
            try:
                content_type = ContentType.objects.get(app_label=app_label, model=model_name)
                perms = Permission.objects.filter(
                    content_type=content_type,
                    codename__in=[f'view_{model_name}', f'change_{model_name}']
                )
                group.permissions.add(*perms)
                permissions_count += perms.count()
            except ContentType.DoesNotExist:
                self.stdout.write(self.style.WARNING(f'    ⚠ Modelo {app_label}.{model_name} no encontrado'))
        
        # Add view permissions for user management
        for app_label, model_name in user_permissions:
            try:
                content_type = ContentType.objects.get(app_label=app_label, model=model_name)
                perms = Permission.objects.filter(
                    content_type=content_type,
                    codename=f'view_{model_name}'
                )
                group.permissions.add(*perms)
                permissions_count += perms.count()
            except ContentType.DoesNotExist:
                self.stdout.write(self.style.WARNING(f'    ⚠ Modelo {app_label}.{model_name} no encontrado'))
        
        self.stdout.write(f'  → {permissions_count} permisos asignados')
        return group

    def create_group_tecnicos(self):
        """Crea el grupo Técnicos con permisos específicos"""
        group, created = Group.objects.get_or_create(name='Técnicos')
        
        if created:
            self.stdout.write(self.style.SUCCESS('✓ Grupo "Técnicos" creado'))
        else:
            self.stdout.write('  Grupo "Técnicos" ya existe, actualizando permisos...')
        
        # Clear existing permissions
        group.permissions.clear()
        
        # Models with full permissions (add, change, delete, view)
        # Técnicos can fully manage their own assignments
        full_access_models = [
            ('tecnica', 'mantenimientotecnicos'),
        ]
        
        # Models with add, change, view permissions (not delete)
        add_change_view_models = [
            ('tecnica', 'equipotecnica'),
            ('tecnica', 'ubicaciontecnica'),
        ]
        
        # Models with view-only permissions
        # Técnicos can see all mantenimientos (including completed) but not modify them
        view_only_tecnica_models = [
            ('tecnica', 'mantenimiento'),
        ]
        
        # Models with view and change permissions only
        view_change_models = [
            ('core', 'sims'),
            ('core', 'consumos'),
            ('core', 'regiones'),
            ('core', 'area'),
            ('core', 'responsables'),
            ('core', 'proveedor'),
            ('core', 'cuenta'),
        ]
        
        # Models with view-only permissions
        view_only_models = [
            ('core', 'pc'),
            ('core', 'accesorio'),
            ('core', 'tablet'),
            ('core', 'switch'),
            ('core', 'router'),
            ('core', 'impresora'),
        ]
        
        permissions_count = 0
        
        # Add full permissions
        for app_label, model_name in full_access_models:
            try:
                content_type = ContentType.objects.get(app_label=app_label, model=model_name)
                perms = Permission.objects.filter(content_type=content_type)
                group.permissions.add(*perms)
                permissions_count += perms.count()
            except ContentType.DoesNotExist:
                self.stdout.write(self.style.WARNING(f'    ⚠ Modelo {app_label}.{model_name} no encontrado'))
        
        # Add add, change, view permissions (not delete)
        for app_label, model_name in add_change_view_models:
            try:
                content_type = ContentType.objects.get(app_label=app_label, model=model_name)
                perms = Permission.objects.filter(
                    content_type=content_type,
                    codename__in=[f'add_{model_name}', f'change_{model_name}', f'view_{model_name}']
                )
                group.permissions.add(*perms)
                permissions_count += perms.count()
            except ContentType.DoesNotExist:
                self.stdout.write(self.style.WARNING(f'    ⚠ Modelo {app_label}.{model_name} no encontrado'))
        
        # Add view-only for tecnica mantenimiento
        for app_label, model_name in view_only_tecnica_models:
            try:
                content_type = ContentType.objects.get(app_label=app_label, model=model_name)
                perms = Permission.objects.filter(
                    content_type=content_type,
                    codename=f'view_{model_name}'
                )
                group.permissions.add(*perms)
                permissions_count += perms.count()
            except ContentType.DoesNotExist:
                self.stdout.write(self.style.WARNING(f'    ⚠ Modelo {app_label}.{model_name} no encontrado'))
        
        # Add view and change permissions
        for app_label, model_name in view_change_models:
            try:
                content_type = ContentType.objects.get(app_label=app_label, model=model_name)
                perms = Permission.objects.filter(
                    content_type=content_type,
                    codename__in=[f'view_{model_name}', f'change_{model_name}']
                )
                group.permissions.add(*perms)
                permissions_count += perms.count()
            except ContentType.DoesNotExist:
                self.stdout.write(self.style.WARNING(f'    ⚠ Modelo {app_label}.{model_name} no encontrado'))
        
        # Add view-only permissions
        for app_label, model_name in view_only_models:
            try:
                content_type = ContentType.objects.get(app_label=app_label, model=model_name)
                perms = Permission.objects.filter(
                    content_type=content_type,
                    codename=f'view_{model_name}'
                )
                group.permissions.add(*perms)
                permissions_count += perms.count()
            except ContentType.DoesNotExist:
                self.stdout.write(self.style.WARNING(f'    ⚠ Modelo {app_label}.{model_name} no encontrado'))
        
        self.stdout.write(f'  → {permissions_count} permisos asignados')
        return group

    def create_group_visualizadores(self):
        """Crea el grupo Visualizadores con permisos de solo lectura"""
        group, created = Group.objects.get_or_create(name='Visualizadores')
        
        if created:
            self.stdout.write(self.style.SUCCESS('✓ Grupo "Visualizadores" creado'))
        else:
            self.stdout.write('  Grupo "Visualizadores" ya existe, actualizando permisos...')
        
        # Clear existing permissions
        group.permissions.clear()
        
        # Get all view permissions
        view_permissions = Permission.objects.filter(codename__startswith='view_')
        group.permissions.set(view_permissions)
        
        self.stdout.write(f'  → {view_permissions.count()} permisos asignados (solo visualización)')
        return group

    def add_user_to_group(self, username, group_name):
        """Agrega un usuario a un grupo"""
        try:
            user = User.objects.get(username=username)
        except User.DoesNotExist:
            self.stdout.write(self.style.ERROR(f'✗ Usuario "{username}" no encontrado'))
            self.stdout.write('\nUsuarios disponibles:')
            self.list_users()
            return
        
        try:
            group = Group.objects.get(name=group_name)
        except Group.DoesNotExist:
            self.stdout.write(self.style.ERROR(f'✗ Grupo "{group_name}" no encontrado'))
            self.stdout.write('\nGrupos disponibles:')
            for g in Group.objects.all():
                self.stdout.write(f'  - {g.name}')
            return
        
        user.groups.add(group)
        self.stdout.write(self.style.SUCCESS(f'✓ Usuario "{username}" agregado al grupo "{group_name}"'))
        
        # Show user's groups
        self.stdout.write(f'\nGrupos del usuario "{username}":')
        for g in user.groups.all():
            self.stdout.write(f'  - {g.name}')

    def list_users(self):
        """Lista todos los usuarios del sistema"""
        users = User.objects.all().order_by('username')
        
        if not users:
            self.stdout.write(self.style.WARNING('No hay usuarios en el sistema'))
            return
        
        self.stdout.write(self.style.SUCCESS('\n=== Usuarios del Sistema ===\n'))
        
        for user in users:
            groups = ', '.join([g.name for g in user.groups.all()]) or 'Sin grupos'
            status = '(superusuario)' if user.is_superuser else '(staff)' if user.is_staff else ''
            self.stdout.write(f'  • {user.username} - {user.get_full_name() or "Sin nombre"} {status}')
            self.stdout.write(f'    Grupos: {groups}')

    def list_groups(self):
        """Lista todos los grupos y sus permisos"""
        groups = Group.objects.all().prefetch_related('permissions')
        
        if not groups:
            self.stdout.write(self.style.WARNING('No hay grupos creados'))
            return
        
        self.stdout.write(self.style.SUCCESS('\n=== Grupos y Permisos ===\n'))
        
        for group in groups:
            self.stdout.write(self.style.SUCCESS(f'Grupo: {group.name}'))
            perms = group.permissions.all()
            
            if perms:
                self.stdout.write(f'  Permisos: {perms.count()} total')
                
                # Group permissions by app
                perms_by_app = {}
                for perm in perms:
                    app = perm.content_type.app_label
                    if app not in perms_by_app:
                        perms_by_app[app] = []
                    perms_by_app[app].append(perm.name)
                
                for app, perm_list in sorted(perms_by_app.items()):
                    self.stdout.write(f'    {app}: {len(perm_list)} permisos')
            else:
                self.stdout.write('  Sin permisos asignados')
            
            # Show users in this group
            users = User.objects.filter(groups=group)
            if users:
                user_list = ', '.join([u.username for u in users])
                self.stdout.write(f'  Usuarios: {user_list}')
            else:
                self.stdout.write('  Sin usuarios asignados')
            
            self.stdout.write('')  # Empty line
