import os
import sys
import pandas as pd
import django
import math
import json
from datetime import datetime

sys.path.append(os.path.join(os.path.dirname(__file__), 'SISTEMAS'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
django.setup()

from core.models import PC, Regiones, Area
from inventario.models import Componente, CategoriaComponente
from django.db import transaction

file_path = "SISTEMAS/INVENTARIO SISTEMAS 2025 V2 2026.ods"
xl = pd.ExcelFile(file_path, engine="odf")

sheet_mapping = {
    "INVENTARIO CBBA": "COCHABAMBA",
    "INVENTARIO SCZ": "SANTA CRUZ",
}

def clean_val(val):
    if pd.isna(val) or str(val).strip() == '' or str(val).lower() == 'nan':
        return None
    return str(val).strip()

@transaction.atomic
def run_import():
    for sheet_name in xl.sheet_names:
        region_name = sheet_mapping.get(sheet_name)
        if not region_name:
            print(f"Skipping sheet {sheet_name}")
            continue
            
        region = Regiones.objects.filter(nombre__iexact=region_name).first()
        if not region:
            print(f"Region {region_name} not found!")
            continue

        df = xl.parse(sheet_name)
        df.columns = [str(c).strip().upper() for c in df.columns]
        
        # Mapping
        col_area = next((c for c in df.columns if c in ["ARÉA", "AREA"]), None)
        col_equipo = next((c for c in df.columns if "NOMBRE DE EQUIPO" in c or "NOMBRE DEL EQUIPO" in c), None)
        col_desc = next((c for c in df.columns if "DESCRIPCIÓN" in c or "DESCRIPCION" in c), None)
        col_marca = "MARCA" if "MARCA" in df.columns else None
        col_modelo = "MODELO" if "MODELO" in df.columns else None
        col_serie = "SERIE" if "SERIE" in df.columns else None
        col_proc = "PROCESADOR" if "PROCESADOR" in df.columns else None
        col_ram = next((c for c in df.columns if "MEMORIA" in c and "RAM" in c), None)
        col_disco = next((c for c in df.columns if "DISCO" in c), None)
        col_estado = "ESTADO" if "ESTADO" in df.columns else None
        col_categoria = "CATEGORIA" if "CATEGORIA" in df.columns else None
        col_so = next((c for c in df.columns if "SISTEMA OPERATIVO" in c), None)
        col_office = "OFFICE" if "OFFICE" in df.columns else None
        col_renovar = next((c for c in df.columns if "RENOVAR" in c), None)
        col_antivirus = "ANTIVIRUS" if "ANTIVIRUS" in df.columns else None
        col_disponible = "DISPONIBLE" if "DISPONIBLE" in df.columns else None
        col_qr = "CODIGO QR" if "CODIGO QR" in df.columns else None
        col_fecha_compra = "FECHA DE COMPRA" if "FECHA DE COMPRA" in df.columns else None
        col_precio = "PRECIO" if "PRECIO" in df.columns else None
        col_red = "RED" if "RED" in df.columns else None
        col_observ = next((c for c in df.columns if "OBSERVACIONES (HISTORIAL)" in c or "RENOVACIONES HISTORIAL" in c or "OBSERVACIONES" in c), None)

        for idx, row in df.iterrows():
            area_name = clean_val(row[col_area]) if col_area else None
            equipo_name = clean_val(row[col_equipo]) if col_equipo else None
            
            if not equipo_name:
                continue

            area_obj = None
            if area_name:
                area_obj, _ = Area.objects.get_or_create(nombre=area_name.upper())

            desc = clean_val(row[col_desc]) if col_desc else ""
            if desc is None: desc = ""
            marca = clean_val(row[col_marca]) if col_marca else ""
            modelo = clean_val(row[col_modelo]) if col_modelo else ""
            serie = clean_val(row[col_serie]) if col_serie else ""
            red = clean_val(row[col_red]) if col_red else ""
            precio = clean_val(row[col_precio]) if col_precio else ""
            observ = clean_val(row[col_observ]) if col_observ else ""
            
            extra_desc = []
            if marca: extra_desc.append(f"Marca: {marca}")
            if modelo: extra_desc.append(f"Modelo: {modelo}")
            if serie: extra_desc.append(f"Serie: {serie}")
            if red: extra_desc.append(f"Red: {red}")
            if precio: extra_desc.append(f"Precio: {precio}")
            if observ: extra_desc.append(f"Obs: {observ}")
            
            full_desc = desc
            if extra_desc:
                full_desc += " | " + " | ".join(extra_desc)
                
            ram_val = clean_val(row[col_ram]) if col_ram else None
            disco_val = clean_val(row[col_disco]) if col_disco else None
            so_val = clean_val(row[col_so]) if col_so else None
            office_val = clean_val(row[col_office]) if col_office else None
            
            fecha_val = None
            if col_fecha_compra:
                f_val = row[col_fecha_compra]
                if pd.notna(f_val):
                    try:
                        if isinstance(f_val, datetime):
                            fecha_val = f_val.date()
                        elif isinstance(f_val, str) and len(f_val.strip()) == 4 and f_val.strip().isdigit():
                            fecha_val = datetime(int(f_val.strip()), 1, 1).date()
                        else:
                            fecha_val = pd.to_datetime(f_val).date()
                    except Exception as e:
                        print(f"Could not parse date: {f_val}")
                        full_desc += f" | Fecha Compra Original: {f_val}"
            
            pc_data = {
                "nombre": equipo_name,
                "region": region,
                "area": area_obj,
                "descripcion": full_desc[:1000] if len(full_desc)>1000 else full_desc,
                "procesador": clean_val(row[col_proc]) if col_proc else None,
                "rams": [ram_val] if ram_val else [],
                "rom": [disco_val] if disco_val else [],
                "so": so_val,
                "software_dedicado": [office_val] if office_val else [],
                "estado": clean_val(row[col_estado]) if col_estado else None,
                "categoria": clean_val(row[col_categoria]) if col_categoria else None,
                "renovacion": clean_val(row[col_renovar]) if col_renovar else None,
                "comprado_en": fecha_val
            }
            
            qr_val = clean_val(row[col_qr]) if col_qr else None
            if qr_val:
                original_qr = qr_val
                counter = 1
                while PC.objects.filter(codigo_qr=qr_val).exists():
                    qr_val = f"{original_qr}_{counter}"
                    counter += 1
            pc_data["codigo_qr"] = qr_val
            
            anti_val = clean_val(row[col_antivirus]) if col_antivirus else None
            if anti_val and str(anti_val).upper() == "SI":
                pc_data["antivirus"] = True
            
            disp_val = clean_val(row[col_disponible]) if col_disponible else None
            if disp_val and "NO" in str(disp_val).upper():
                pc_data["disponibilidad"] = False
            else:
                pc_data["disponibilidad"] = True
                
            pc = PC.objects.create(**pc_data)
            
            # Now handle components
            component_cols = {
                "MONITORES": "Monitor",
                "TECLADOS": "Teclado",
                "TECLADO": "Teclado",
                "IMPRESORA": "Impresora",
                "IPRESORA": "Impresora",
                "MOUSE": "Mouse",
                "TARJETAS": "Tarjeta",
                "ACCESORIO 1": "Accesorio",
                "ACCESORIO 2": "Accesorio",
                "ACCESORIO 3": "Accesorio"
            }
            
            for c_col, cat_name in component_cols.items():
                if c_col in df.columns:
                    c_val = clean_val(row[c_col])
                    if c_val:
                        categoria_obj, _ = CategoriaComponente.objects.get_or_create(nombre=cat_name)
                        Componente.objects.create(
                            pc=pc,
                            categoria=categoria_obj,
                            nombre=c_val,
                            disponibilidad="En uso",
                        )
    print("Import successful!")

if __name__ == "__main__":
    run_import()
