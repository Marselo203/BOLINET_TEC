# mantenimiento/tests.py
"""Reglas del flujo de mantenimientos: inmutabilidad, responsable automático,
guardar progreso y tareas programadas para el grupo Sistemas."""
from django.contrib.auth.models import Group, User
from django.contrib.contenttypes.models import ContentType
from django.test import TestCase
from django.urls import reverse

from core.models import PC
from .models import Mantenimiento


class FlujoMantenimientoTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        grupo = Group.objects.create(name="Sistemas")
        cls.user = User.objects.create_user("tecnico1", password="x", first_name="Tec")
        cls.user.groups.add(grupo)
        cls.ct = ContentType.objects.get_for_model(PC)
        cls.pc = PC.objects.create(nombre="PC Test")

    def setUp(self):
        self.client.force_login(self.user)

    def _mant(self, **kwargs):
        base = dict(fecha="2026-07-01", tipo="Preventivo", estado="Programado",
                    content_type=self.ct, object_id=self.pc.pk)
        base.update(kwargs)
        return Mantenimiento.objects.create(**base)

    def test_realizado_es_inmodificable(self):
        m = self._mant(estado="Realizado")
        r = self.client.get(reverse("mantenimiento:mantenimiento_update", args=[m.pk]))
        self.assertRedirects(r, reverse("mantenimiento:mantenimiento_list"))
        self.client.post(reverse("mantenimiento:mantenimiento_delete", args=[m.pk]))
        m.refresh_from_db()
        self.assertFalse(m.is_deleted)

    def test_realizar_asigna_al_logueado(self):
        m = self._mant(estado="Programado", responsable=None)
        self.client.post(reverse("mantenimiento:mantenimiento_realizar", args=[m.pk]))
        m.refresh_from_db()
        self.assertEqual(m.estado, "Realizado")
        self.assertEqual(m.responsable, self.user)

    def test_guardar_progreso_asigna_al_logueado(self):
        self.client.post(reverse("mantenimiento:mantenimiento_create"), {
            "equipo": f"{self.ct.pk}:{self.pc.pk}", "fecha": "2026-07-01",
            "tipo": "Correctivo", "descripcion": "a medias", "accion": "progreso",
        })
        m = Mantenimiento.objects.get()
        self.assertEqual(m.estado, "En progreso")
        self.assertEqual(m.responsable, self.user)

    def test_programar_queda_sin_responsable(self):
        self.client.post(reverse("mantenimiento:mantenimiento_create"), {
            "equipo": f"{self.ct.pk}:{self.pc.pk}", "fecha": "2026-08-01",
            "tipo": "Preventivo", "accion": "programar",
        })
        m = Mantenimiento.objects.get()
        self.assertEqual(m.estado, "Programado")
        self.assertIsNone(m.responsable)
