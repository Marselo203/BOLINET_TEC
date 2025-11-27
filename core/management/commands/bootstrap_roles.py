# core/management/commands/bootstrap_roles.py
from django.core.management.base import BaseCommand
from django.contrib.auth.models import Group, Permission
from django.contrib.contenttypes.models import ContentType

# Apps/modelos que usarás
INVENTARIO_MODELS = [
    # modelos de inventario/técnica en core.models
    "PC","Accesorio","Tablet","Switch","Router","LectorLTO","EnDeCoder","Impresora",
    "DispositivoTecnica","MochilasUm","Roumod","Camaras","CelularesR",
]
SIMS_APP = "sims"
CORE_APP = "core"
MANT_APP = "mantenimiento"  # tu app de mantenimientos

def _grant(group, perms_qs):
    group.permissions.add(*perms_qs)

class Command(BaseCommand):
    help = "Crea grupos (Admin, Sistemas, Tecnicos) y asigna permisos necesarios"

    def handle(self, *args, **kwargs):
        admin, _ = Group.objects.get_or_create(name="Admin")
        sistemas, _ = Group.objects.get_or_create(name="Sistemas")
        tecnicos, _ = Group.objects.get_or_create(name="Tecnicos")

        # -------- Permisos por defecto (view/add/change/delete) ----------
        # SIMs (app sims) + sus permisos custom (run_entel, run_tigo)
        sims_perms = Permission.objects.filter(content_type__app_label=SIMS_APP)
        _grant(sistemas, sims_perms)    # Sistemas puede todo de SIMs
        _grant(admin, sims_perms)       # Admin también

        # Asegurar los custom 'run_entel' y 'run_tigo'
        for code in ("run_entel", "run_tigo"):
            try:
                p = Permission.objects.get(codename=code)
            except Permission.DoesNotExist:
                # content_type del modelo Sims (app sims, model sims)
                ct = ContentType.objects.get(app_label=SIMS_APP, model="sims")
                p = Permission.objects.create(codename=code, name=f"Puede {code.replace('_',' ')}", content_type=ct)
            sistemas.permissions.add(p)
            admin.permissions.add(p)

        # MANTENIMIENTOS: todo para Sistemas/Admin, sólo lectura para Técnicos (si quieres)
        mant_all = Permission.objects.filter(content_type__app_label=MANT_APP)
        _grant(sistemas, mant_all)
        _grant(admin, mant_all)
        # Si quieres dar “ver mantenimiento” a Técnicos:
        tecnicos_view_mant = mant_all.filter(codename__startswith="view_")
        _grant(tecnicos, tecnicos_view_mant)

        # INVENTARIO (core.models): PCs, Accesorio, etc.
        core_cts = ContentType.objects.filter(app_label=CORE_APP, model__in=[m.lower() for m in INVENTARIO_MODELS])
        core_all = Permission.objects.filter(content_type__in=core_cts)
        _grant(sistemas, core_all)   # Sistemas puede todo en inventario
        _grant(admin, core_all)

        # Técnicos: ver y editar inventario/técnica básico (no borrar)
        tecnicos_inv = core_all.filter(codename__startswith=("view_","change_","add_"))
        _grant(tecnicos, tecnicos_inv)

        # --------- Permiso custom de Técnica: register_io ----------
        # Lo colgamos del content type DispositivoTecnica (app core)
        ct_tec = ContentType.objects.get(app_label=CORE_APP, model="dispositivotecnica")
        reg_io, _ = Permission.objects.get_or_create(
            codename="register_io",
            defaults={"name": "Registrar entradas/salidas de dispositivos", "content_type": ct_tec}
        )
        tecnicos.permissions.add(reg_io)
        sistemas.permissions.add(reg_io)
        admin.permissions.add(reg_io)

        self.stdout.write(self.style.SUCCESS("✅ Grupos y permisos inicializados"))
