# Generated manually: unifica nombre + apellido en nombre; elimina columna apellido.

from collections import defaultdict

from django.db import migrations


def _squish_ws(s):
    return ' '.join((s or '').split())


def merge_nombre_apellido(apps, schema_editor):
    Responsables = apps.get_model('core', 'Responsables')
    rows = list(Responsables.objects.all())
    changed = []
    for r in rows:
        parts = []
        if r.nombre:
            parts.append(_squish_ws(str(r.nombre)))
        if getattr(r, 'apellido', None):
            parts.append(_squish_ws(str(r.apellido)))
        merged = ' '.join(parts).strip() or None
        if merged != r.nombre:
            r.nombre = merged
            changed.append(r)
    if changed:
        Responsables.objects.bulk_update(changed, ['nombre'], batch_size=500)


def dedupe_responsables(apps, schema_editor):
    """Reasigna FKs al id conservado y borra filas duplicadas (mismo nombre+región)."""
    Responsables = apps.get_model('core', 'Responsables')
    fk_specs = [
        ('core', 'PC'),
        ('core', 'Accesorio'),
        ('core', 'Tablet'),
        ('core', 'Switch'),
        ('core', 'Router'),
        ('core', 'LectorLTO'),
        ('core', 'EnDeCoder'),
        ('core', 'Impresora'),
        ('tecnica', 'EquipoTecnica'),
        ('tecnica', 'AsignacionOperadorDefault'),
        ('tecnica', 'DetalleOperador'),
    ]

    groups = defaultdict(list)
    for r in Responsables.objects.all().only('id_responsable', 'nombre', 'region_id'):
        n = (r.nombre or '').strip().lower()
        if not n:
            continue
        groups[(n, r.region_id)].append(r.id_responsable)

    for _key, pks in groups.items():
        if len(pks) <= 1:
            continue
        keeper = min(pks)
        dupes = [p for p in pks if p != keeper]
        for app_label, model_name in fk_specs:
            Model = apps.get_model(app_label, model_name)
            Model.objects.filter(responsable_id__in=dupes).update(responsable_id=keeper)
        Responsables.objects.filter(id_responsable__in=dupes).delete()


def noop_reverse(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0010_alter_responsables_unique_together'),
        ('tecnica', '0006_cargooperador_informeturno_detalleoperador_and_more'),
    ]

    operations = [
        migrations.AlterUniqueTogether(
            name='responsables',
            unique_together=set(),
        ),
        migrations.RunPython(merge_nombre_apellido, noop_reverse),
        migrations.RunPython(dedupe_responsables, noop_reverse),
        migrations.RemoveField(
            model_name='responsables',
            name='apellido',
        ),
        migrations.AlterUniqueTogether(
            name='responsables',
            unique_together={('nombre', 'region')},
        ),
    ]
