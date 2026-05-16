# Generated manually for InformeTurno.adelantos_noticias

from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('tecnica', '0009_informeturno_completado'),
    ]

    operations = [
        migrations.AddField(
            model_name='informeturno',
            name='adelantos_noticias',
            field=models.JSONField(
                blank=True,
                default=list,
                help_text='Filas dinámicas: hora y observaciones (ej. adelantos de noticiero).',
                verbose_name='Noticias extras / adelanto inf.',
            ),
        ),
    ]
