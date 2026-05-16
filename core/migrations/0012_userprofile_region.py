# Generated manually

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('core', '0011_responsables_nombre_unico_sin_apellido'),
    ]

    operations = [
        migrations.AddField(
            model_name='userprofile',
            name='region',
            field=models.ForeignKey(
                blank=True,
                help_text='Para usuarios en grupos Técnicos o Visualizadores: limita inventario, mantenimientos e informes de turno a esta región. Dejar vacío hasta asignar.',
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name='usuarios_perfil',
                to='core.regiones',
                verbose_name='Región asignada',
            ),
        ),
    ]
