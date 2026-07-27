"""
QA del módulo SISTEMAS (foco en SIMs / dispositivos / sub-ubicaciones, más un
smoke test de los endpoints del módulo).

Ejecutar:  python manage.py test sims.tests_qa
"""
import datetime

from django.contrib.auth.models import User, Group
from django.core.exceptions import ValidationError
from django.test import TestCase, TransactionTestCase
from django.urls import reverse

from core.models import (
    Regiones, Proveedor, Sims, SubUbicacion, Consumos,
    MochilasUm, Camaras, CelularesR, Roumod,
)
from sims.forms import SimsForm, SubUbicacionFormSet, dispositivo_form_class


def _mk_common():
    region = Regiones.objects.create(nombre="LA PAZ")
    entel = Proveedor.objects.create(nombre="ENTEL")
    tigo = Proveedor.objects.create(nombre="TIGO")
    return region, entel, tigo


class ModelLogicTests(TestCase):
    def setUp(self):
        self.region, *_ = _mk_common()

    def test_resolver_dispositivo_por_tipo(self):
        casos = [
            (MochilasUm, "id_moch"),
            (Camaras, "id_cam"),
            (CelularesR, "id_cel"),
            (Roumod, "id_roumod"),
        ]
        for model, fk in casos:
            dev = model.objects.create(nombre=f"D-{model.__name__}", region=self.region, activo=True)
            sub = SubUbicacion.objects.create(dispositivo_id=dev.pk, nombre="MODEM 1")
            field, inst = sub.resolver_dispositivo_sim()
            self.assertEqual(field, fk, f"{model.__name__} debería resolver a {fk}")
            self.assertEqual(inst.pk, dev.pk)

    def test_sims_clean_un_solo_dispositivo(self):
        m = MochilasUm.objects.create(nombre="M", region=self.region, activo=True)
        c = Camaras.objects.create(nombre="C", region=self.region, activo=True)
        s = Sims(instancia="X1", id_moch=m, id_cam=c)
        with self.assertRaises(ValidationError):
            s.clean()


class SimsFormTests(TestCase):
    def setUp(self):
        self.region, self.entel, self.tigo = _mk_common()
        self.moch = MochilasUm.objects.create(nombre="MOCHILA A", region=self.region, activo=True)
        self.cam = Camaras.objects.create(nombre="CAM A", region=self.region, activo=True)
        self.sub_moch = SubUbicacion.objects.create(dispositivo_id=self.moch.pk, nombre="SLOT 1")
        self.sub_cam = SubUbicacion.objects.create(dispositivo_id=self.cam.pk, nombre="MODEM 1")

    def test_elegir_sububicacion_deriva_dispositivo(self):
        f = SimsForm(data={
            "instancia": "L1", "sim_codigo": "abc", "plan": "P",
            "proveedor": "", "region": "", "activo": "on",
            "sububicacion": str(self.sub_cam.pk),
            "id_moch": "", "id_cam": "", "id_cel": "", "id_roumod": "",
        })
        self.assertTrue(f.is_valid(), f.errors)
        obj = f.save(commit=False)
        obj.save()
        self.assertEqual(obj.id_cam_id, self.cam.pk)
        self.assertIsNone(obj.id_moch_id)
        self.assertIsNone(obj.id_cel_id)
        self.assertIsNone(obj.id_roumod_id)

    def test_widget_data_disp_presente(self):
        html = str(SimsForm()["sububicacion"])
        self.assertIn(f'data-disp="{self.moch.pk}"', html)
        self.assertIn(f'data-disp="{self.cam.pk}"', html)

    def test_formset_sububicacion_alta_y_baja(self):
        # Alta de una nueva
        data = {
            "sububicaciones-TOTAL_FORMS": "1", "sububicaciones-INITIAL_FORMS": "0",
            "sububicaciones-MIN_NUM_FORMS": "0", "sububicaciones-MAX_NUM_FORMS": "1000",
            "sububicaciones-0-nombre": "MODEM NUEVO", "sububicaciones-0-activo": "on",
        }
        fs = SubUbicacionFormSet(data, instance=self.moch)
        self.assertTrue(fs.is_valid(), fs.errors)
        fs.save()
        self.assertTrue(self.moch.sububicaciones.filter(nombre="MODEM NUEVO").exists())

        # Baja con el pk correcto (id_sububicacion)
        data2 = {
            "sububicaciones-TOTAL_FORMS": "1", "sububicaciones-INITIAL_FORMS": "1",
            "sububicaciones-MIN_NUM_FORMS": "0", "sububicaciones-MAX_NUM_FORMS": "1000",
            "sububicaciones-0-id_sububicacion": str(self.sub_moch.pk),
            "sububicaciones-0-nombre": "SLOT 1", "sububicaciones-0-activo": "on",
            "sububicaciones-0-DELETE": "on",
        }
        fs2 = SubUbicacionFormSet(data2, instance=self.moch)
        self.assertTrue(fs2.is_valid(), fs2.errors)
        fs2.save()
        self.assertFalse(SubUbicacion.objects.filter(pk=self.sub_moch.pk).exists())

    def test_dispositivo_form_campos_por_tipo(self):
        esperados = {
            "mochila": "tipo_sim",
            "camara": "nro_serie",
            "celular": "marca",
            "roumod": "nro_serie",
        }
        for tipo, campo in esperados.items():
            f = dispositivo_form_class(tipo)()
            self.assertIn("nombre", f.fields)
            self.assertIn(campo, f.fields)


class SimsViewTests(TestCase):
    def setUp(self):
        self.region, self.entel, self.tigo = _mk_common()
        g = Group.objects.create(name="Sistemas")
        self.user = User.objects.create_user("qa", password="x", first_name="QA")
        self.user.groups.add(g)
        self.client.force_login(self.user)
        self.moch = MochilasUm.objects.create(nombre="MOCHILA A", region=self.region, activo=True)
        self.sub = SubUbicacion.objects.create(dispositivo_id=self.moch.pk, nombre="SLOT 1")

    def test_acceso_anonimo_redirige(self):
        self.client.logout()
        resp = self.client.get(reverse("sims:sims_list"))
        self.assertEqual(resp.status_code, 302)

    def test_get_paginas_crud(self):
        for name in ["sims:sims_list", "sims:sims_create", "sims:dispositivos_list",
                     "sims:reportes"]:
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)
        for tipo in ["mochila", "camara", "celular", "roumod"]:
            r = self.client.get(reverse("sims:dispositivo_create", args=[tipo]))
            self.assertEqual(r.status_code, 200, tipo)

    def test_crear_actualizar_sim(self):
        resp = self.client.post(reverse("sims:sims_create"), {
            "instancia": "NEW1", "sim_codigo": "c1", "plan": "P",
            "proveedor": self.entel.pk, "region": self.region.pk, "activo": "on",
            "sububicacion": str(self.sub.pk),
            "id_moch": "", "id_cam": "", "id_cel": "", "id_roumod": "",
        })
        self.assertEqual(resp.status_code, 302)
        s = Sims.objects.get(instancia="NEW1")
        self.assertEqual(s.id_moch_id, self.moch.pk)

        resp = self.client.post(reverse("sims:sims_update", args=[s.pk]), {
            "instancia": "NEW1", "sim_codigo": "c1", "plan": "PLAN-2",
            "proveedor": self.entel.pk, "region": self.region.pk, "activo": "on",
            "sububicacion": str(self.sub.pk),
            "id_moch": "", "id_cam": "", "id_cel": "", "id_roumod": "",
        })
        self.assertEqual(resp.status_code, 302)
        s.refresh_from_db()
        self.assertEqual(s.plan, "PLAN-2")

    def test_borrar_sim_sin_consumos_hard_delete(self):
        s = Sims.objects.create(instancia="DEL1", id_moch=self.moch, activo=True)
        resp = self.client.post(reverse("sims:sims_delete", args=[s.pk]))
        self.assertEqual(resp.status_code, 302)
        self.assertFalse(Sims.objects.filter(pk=s.pk).exists())

    def test_filtros_lista(self):
        Sims.objects.create(instancia="F1", region=self.region, proveedor=self.entel,
                            plan="GIGAPLAN", id_moch=self.moch, sububicacion=self.sub, activo=True)
        url = reverse("sims:sims_list")
        self.assertEqual(self.client.get(url, {"region": self.region.pk}).status_code, 200)
        self.assertEqual(self.client.get(url, {"plan": "GIGAPLAN"}).status_code, 200)
        self.assertEqual(self.client.get(url, {"dispositivo": "mochila"}).status_code, 200)
        self.assertEqual(self.client.get(url, {"dispositivo": "none"}).status_code, 200)
        self.assertEqual(self.client.get(url, {"proveedor": self.entel.pk, "q": "F1"}).status_code, 200)


class DispositivoViewTests(TestCase):
    def setUp(self):
        self.region, *_ = _mk_common()
        g = Group.objects.create(name="Sistemas")
        self.user = User.objects.create_user("qa2", password="x", first_name="QA")
        self.user.groups.add(g)
        self.client.force_login(self.user)

    def test_crear_dispositivo_con_sububicaciones(self):
        resp = self.client.post(reverse("sims:dispositivo_create", args=["mochila"]), {
            "nombre": "MOCHILA NUEVA", "codigo_barra": "", "estado": "",
            "region": self.region.pk, "activo": "on", "tipo_sim": "",
            "sububicaciones-TOTAL_FORMS": "2", "sububicaciones-INITIAL_FORMS": "0",
            "sububicaciones-MIN_NUM_FORMS": "0", "sububicaciones-MAX_NUM_FORMS": "1000",
            "sububicaciones-0-nombre": "MODEM 1", "sububicaciones-0-activo": "on",
            "sububicaciones-1-nombre": "MODEM 2", "sububicaciones-1-activo": "on",
        })
        self.assertEqual(resp.status_code, 302)
        dev = MochilasUm.objects.get(nombre="MOCHILA NUEVA")
        self.assertEqual(dev.sububicaciones.count(), 2)

    def test_borrar_dispositivo_sin_referencias(self):
        dev = Camaras.objects.create(nombre="CAM X", region=self.region, activo=True)
        resp = self.client.post(reverse("sims:dispositivo_delete", args=["camara", dev.pk]))
        self.assertEqual(resp.status_code, 302)
        self.assertFalse(Camaras.objects.filter(pk=dev.pk).exists())


class DeferredDeleteTests(TransactionTestCase):
    """Los FK hacia sims/dispositivos son DEFERRABLE INITIALLY DEFERRED, así que
    el borrado falla recién en el commit. Esto solo se reproduce con commits
    reales (TransactionTestCase), igual que en un request real."""

    def setUp(self):
        self.region, self.entel, self.tigo = _mk_common()
        g = Group.objects.create(name="Sistemas")
        self.user = User.objects.create_user("qa4", password="x", first_name="QA")
        self.user.groups.add(g)
        self.client.force_login(self.user)

    def test_borrar_sim_con_consumos_desactiva(self):
        moch = MochilasUm.objects.create(nombre="M", region=self.region, activo=True)
        s = Sims.objects.create(instancia="DEL2", id_moch=moch, activo=True)
        Consumos.objects.create(
            fecha=datetime.date.today(), hora=datetime.time(10, 0),
            id_sims=s, unidad="MB", consumo="100", activo=True,
        )
        resp = self.client.post(reverse("sims:sims_delete", args=[s.pk]))
        self.assertEqual(resp.status_code, 302)
        s.refresh_from_db()
        self.assertTrue(Sims.objects.filter(pk=s.pk).exists())  # no se borró
        self.assertFalse(s.activo)                              # se desactivó

    def test_borrar_dispositivo_referenciado_desactiva(self):
        dev = MochilasUm.objects.create(nombre="MOCHILA REF", region=self.region, activo=True)
        Sims.objects.create(instancia="REF1", id_moch=dev, activo=True)
        resp = self.client.post(reverse("sims:dispositivo_delete", args=["mochila", dev.pk]))
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(MochilasUm.objects.filter(pk=dev.pk).exists())  # no se borró
        dev.refresh_from_db()
        self.assertFalse(dev.activo)  # se desactivó


class SistemasSmokeTests(TestCase):
    """Ningún endpoint del módulo debe devolver 500."""
    def setUp(self):
        g = Group.objects.create(name="Sistemas")
        self.user = User.objects.create_user("qa3", password="x", first_name="QA", is_staff=True)
        self.user.groups.add(g)
        self.client.force_login(self.user)

    def test_endpoints_no_5xx(self):
        rutas = [
            "/sistemas/", "/reportes/sims/lineas/", "/reportes/sims/dispositivos/",
            "/reportes/sims/reportes/", "/mantenimiento/registros/",
            "/mantenimiento/registros/crear/", "/inventario/", "/redes/",
        ]
        for ruta in rutas:
            resp = self.client.get(ruta)
            self.assertLess(resp.status_code, 500, f"{ruta} devolvió {resp.status_code}")
