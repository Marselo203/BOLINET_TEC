from django.core.management.base import BaseCommand
from django.db import transaction
from core.models import Responsables # Reemplaza por el nombre de tu app

class Command(BaseCommand):
    help = 'Estandariza a mayúsculas y elimina duplicados priorizando el registro con más datos.'

    def handle(self, *args, **kwargs):
        self.stdout.write('Iniciando proceso de estandarización y limpieza inteligente...')

        with transaction.atomic():
            all_responsables = Responsables.objects.all()
            
            # Diccionario para agrupar los registros por nombre normalizado
            # Ejemplo de clave: ('CHURA', 'LUISA', 'MARIA', 'RAMOS')
            grupos = {}

            for responsable in all_responsables:
                # 1. Obtenemos el nombre en mayúsculas
                nombre_upper = responsable.nombre.strip().upper() if responsable.nombre else ""
                
                # 2. Normalizamos dividiendo en palabras y ordenando alfabéticamente
                if nombre_upper:
                    nombre_normalizado = tuple(sorted(nombre_upper.split()))
                else:
                    # Si no tiene nombre registrado, le damos una clave única para no mezclar vacíos
                    nombre_normalizado = (f"SIN_NOMBRE_{responsable.id_responsable}",)

                if nombre_normalizado not in grupos:
                    grupos[nombre_normalizado] = []
                grupos[nombre_normalizado].append(responsable)

            ids_a_eliminar = []
            registros_a_actualizar = []

            for nombre_normalizado, registros in grupos.items():
                if len(registros) == 1:
                    # No es un duplicado, solo preparamos para estandarizar a mayúsculas
                    responsable = registros[0]
                    responsable.nombre = responsable.nombre.strip().upper() if responsable.nombre else None
                    responsable.area = responsable.area.strip().upper() if responsable.area else None
                    registros_a_actualizar.append(responsable)
                else:
                    # ¡HAY DUPLICADOS! (Como el caso del ID 123 y 200)
                    
                    # 3. Función para darle un "puntaje" a cada registro según cuánta info tiene
                    def calcular_puntaje(r):
                        puntaje = 0
                        if r.region_id: puntaje += 1
                        if r.cedula: puntaje += 1
                        if r.cargo: puntaje += 1
                        if r.area: puntaje += 1
                        return puntaje

                    # 4. Ordenamos los registros de mayor a menor puntaje
                    # Si empatan en puntaje, desempatamos priorizando el ID más alto (el más reciente)
                    registros_ordenados = sorted(
                        registros, 
                        key=lambda r: (calcular_puntaje(r), r.id_responsable), 
                        reverse=True
                    )

                    # 5. El "ganador" es el primero de la lista ordenada (el que tiene más datos, ej. ID 200)
                    ganador = registros_ordenados[0]
                    
                    # Estandarizamos al ganador a mayúsculas
                    ganador.nombre = ganador.nombre.strip().upper() if ganador.nombre else None
                    ganador.area = ganador.area.strip().upper() if ganador.area else None
                    registros_a_actualizar.append(ganador)

                    # 6. Los "perdedores" (incompletos, ej. ID 123) van a la lista de eliminación
                    perdedores = registros_ordenados[1:]
                    for perdedor in perdedores:
                        ids_a_eliminar.append(perdedor.id_responsable)

            # Ejecutamos los cambios en la base de datos de forma masiva
            if ids_a_eliminar:
                eliminados, _ = Responsables.objects.filter(id_responsable__in=ids_a_eliminar).delete()
                self.stdout.write(self.style.WARNING(f'Se eliminaron {eliminados} registros incompletos/duplicados.'))
            else:
                self.stdout.write(self.style.SUCCESS('No se encontraron registros duplicados.'))

            if registros_a_actualizar:
                Responsables.objects.bulk_update(registros_a_actualizar, ['nombre', 'area'])
                self.stdout.write(self.style.SUCCESS(f'Se estandarizaron {len(registros_a_actualizar)} registros a mayúsculas.'))
            else:
                self.stdout.write(self.style.SUCCESS('No hubo registros para actualizar.'))

        self.stdout.write(self.style.SUCCESS('Proceso finalizado correctamente.'))