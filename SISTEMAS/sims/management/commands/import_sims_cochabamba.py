"""
Importa/actualiza las líneas SIM de Cochabamba (región 3) según la planilla
"DATOS SIM COCHABAMBA". Idempotente: upsert por `instancia`.

Equipos (ya existen, se reutilizan por pk):
   9 MOCHILA LIVE U SOLO PRO (mochila)
  10 CELULAR A33-PRENSA / 11 CELULAR X678 - PRENSA (celulares)
"""
from django.core.management.base import BaseCommand
from django.db import transaction

from core.models import Sims, SubUbicacion

COCHABAMBA = 3
PROV = {"ENTEL": 1, "TIGO": 2}

# (device_pk, fk_attr, ubicacion, proveedor, instancia, plan, sim_codigo)
ROWS = [
    ( 9, "id_moch_id", "MODEM 1", "TIGO", "74161334", "BOLSA SIMPLE LTE FF400", "895910300063354"),
    ( 9, "id_moch_id", "MODEM 2", "ENTEL", "71223216", "GIGAPLAN", "8959102122499391405"),
    ( 9, "id_moch_id", "MODEM 3", "ENTEL", "71629193", "GIGAPLAN", "8959102052341739537"),
    ( 9, "id_moch_id", "MODEM 4", "ENTEL", "71225719", "GIGAPLAN", "8959102061400177612"),
    ( 9, "id_moch_id", "ROUTER NETGEAR 02", "TIGO", "62239485", "BOLSA SIMPLE LTE FF250", "8959103000800612579"),
    (10, "id_cel_id", "SAMSUNG A33", "TIGO", "76616827", "", ""),
    (11, "id_cel_id", "INFINIX X678B", "TIGO", "75678132", "", ""),
]

ALL_FK = ("id_moch_id", "id_cam_id", "id_cel_id", "id_roumod_id")


class Command(BaseCommand):
    help = "Importa/actualiza las líneas SIM de Cochabamba desde la planilla."

    @transaction.atomic
    def handle(self, *args, **options):
        creadas = actualizadas = subs_nuevas = 0
        for device_pk, fk, ubic, prov, instancia, plan, codigo in ROWS:
            sub, sub_created = SubUbicacion.objects.get_or_create(
                dispositivo_id=device_pk, nombre=ubic, defaults={"activo": True},
            )
            subs_nuevas += int(sub_created)

            defaults = {
                "region_id": COCHABAMBA,
                "proveedor_id": PROV[prov],
                "sububicacion": sub,
                "activo": True,
                **{f: None for f in ALL_FK},  # una SIM, un dispositivo
            }
            defaults[fk] = device_pk
            if plan:    # no pisar plan/código si la planilla viene vacía
                defaults["plan"] = plan
            if codigo:
                defaults["sim_codigo"] = codigo

            _, created = Sims.objects.update_or_create(instancia=instancia, defaults=defaults)
            creadas += int(created)
            actualizadas += int(not created)

        self.stdout.write(self.style.SUCCESS(
            f"Listo. SIMs creadas: {creadas} | actualizadas: {actualizadas} | "
            f"sub-ubicaciones nuevas: {subs_nuevas} (total filas: {len(ROWS)})"
        ))
