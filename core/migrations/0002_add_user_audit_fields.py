
# core/migrations/0002_add_user_audit_fields.py
from django.db import migrations

class Migration(migrations.Migration):

    dependencies = [
        ('core', '0001_initial')
    ]

    operations = [
        migrations.RunSQL(
            """
            DO $$ 
            BEGIN
                -- created_by_id
                IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                              WHERE table_name='pcs' AND column_name='created_by_id') THEN
                    ALTER TABLE pcs ADD COLUMN created_by_id INTEGER REFERENCES auth_user(id) DEFERRABLE INITIALLY DEFERRED NULL;
                    CREATE INDEX IF NOT EXISTS pcs_created_by_id_idx ON pcs(created_by_id);
                END IF;
                
                -- updated_by_id
                IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                              WHERE table_name='pcs' AND column_name='updated_by_id') THEN
                    ALTER TABLE pcs ADD COLUMN updated_by_id INTEGER REFERENCES auth_user(id) DEFERRABLE INITIALLY DEFERRED NULL;
                    CREATE INDEX IF NOT EXISTS pcs_updated_by_id_idx ON pcs(updated_by_id);
                END IF;
            END $$;
            """,
            reverse_sql="""
            ALTER TABLE pcs DROP COLUMN IF EXISTS created_by_id;
            ALTER TABLE pcs DROP COLUMN IF EXISTS updated_by_id;
            DROP INDEX IF EXISTS pcs_created_by_id_idx;
            DROP INDEX IF EXISTS pcs_updated_by_id_idx;
            """
        ),
        migrations.RunSQL(
            """
            DO $$ 
            BEGIN
                -- created_by_id
                IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                              WHERE table_name='accesorio' AND column_name='created_by_id') THEN
                    ALTER TABLE accesorio ADD COLUMN created_by_id INTEGER REFERENCES auth_user(id) DEFERRABLE INITIALLY DEFERRED NULL;
                    CREATE INDEX IF NOT EXISTS accesorio_created_by_id_idx ON accesorio(created_by_id);
                END IF;
                
                -- updated_by_id
                IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                              WHERE table_name='accesorio' AND column_name='updated_by_id') THEN
                    ALTER TABLE accesorio ADD COLUMN updated_by_id INTEGER REFERENCES auth_user(id) DEFERRABLE INITIALLY DEFERRED NULL;
                    CREATE INDEX IF NOT EXISTS accesorio_updated_by_id_idx ON accesorio(updated_by_id);
                END IF;
            END $$;
            """,
            reverse_sql="""
            ALTER TABLE accesorio DROP COLUMN IF EXISTS created_by_id;
            ALTER TABLE accesorio DROP COLUMN IF EXISTS updated_by_id;
            DROP INDEX IF EXISTS accesorio_created_by_id_idx;
            DROP INDEX IF EXISTS accesorio_updated_by_id_idx;
            """
        ),
        migrations.RunSQL(
            """
            DO $$ 
            BEGIN
                -- created_by_id
                IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                              WHERE table_name='tablets' AND column_name='created_by_id') THEN
                    ALTER TABLE tablets ADD COLUMN created_by_id INTEGER REFERENCES auth_user(id) DEFERRABLE INITIALLY DEFERRED NULL;
                    CREATE INDEX IF NOT EXISTS tablets_created_by_id_idx ON tablets(created_by_id);
                END IF;
                
                -- updated_by_id
                IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                              WHERE table_name='tablets' AND column_name='updated_by_id') THEN
                    ALTER TABLE tablets ADD COLUMN updated_by_id INTEGER REFERENCES auth_user(id) DEFERRABLE INITIALLY DEFERRED NULL;
                    CREATE INDEX IF NOT EXISTS tablets_updated_by_id_idx ON tablets(updated_by_id);
                END IF;
            END $$;
            """,
            reverse_sql="""
            ALTER TABLE tablets DROP COLUMN IF EXISTS created_by_id;
            ALTER TABLE tablets DROP COLUMN IF EXISTS updated_by_id;
            DROP INDEX IF EXISTS tablets_created_by_id_idx;
            DROP INDEX IF EXISTS tablets_updated_by_id_idx;
            """
        ),
        migrations.RunSQL(
            """
            DO $$ 
            BEGIN
                -- created_by_id
                IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                              WHERE table_name='switches' AND column_name='created_by_id') THEN
                    ALTER TABLE switches ADD COLUMN created_by_id INTEGER REFERENCES auth_user(id) DEFERRABLE INITIALLY DEFERRED NULL;
                    CREATE INDEX IF NOT EXISTS switches_created_by_id_idx ON switches(created_by_id);
                END IF;
                
                -- updated_by_id
                IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                              WHERE table_name='switches' AND column_name='updated_by_id') THEN
                    ALTER TABLE switches ADD COLUMN updated_by_id INTEGER REFERENCES auth_user(id) DEFERRABLE INITIALLY DEFERRED NULL;
                    CREATE INDEX IF NOT EXISTS switches_updated_by_id_idx ON switches(updated_by_id);
                END IF;
            END $$;
            """,
            reverse_sql="""
            ALTER TABLE switches DROP COLUMN IF EXISTS created_by_id;
            ALTER TABLE switches DROP COLUMN IF EXISTS updated_by_id;
            DROP INDEX IF EXISTS switches_created_by_id_idx;
            DROP INDEX IF EXISTS switches_updated_by_id_idx;
            """
        ),
        migrations.RunSQL(
            """
            DO $$ 
            BEGIN
                -- created_by_id
                IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                              WHERE table_name='routers' AND column_name='created_by_id') THEN
                    ALTER TABLE routers ADD COLUMN created_by_id INTEGER REFERENCES auth_user(id) DEFERRABLE INITIALLY DEFERRED NULL;
                    CREATE INDEX IF NOT EXISTS routers_created_by_id_idx ON routers(created_by_id);
                END IF;
                
                -- updated_by_id
                IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                              WHERE table_name='routers' AND column_name='updated_by_id') THEN
                    ALTER TABLE routers ADD COLUMN updated_by_id INTEGER REFERENCES auth_user(id) DEFERRABLE INITIALLY DEFERRED NULL;
                    CREATE INDEX IF NOT EXISTS routers_updated_by_id_idx ON routers(updated_by_id);
                END IF;
            END $$;
            """,
            reverse_sql="""
            ALTER TABLE routers DROP COLUMN IF EXISTS created_by_id;
            ALTER TABLE routers DROP COLUMN IF EXISTS updated_by_id;
            DROP INDEX IF EXISTS routers_created_by_id_idx;
            DROP INDEX IF EXISTS routers_updated_by_id_idx;
            """
        ),
        migrations.RunSQL(
            """
            DO $$ 
            BEGIN
                -- created_by_id
                IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                              WHERE table_name='lector_lto' AND column_name='created_by_id') THEN
                    ALTER TABLE lector_lto ADD COLUMN created_by_id INTEGER REFERENCES auth_user(id) DEFERRABLE INITIALLY DEFERRED NULL;
                    CREATE INDEX IF NOT EXISTS lector_lto_created_by_id_idx ON lector_lto(created_by_id);
                END IF;
                
                -- updated_by_id
                IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                              WHERE table_name='lector_lto' AND column_name='updated_by_id') THEN
                    ALTER TABLE lector_lto ADD COLUMN updated_by_id INTEGER REFERENCES auth_user(id) DEFERRABLE INITIALLY DEFERRED NULL;
                    CREATE INDEX IF NOT EXISTS lector_lto_updated_by_id_idx ON lector_lto(updated_by_id);
                END IF;
            END $$;
            """,
            reverse_sql="""
            ALTER TABLE lector_lto DROP COLUMN IF EXISTS created_by_id;
            ALTER TABLE lector_lto DROP COLUMN IF EXISTS updated_by_id;
            DROP INDEX IF EXISTS lector_lto_created_by_id_idx;
            DROP INDEX IF EXISTS lector_lto_updated_by_id_idx;
            """
        ),
        migrations.RunSQL(
            """
            DO $$ 
            BEGIN
                -- created_by_id
                IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                              WHERE table_name='en_de_coder' AND column_name='created_by_id') THEN
                    ALTER TABLE en_de_coder ADD COLUMN created_by_id INTEGER REFERENCES auth_user(id) DEFERRABLE INITIALLY DEFERRED NULL;
                    CREATE INDEX IF NOT EXISTS en_de_coder_created_by_id_idx ON en_de_coder(created_by_id);
                END IF;
                
                -- updated_by_id
                IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                              WHERE table_name='en_de_coder' AND column_name='updated_by_id') THEN
                    ALTER TABLE en_de_coder ADD COLUMN updated_by_id INTEGER REFERENCES auth_user(id) DEFERRABLE INITIALLY DEFERRED NULL;
                    CREATE INDEX IF NOT EXISTS en_de_coder_updated_by_id_idx ON en_de_coder(updated_by_id);
                END IF;
            END $$;
            """,
            reverse_sql="""
            ALTER TABLE en_de_coder DROP COLUMN IF EXISTS created_by_id;
            ALTER TABLE en_de_coder DROP COLUMN IF EXISTS updated_by_id;
            DROP INDEX IF EXISTS en_de_coder_created_by_id_idx;
            DROP INDEX IF EXISTS en_de_coder_updated_by_id_idx;
            """
        ),
        migrations.RunSQL(
            """
            DO $$ 
            BEGIN
                -- created_by_id
                IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                              WHERE table_name='impresoras' AND column_name='created_by_id') THEN
                    ALTER TABLE impresoras ADD COLUMN created_by_id INTEGER REFERENCES auth_user(id) DEFERRABLE INITIALLY DEFERRED NULL;
                    CREATE INDEX IF NOT EXISTS impresoras_created_by_id_idx ON impresoras(created_by_id);
                END IF;
                
                -- updated_by_id
                IF NOT EXISTS (SELECT 1 FROM information_schema.columns 
                              WHERE table_name='impresoras' AND column_name='updated_by_id') THEN
                    ALTER TABLE impresoras ADD COLUMN updated_by_id INTEGER REFERENCES auth_user(id) DEFERRABLE INITIALLY DEFERRED NULL;
                    CREATE INDEX IF NOT EXISTS impresoras_updated_by_id_idx ON impresoras(updated_by_id);
                END IF;
            END $$;
            """,
            reverse_sql="""
            ALTER TABLE impresoras DROP COLUMN IF EXISTS created_by_id;
            ALTER TABLE impresoras DROP COLUMN IF EXISTS updated_by_id;
            DROP INDEX IF EXISTS impresoras_created_by_id_idx;
            DROP INDEX IF EXISTS impresoras_updated_by_id_idx;
            """
        )
    ]
