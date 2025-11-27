#core/management/commnads/seed_roles.py
from django.core.management.base import BaseCommand
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType

PERMS = [
    # sims
    "sims.sims_view_panel", "sims.sims_run_entel", "sims.sims_run_tigo", "sims.sims_export",
    # mantenimiento
    "mantenimiento.mnto_view_panel",
    # inventario
    "inventario.inv_view_panel",
    # tecnica
    "tecnica.tec_view_panel", "tecnica.tec_registrar_mov",
]

GROUPS = {
    "Sistemas": [
        "sims.sims_view_panel", "sims.sims_run_entel", "sims.sims_run_tigo", "sims.sims_export",
        "mantenimiento.mnto_view_panel",
        "inventario.inv_view_panel",
    ],
    "Tecnicos": [
        "inventario.inv_view_panel",
        "tecnica.tec_view_panel",
        "tecnica.tec_registrar_mov",
    ],
    # Admin: si usarás superuser, no hace falta asignar nada aquí,
    # pero lo dejamos con todo por si prefieres Grupo "Admin".
    "Admin": PERMS,
}

class Command(BaseCommand):
    help = "Crea grupos (Admin, Sistemas, Tecnicos) y asigna permisos."

    def handle(self, *args, **kwargs):
        for group_name, codes in GROUPS.items():
            g, _ = Group.objects.get_or_create(name=group_name)
            perms = []
            for codename in codes:
                app_label, perm_code = codename.split(".", 1)
                try:
                    perm = Permission.objects.get(
                        content_type__app_label=app_label,
                        codename=perm_code
                    )
                    perms.append(perm)
                except Permission.DoesNotExist:
                    self.stderr.write(self.style.ERROR(f"Permiso no encontrado: {codename}"))
            g.permissions.set(perms)
            g.save()
            self.stdout.write(self.style.SUCCESS(f"Grupo {group_name} listo con {len(perms)} permisos"))

        self.stdout.write(self.style.SUCCESS("Roles/permisos configurados."))
