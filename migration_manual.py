# generate_migration_fixed.py
import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
django.setup()

def generate_migration_sql():
    tables = [
        'pcs', 'accesorio', 'tablets', 'switches', 'routers', 
        'lector_lto', 'en_de_coder', 'impresoras'
    ]
    
    migration_template = '''
# core/migrations/0002_add_user_audit_fields.py
from django.db import migrations

class Migration(migrations.Migration):

    dependencies = [
        ('core', '0001_initial'),
    ]

    operations = [
{operations}
    ]
'''
    
    operation_template = '''        migrations.RunSQL(
            """
            DO $$ 
            BEGIN
                -- created_by_id
                IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                              WHERE table_name='{table_name}' AND column_name='created_by_id') THEN
                    ALTER TABLE {table_name} ADD COLUMN created_by_id INTEGER REFERENCES auth_user(id) DEFERRABLE INITIALLY DEFERRED NULL;
                    CREATE INDEX IF NOT EXISTS {table_name}_created_by_id_idx ON {table_name}(created_by_id);
                END IF;
                
                -- updated_by_id
                IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                              WHERE table_name='{table_name}' AND column_name='updated_by_id') THEN
                    ALTER TABLE {table_name} ADD COLUMN updated_by_id INTEGER REFERENCES auth_user(id) DEFERRABLE INITIALLY DEFERRED NULL;
                    CREATE INDEX IF NOT EXISTS {table_name}_updated_by_id_idx ON {table_name}(updated_by_id);
                END IF;
            END $$;
            """,
            reverse_sql="""
            ALTER TABLE {table_name} DROP COLUMN IF EXISTS created_by_id;
            ALTER TABLE {table_name} DROP COLUMN IF EXISTS updated_by_id;
            DROP INDEX IF EXISTS {table_name}_created_by_id_idx;
            DROP INDEX IF EXISTS {table_name}_updated_by_id_idx;
            """
        ),'''
    
    operations = []
    for table in tables:
        operations.append(operation_template.format(table_name=table))
    
    migration_content = migration_template.format(operations='\n'.join(operations))
    
    # Eliminar la última coma extra
    migration_content = migration_content.replace(',\n    ]', '\n    ]')
    
    with open('core/migrations/0002_add_user_audit_fields.py', 'w') as f:
        f.write(migration_content)
    
    print("✅ Migración generada: core/migrations/0002_add_user_audit_fields.py")

if __name__ == "__main__":
    generate_migration_sql()