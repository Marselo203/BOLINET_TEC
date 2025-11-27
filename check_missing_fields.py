# check_missing_fields.py
import os
import django
from django.db import connection

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
django.setup()

def check_table_columns(table_name, expected_columns):
    """Verifica qué columnas faltan en una tabla"""
    with connection.cursor() as cursor:
        cursor.execute(f"""
            SELECT column_name, data_type, is_nullable 
            FROM information_schema.columns 
            WHERE table_name = '{table_name}'
            ORDER BY ordinal_position;
        """)
        existing_columns = {row[0] for row in cursor.fetchall()}
        
        missing_columns = []
        for col in expected_columns:
            if col not in existing_columns:
                missing_columns.append(col)
        
        print(f"\n📊 Tabla: {table_name}")
        print(f"✅ Columnas existentes: {len(existing_columns)}")
        print(f"❌ Columnas faltantes: {missing_columns}")
        
        return missing_columns

# Campos de auditoría que deberían existir
audit_fields = ['created_at', 'updated_at', 'created_by_id', 'updated_by_id', 'is_deleted']

# Verificar tablas específicas
tables_to_check = ['pcs', 'accesorio', 'tablets', 'switches', 'routers', 'lector_lto', 'en_de_coder', 'impresoras']

all_missing = {}
for table in tables_to_check:
    missing = check_table_columns(table, audit_fields)
    if missing:
        all_missing[table] = missing

print(f"\n🎯 RESUMEN: {len(all_missing)} tablas necesitan actualización")
for table, missing in all_missing.items():
    print(f"   {table}: {missing}")# check_missing_fields.py
import os
import django
from django.db import connection

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
django.setup()

def check_table_columns(table_name, expected_columns):
    """Verifica qué columnas faltan en una tabla"""
    with connection.cursor() as cursor:
        cursor.execute(f"""
            SELECT column_name, data_type, is_nullable 
            FROM information_schema.columns 
            WHERE table_name = '{table_name}'
            ORDER BY ordinal_position;
        """)
        existing_columns = {row[0] for row in cursor.fetchall()}
        
        missing_columns = []
        for col in expected_columns:
            if col not in existing_columns:
                missing_columns.append(col)
        
        print(f"\n📊 Tabla: {table_name}")
        print(f"✅ Columnas existentes: {len(existing_columns)}")
        print(f"❌ Columnas faltantes: {missing_columns}")
        
        return missing_columns

# Campos de auditoría que deberían existir
audit_fields = ['created_at', 'updated_at', 'created_by_id', 'updated_by_id', 'is_deleted']

# Verificar tablas específicas
tables_to_check = ['pcs', 'accesorio', 'tablets', 'switches', 'routers', 'lector_lto', 'en_de_coder', 'impresoras']

all_missing = {}
for table in tables_to_check:
    missing = check_table_columns(table, audit_fields)
    if missing:
        all_missing[table] = missing

print(f"\n🎯 RESUMEN: {len(all_missing)} tablas necesitan actualización")
for table, missing in all_missing.items():
    print(f"   {table}: {missing}")