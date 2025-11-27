import pandas as pd

def procesar_inventario():
    # Ruta del archivo
    file_path = "INVENTARIO SISTEMAS 2023v6.xlsx"
    
    # Cargar hoja específica
    df = pd.read_excel(file_path, sheet_name="INVENTARIO LPZV1")
    
    # Identificar automáticamente la columna que contiene "Almacen Sistemas"
    columna_almacen = None
    for col in df.columns:
        if df[col].astype(str).str.contains('Almacen Sistemas', case=False, na=False).any():
            columna_almacen = col
            break
    
    if columna_almacen is None:
        print("⚠️ No se encontró la columna con 'Almacen Sistemas'. Revisa el archivo.")
        return
    
    print(f"✅ Columna identificada para validación: {columna_almacen}")
    
    # Crear columnas para cada tipo de componente (optimizado para Tableau)
    componentes_tableau = [
        'Mouses', 'Teclados', 'Monitores', 'Impresoras',
        'Accesorio_1', 'Accesorio_2', 'Accesorio_3'
    ]
    for componente in componentes_tableau:
        if componente not in df.columns:
            df[componente] = ""
    
    # Diccionario mejorado para mapear palabras clave con sus columnas
    keywords_componentes = {
        # Componentes específicos
        'mouse': 'Mouses',
        'teclado': 'Teclados', 
        'keyboard': 'Teclados',
        'monitor': 'Monitores',
        'pantalla': 'Monitores',
        'impresora': 'Impresoras',
        'printer': 'Impresoras',
        'print': 'Impresoras',
        
        # Accesorios que irán en las columnas Accesorio_1, Accesorio_2, Accesorio_3
        'scanner': 'ACCESORIO',
        'escáner': 'ACCESORIO',
        'audifono': 'ACCESORIO',
        'auricular': 'ACCESORIO',
        'headset': 'ACCESORIO',
        'parlante': 'ACCESORIO',
        'altavoz': 'ACCESORIO',
        'speaker': 'ACCESORIO',
        'lector de memoria': 'ACCESORIO',
        'lector sd': 'ACCESORIO',
        'lector tarjeta': 'ACCESORIO',
        'hub usb': 'ACCESORIO',
        'concentrador usb': 'ACCESORIO',
        'docking station': 'ACCESORIO',
        'base acoplamiento': 'ACCESORIO',
        'webcam': 'ACCESORIO',
        'cámara web': 'ACCESORIO',
        'micrófono': 'ACCESORIO',
        'microfono': 'ACCESORIO',
        'ups': 'ACCESORIO',
        'regulador': 'ACCESORIO',
        'accesorio': 'ACCESORIO'
    }
    
    # Identificar equipos principales
    equipos_principales = []
    for index, row in df.iterrows():
        descripcion = str(row["Descripcion"]).lower() if pd.notna(row["Descripcion"]) else ""
        es_almacen = str(row[columna_almacen]).strip().lower() == "almacen sistemas"
        
        # Es equipo principal si NO es almacén y NO es un componente periférico
        es_periferico = any(keyword in descripcion for keyword in keywords_componentes.keys())
        if not es_almacen and not es_periferico:
            equipos_principales.append(index)
    
    print(f"🔍 Encontrados {len(equipos_principales)} equipos principales")
    
    # Procesar cada equipo principal y sus componentes
    for i, equipo_index in enumerate(equipos_principales):
        equipo_row = df.loc[equipo_index]
        nombre_equipo = str(equipo_row["Nombre del Equipo"]).strip() if pd.notna(equipo_row["Nombre del Equipo"]) else ""
        
        if not nombre_equipo:
            continue
            
        print(f"🖥️ Procesando equipo {i+1}/{len(equipos_principales)}: {nombre_equipo}")
        
        # Contadores para accesorios
        contador_accesorios = 1
        accesorios_asignados = []
        
        # Buscar componentes asociados a este equipo
        next_index = equipo_index + 1
        
        while next_index < len(df) and next_index not in equipos_principales:
            componente_row = df.loc[next_index]
            descripcion = str(componente_row["Descripcion"]).lower() if pd.notna(componente_row["Descripcion"]) else ""
            es_almacen = str(componente_row[columna_almacen]).strip().lower() == "almacen sistemas"
            
            if not es_almacen:
                # Verificar si es un componente
                for keyword, tipo_columna in keywords_componentes.items():
                    if keyword in descripcion:
                        datos_texto = f"{componente_row['Descripcion']} | Marca: {componente_row['Marca']} | Modelo: {componente_row['Modelo']} | Serie: {componente_row['Serie']}"
                        
                        if tipo_columna == 'ACCESORIO':
                            # Asignar a la siguiente columna de accesorio disponible
                            columna_accesorio = f'Accesorio_{contador_accesorios}'
                            if contador_accesorios <= 3:
                                if pd.isna(df.at[equipo_index, columna_accesorio]) or df.at[equipo_index, columna_accesorio] == "":
                                    df.at[equipo_index, columna_accesorio] = datos_texto
                                else:
                                    df.at[equipo_index, columna_accesorio] += " || " + datos_texto
                                contador_accesorios += 1
                                accesorios_asignados.append((columna_accesorio, datos_texto))
                        else:
                            # Componente específico (mouse, teclado, etc.)
                            if pd.isna(df.at[equipo_index, tipo_columna]) or df.at[equipo_index, tipo_columna] == "":
                                df.at[equipo_index, tipo_columna] = datos_texto
                            else:
                                df.at[equipo_index, tipo_columna] += " || " + datos_texto
                        break
            
            next_index += 1
        
        # Log de accesorios asignados para debugging
        if accesorios_asignados:
            print(f"   📦 Accesorios asignados: {len(accesorios_asignados)}")
    
    # Crear DataFrame consolidado (equipos principales + almacén)
    filas_a_mantener = equipos_principales.copy()
    
    # Mantener también las filas de Almacen Sistemas que no son componentes de equipos
    for index, row in df.iterrows():
        if index in equipos_principales:
            continue
            
        descripcion = str(row["Descripcion"]).lower() if pd.notna(row["Descripcion"]) else ""
        es_almacen = str(row[columna_almacen]).strip().lower() == "almacen sistemas"
        
        if es_almacen:
            # Verificar si es un equipo completo en almacén (no solo un componente)
            es_equipo_completo = not any(keyword in descripcion for keyword in [
                'mouse', 'teclado', 'monitor', 'impresora', 'scanner', 'audifono', 
                'parlante', 'lector', 'accesorio'
            ])
            if es_equipo_completo:
                filas_a_mantener.append(index)
    
    df_final = df.loc[filas_a_mantener].reset_index(drop=True)
    
    # Limpiar columnas vacías para Tableau
    for col in componentes_tableau:
        if df_final[col].isna().all() or (df_final[col] == "").all():
            df_final = df_final.drop(columns=[col])
    
    # Guardar el resultado
    output_path = "INVENTARIO_SISTEMAS_LPZ_TABLEAU_OPTIMIZED.xlsx"
    df_final.to_excel(output_path, index=False)
    
    # Generar reporte final
    print(f"\n✅ PROCESO COMPLETADO")
    print(f"📁 Archivo guardado como: {output_path}")
    print(f"📊 Resumen estadístico:")
    print(f"   - Total filas en archivo final: {len(df_final)}")
    print(f"   - Equipos principales procesados: {len(equipos_principales)}")
    
    # Contar componentes asignados
    for componente in ['Mouses', 'Teclados', 'Monitores', 'Impresoras', 'Accesorio_1', 'Accesorio_2', 'Accesorio_3']:
        if componente in df_final.columns:
            count = df_final[componente].astype(str).str.strip().ne('').sum()
            print(f"   - {componente} asignados: {count}")
    
    return df_final

# Ejecutar el proceso
if __name__ == "__main__":
    resultado = procesar_inventario()