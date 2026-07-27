"""
Importa/actualiza las líneas SIM de La Paz (región 1) según la planilla
"DATOS SIM LA PAZ". Idempotente: upsert por `instancia`.

Equipos (ya existen en BD, se reutilizan por pk):
  12 MOCHILA LIVE U (mochila)   13 MOCHILA AVIWEST (mochila)
  14 CAMARA SONY 1 / 15 SONY 2 / 16 Z90 (cámaras)
  17 DRON (roumod)              19 IPHONE 14 / 20 (RETO AL SABOR / S22) / 21 (S23) (celulares)
"""
from django.core.management.base import BaseCommand
from django.db import transaction

from core.models import Sims, SubUbicacion

LA_PAZ = 1
PROV = {"ENTEL": 1, "TIGO": 2}

# (device_pk, fk_attr, ubicacion, proveedor, instancia, plan, sim_codigo)
ROWS = [
    # MOCHILA LIVE U (pk12)
    (12, "id_moch_id", "SLOT 1", "TIGO", "74161336", "BOLSA SIMPLE LTE FF100", "8959103000772759572"),
    (12, "id_moch_id", "SLOT 5", "TIGO", "74161335", "BOLSA SIMPLE LTE FF100", "8959103000836791785"),
    (12, "id_moch_id", "SLOT 2", "TIGO", "62239517", "BOLSA SIMPLE LTE FF250", "8959103000800612868"),
    (12, "id_moch_id", "SLOT 3", "TIGO", "62239431", "BOLSA SIMPLE LTE FF250", "8959103000800612587"),
    (12, "id_moch_id", "SLOT 6", "ENTEL", "72037532", "GIGAPLAN", "8959102052349675568"),
    (12, "id_moch_id", "SLOT 8", "ENTEL", "72047628", "GIGAPLAN", "8959102052349675574"),
    (12, "id_moch_id", "SLOT 4", "ENTEL", "72049301", "GIGAPLAN", "8959102052349675584"),
    (12, "id_moch_id", "SLOT 7", "ENTEL", "72053417", "GIGAPLAN", "8959102052349675592"),
    # MOCHILA AVIWEST (pk13)
    (13, "id_moch_id", "SLOT 8", "ENTEL", "71630548", "GIGAPLAN", "8959102052341739529"),
    (13, "id_moch_id", "SLOT 1", "ENTEL", "72047705", "GIGAPLAN", "8959102052349675618"),
    (13, "id_moch_id", "SLOT 7", "ENTEL", "72024945", "GIGAPLAN", "8959102052349675626"),
    (13, "id_moch_id", "SLOT 5", "ENTEL", "72031458", "GIGAPLAN", "8959102052349675634"),
    (13, "id_moch_id", "SLOT 3", "TIGO", "69001795", "BOLSA SIMPLE LTE FF200", "8959103000633544668"),
    (13, "id_moch_id", "SLOT 4", "TIGO", "69001788", "BOLSA SIMPLE LTE FF200", "8959103000633544635"),
    (13, "id_moch_id", "SLOT 6", "TIGO", "78515873", "BOLSA SIMPLE LTE FF200", "8959103000633544650"),
    (13, "id_moch_id", "SLOT 2", "TIGO", "78515874", "BOLSA SIMPLE LTE FF200", "8959103000633544643"),
    (13, "id_moch_id", "MODEM WiFi NEGRO AVIWEST", "ENTEL", "72064806", "GIGA PLAN 180", "8959102122499391421"),
    # CAMARA SONY 1 (pk14)
    (14, "id_cam_id", "MODEM 1", "ENTEL", "68878710", "4G LTE-240", "8959102061400335855"),
    (14, "id_cam_id", "TIGO 1", "TIGO", "69017288", "BOLSA SIMPLE LTE FF100", "8959103000424702186"),
    # CAMARA SONY 2 (pk15)
    (15, "id_cam_id", "MODEM 2", "ENTEL", "68878729", "4G LTE-240", "8959102061400335871"),
    (15, "id_cam_id", "TIGO 2", "TIGO", "74161337", "BOLSA SIMPLE LTE FF100", "8959103000633544320"),
    # CAMARA Z90 (pk16)
    (16, "id_cam_id", "MODEM WiFi ZTE", "TIGO", "75549376", "BOLSA SIMPLE LTE FF100", "8959103000772759481"),
    (16, "id_cam_id", "MODEM WiFi NEGRO LIVE U", "ENTEL", "72064727", "GIGA PLAN 180", "8959102122499391413"),
    # DRON (pk17, roumod)
    (17, "id_roumod_id", "MODEM DRON", "TIGO", "62187737", "BOLSA SIMPLE LTE FF75", "8959103000772759549"),
    # CELULARES
    (20, "id_cel_id", "ROUTER NETGEAR 01", "ENTEL", "72048926", "GIGAPLAN", "8959102052349675600"),
    (19, "id_cel_id", "MODEM INTERNO", "TIGO", "62191054", "EMPRESA PLUS 120", "esim"),
    (20, "id_cel_id", "SAMSUNG S22 RETO AL SABOR", "TIGO", "62236050", "BOLSA SIMPLE LTE FF400", ""),
    (21, "id_cel_id", "SAMSUNG S23 RAUL MIRANDA", "TIGO", "62191042", "Empresa 120", ""),
]

ALL_FK = ("id_moch_id", "id_cam_id", "id_cel_id", "id_roumod_id")


class Command(BaseCommand):
    help = "Importa/actualiza las líneas SIM de La Paz desde la planilla."

    @transaction.atomic
    def handle(self, *args, **options):
        creadas = actualizadas = subs_nuevas = 0
        for device_pk, fk, ubic, prov, instancia, plan, codigo in ROWS:
            sub, sub_created = SubUbicacion.objects.get_or_create(
                dispositivo_id=device_pk, nombre=ubic, defaults={"activo": True},
            )
            subs_nuevas += int(sub_created)

            defaults = {
                "region_id": LA_PAZ,
                "proveedor_id": PROV[prov],
                "plan": plan,
                "sububicacion": sub,
                "activo": True,
                **{f: None for f in ALL_FK},  # una SIM, un dispositivo
            }
            defaults[fk] = device_pk
            if codigo:  # no pisar el código existente si la planilla viene vacía
                defaults["sim_codigo"] = codigo

            _, created = Sims.objects.update_or_create(instancia=instancia, defaults=defaults)
            creadas += int(created)
            actualizadas += int(not created)

        self.stdout.write(self.style.SUCCESS(
            f"Listo. SIMs creadas: {creadas} | actualizadas: {actualizadas} | "
            f"sub-ubicaciones nuevas: {subs_nuevas} (total filas: {len(ROWS)})"
        ))
