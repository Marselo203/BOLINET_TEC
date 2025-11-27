-- ====================================================================
-- Esquema mínimo para seguimiento de consumo de SIMS (PostgreSQL)
-- SIN funciones ni vistas. Solo las tablas solicitadas.
-- Tablas:
--   - regiones
--   - sims
--   - consumos
--   - celulares_camco
-- ====================================================================

-- ---------- Tipo: unidad (MB | BS) ----------
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_type WHERE typname = 'unidad_enum') THEN
    CREATE TYPE unidad_enum AS ENUM ('MB', 'BS');
  END IF;
END $$;

-- ---------- Tabla: regiones ----------
CREATE TABLE IF NOT EXISTS regiones (
  region_id   SERIAL PRIMARY KEY,
  nombre      TEXT        NOT NULL,
  codigo      TEXT        NOT NULL UNIQUE,  -- p.ej. LPZ, SCZ
  activo      BOOLEAN     NOT NULL DEFAULT TRUE
);

-- Semillas opcionales
INSERT INTO regiones (nombre, codigo, activo) VALUES
  ('LA PAZ','LPZ', TRUE),
  ('SANTA CRUZ','SCZ', TRUE)
ON CONFLICT (codigo) DO NOTHING;

-- ---------- Tabla: sims ----------
-- SIMS[id_sims, instancia, ubicacion, plan, proveedor, region_id, activo]
CREATE TABLE IF NOT EXISTS sims (
  id_sims     BIGSERIAL PRIMARY KEY,
  instancia   TEXT UNIQUE,           -- número/línea/identificador de la SIM (si aplica)
  ubicacion   TEXT,
  plan        TEXT,
  proveedor   TEXT,
  region_id   INTEGER REFERENCES regiones(region_id) ON UPDATE CASCADE,
  activo      BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE INDEX IF NOT EXISTS idx_sims_region ON sims(region_id);

-- ---------- Tabla: consumos ----------
-- Consumos[consumo_id, fecha, hora, id_sims, unidad(MB o BS), consumo(TEXT)]
CREATE TABLE IF NOT EXISTS consumos (
  consumo_id  BIGSERIAL PRIMARY KEY,
  fecha       DATE        NOT NULL,
  hora        TIME        NOT NULL,
  id_sims     BIGINT      NOT NULL REFERENCES sims(id_sims) ON UPDATE CASCADE,
  unidad      unidad_enum NOT NULL,        -- 'MB' o 'BS'
  consumo     TEXT        NOT NULL,
  activo      BOOLEAN NOT NULL DEFAULT TRUE         -- texto para soportar 'ILIMITADO' o valores numéricos
);
CREATE TABLE IF NOT EXISTS cuentas (
  cuenta_id   BIGSERIAL PRIMARY KEY,
  nro_cuenta  BIGINT    NOT NULL UNIQUE,  -- Nº de cuenta único
  activo       BOOLEAN   NOT NULL DEFAULT TRUE,
  created_at   TIMESTAMP NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS cuentas_tigosims (
  cuenta_id  BIGINT NOT NULL REFERENCES cuentas(cuenta_id) ON UPDATE CASCADE,
  sim_id     BIGINT NOT NULL REFERENCES sims(id_sims)      ON UPDATE CASCADE,
  PRIMARY KEY (cuenta_id, sim_id)
);
CREATE UNIQUE INDEX IF NOT EXISTS uq_cts_sim_unico ON cuentas_tigosims(sim_id);

CREATE INDEX IF NOT EXISTS idx_cts_cuenta ON cuentas_tigosims(cuenta_id);

-- Índices útiles
CREATE INDEX IF NOT EXISTS idx_consumos_sims  ON consumos(id_sims);
CREATE INDEX IF NOT EXISTS idx_consumos_fecha ON consumos(fecha);

-- (Opcional) Evitar duplicados exactos del mismo registro
CREATE UNIQUE INDEX IF NOT EXISTS uq_consumos_unique
  ON consumos(fecha, hora, id_sims, unidad, consumo);

-- ---------- Tabla: celulares_camco ----------
-- CelularesCamco[id_celcom, proveedor, celular, instancia, plan]
CREATE TABLE IF NOT EXISTS celulares_camco (
  id_celcom   BIGSERIAL PRIMARY KEY,
  proveedor   TEXT,
  celular     TEXT,
  instancia   TEXT,   -- identificador / línea asociada (si corresponde)
  plan        TEXT
);
--TABLA MOCHILAS LAS CUALES RELACIONA
CREATE TABLE dispositivos_tecnica AS (
  id_disp BIGSERIAL PRIMARY KEY,
  nombre TEXT,
  codigo_barra TEXT,
  estado TEXT,
  activo BOOLEAN,
  created_at DATE
);

-- Crear el subtipo 'mochilas_um'
CREATE TABLE mochilas_um (
  tipo_sim TEXT
) INHERITS (dispositivos_tecnica);

-- Crear el subtipo 'memorias'
CREATE TABLE memorias (
  tamaño TEXT,
  marca TEXT
) INHERITS (dispositivos_tecnica);

-- Crear el subtipo 'camaras'
CREATE TABLE camaras (
  nro_serie TEXT,
  marca TEXT,
  tipo_sim TEXT
) INHERITS (dispositivos_tecnica);

-- Crear el subtipo 'baterias'
CREATE TABLE baterias (
  tipo_bat TEXT,
  marca TEXT
) INHERITS (dispositivos_tecnica);

-- Crear el subtipo 'retornos_r'
CREATE TABLE retornos_r (
  color TEXT,
  marca TEXT
) INHERITS (dispositivos_tecnica);

-- Crear el subtipo 'celulares_r'
CREATE TABLE celulares_r (
  tipo_sim TEXT,
  marca TEXT
) INHERITS (dispositivos_tecnica);

-- Crear el subtipo 'microfonos'
CREATE TABLE microfonos (
  marca TEXT,
  nro_serie TEXT
) INHERITS (dispositivos_tecnica);
-- Agregar las columnas de relación para mochilas, camaras y celulares en 'sims'
ALTER TABLE sims
ADD COLUMN id_moch BIGINT,
ADD COLUMN id_cam BIGINT,
ADD COLUMN id_cel BIGINT;
