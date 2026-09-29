import re

with open('/home/bvodev/Escritorio/DESARROLLO/BOLINET_TEC/SISTEMAS/sims/scraperAXS.py', 'r', encoding='utf-8') as f:
    content = f.read()

# Replace core.models import to include ConsumoStarlink instead of Sims (or keep both)
content = content.replace("from core.models import Sims", "from core.models import Sims, ConsumoStarlink")

# Replace save_consumo_axs implementation
new_save = """def save_consumo_axs(consumo_data, scraper_log=None):
    now_utc = timezone.now()
    now_local = timezone.localtime(now_utc)
    fecha = now_local.date()
    hora = now_local.time().replace(tzinfo=None)
    
    user_id = get_system_user_id()
    
    consumo_actual = consumo_data['consumo']
    limite = consumo_data['total']
    
    # Calcular el consumo diario restando del ultimo registro
    ultimo_registro = ConsumoStarlink.objects.order_by('-fecha', '-hora').first()
    
    consumo_diario = 0.0
    if ultimo_registro:
        diferencia = consumo_actual - ultimo_registro.consumo_acumulado
        if diferencia >= 0:
            consumo_diario = diferencia
        else:
            # Si el consumo actual es menor, significa que se reinicio el ciclo mensual
            consumo_diario = consumo_actual
    else:
        consumo_diario = consumo_actual
        
    # Guardar usando ORM (mas seguro y facil)
    nuevo_consumo = ConsumoStarlink(
        fecha=fecha,
        hora=hora,
        consumo_acumulado=consumo_actual,
        consumo_diario=consumo_diario,
        limite=limite,
        created_at=now_utc,
        updated_at=now_utc,
        created_by_id=user_id,
        updated_by_id=user_id
    )
    nuevo_consumo.save()
    
    msg = f"Guardado consumo antena Starlink: {consumo_diario:.2f} {consumo_data['unidad']} hoy. Acumulado: {consumo_actual} / {limite} {consumo_data['unidad']}."
    logger.info(msg)
    if scraper_log:
        scraper_log.log_step(f"Starlink", msg)"""

content = re.sub(r'def save_consumo_axs\(.*?(?=def run_axs)', new_save + '\n\n', content, flags=re.DOTALL)

# Replace the part inside run_axs that calls save_consumo_axs
# Old: 
#             sims_axs = Sims.objects.filter(proveedor__nombre__icontains='AXS', activo=True)
#             if sims_axs.exists():
#                 for sim in sims_axs:
#                     save_consumo_axs(sim.id_sims, data, scraper_log)
#             else:
#                 scraper_log.log_step("Aviso", "No se encontraron SIMs activas de AXS en la base de datos para asignar el consumo.", level="WARNING")
# New:
#             save_consumo_axs(data, scraper_log)

new_call = """            save_consumo_axs(data, scraper_log)"""

content = re.sub(
    r'            # Obtener las SIMs de AXS.*?level="WARNING"\)', 
    new_call, 
    content, 
    flags=re.DOTALL
)

with open('/home/bvodev/Escritorio/DESARROLLO/BOLINET_TEC/SISTEMAS/sims/scraperAXS.py', 'w', encoding='utf-8') as f:
    f.write(content)
print("Updated scraperAXS.py")
