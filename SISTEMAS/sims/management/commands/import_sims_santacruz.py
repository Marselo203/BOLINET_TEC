"""
Importa/actualiza las líneas SIM de Santa Cruz (región 2) según la planilla
"DATOS SIM - SANTA CRUZ". Idempotente: upsert por `instancia`.

Equipos (se reutilizan por pk):
   3 MOCHILA LIVE U SOLO / 4 MOCHILA AVIWEST (mochilas)
   5 CAMARA SONY - MODEM HUAWEI (cámara)        8 MODEM PORTATIL (roumod)
   2 S24 - MI GRAN SUEÑO / 6 S24 - PRENSA / 7 S20+ PRENSA (celulares)
"""
from django.core.management.base import BaseCommand
from django.db import transaction

from core.models import Sims, SubUbicacion

SANTA_CRUZ = 2
PROV = {"ENTEL": 1, "TIGO": 2}

# (device_pk, fk_attr, ubicacion, proveedor, instancia, plan, sim_codigo)
ROWS = [
    # MOCHILA LIVE U SOLO (pk3)
    (3, "id_moch_id", "MODEM 1", "ENTEL", "71646384", "APLAN 180 Bs.180/ILIMITADO", "8959102122499393179"),
    (3, "id_moch_id", "MODEM 2", "TIGO", "69001418", "EMPRESA 165/Bs 165 ILIMITADO", "8959103000289955069"),
    (3, "id_moch_id", "MODEM 3", "TIGO", "75549388", "EMPRESA 165/Bs 165 ILIMITADO", ""),
    (3, "id_moch_id", "MODEM 4", "ENTEL", "67896632", "GIGAPLAN", ""),
    # MOCHILA AVIWEST (pk4)
    (4, "id_moch_id", "SLOT 1", "ENTEL", "71646378", "APLAN 180 Bs.180/ILIMITADO", "8959102122499393211"),
    (4, "id_moch_id", "SLOT 2", "TIGO", "77608257", "EMPRESA 165/Bs 165 ILIMITADO", "8959103000633544778"),
    (4, "id_moch_id", "SLOT 3", "TIGO", "69001796", "BOLSA SIMPLE LTE FF250", "8959103000610867207"),
    (4, "id_moch_id", "SLOT 4", "ENTEL", "71646390", "APLAN 180 Bs.180/ILIMITADO", "8959102122499393197"),
    # CAMARA SONY 776 -> pk5
    (5, "id_cam_id", "MODEM HUAWEI", "ENTEL", "71646434", "APLAN 180 Bs.180/ILIMITADO", "8959102122499393229"),
    # CELULAR S24 (PRENSA) -> pk6
    (6, "id_cel_id", "SAMSUNG S24 - PRENSA", "TIGO", "75548100", "EMPRESA 165", ""),
    # CELULAR S20+ -> pk7
    (7, "id_cel_id", "SAMSUNG S20+ PRENSA", "ENTEL", "69001806", "EMPRESA PLUS 100", "8959103000610867215"),
    # MODEM (portatil) -> roumod pk8
    (8, "id_roumod_id", "MODEM PORTATIL", "ENTEL", "71646398", "APLAN 180 Bs.180/ILIMITADO", "8959102122499393195"),
    # CELULAR S24 (MI GRAN SUEÑO) -> pk2
    (2, "id_cel_id", "SAMSUNG S24 - MI GRAN SUEÑO", "TIGO", "62236055", "BOLSA SIMPLE LTE FF400", ""),
]

ALL_FK = ("id_moch_id", "id_cam_id", "id_cel_id", "id_roumod_id")


class Command(BaseCommand):
    help = "Importa/actualiza las líneas SIM de Santa Cruz desde la planilla."

    @transaction.atomic
    def handle(self, *args, **options):
        creadas = actualizadas = subs_nuevas = 0
        for device_pk, fk, ubic, prov, instancia, plan, codigo in ROWS:
            sub, sub_created = SubUbicacion.objects.get_or_create(
                dispositivo_id=device_pk, nombre=ubic, defaults={"activo": True},
            )
            subs_nuevas += int(sub_created)

            defaults = {
                "region_id": SANTA_CRUZ,
                "proveedor_id": PROV[prov],
                "sububicacion": sub,
                "activo": True,
                **{f: None for f in ALL_FK},  # una SIM, un dispositivo
            }
            defaults[fk] = device_pk
            if plan:
                defaults["plan"] = plan
            if codigo:  # no pisar el código existente si la planilla viene vacía
                defaults["sim_codigo"] = codigo

            _, created = Sims.objects.update_or_create(instancia=instancia, defaults=defaults)
            creadas += int(created)
            actualizadas += int(not created)

        self.stdout.write(self.style.SUCCESS(
            f"Listo. SIMs creadas: {creadas} | actualizadas: {actualizadas} | "
            f"sub-ubicaciones nuevas: {subs_nuevas} (total filas: {len(ROWS)})"
        ))
