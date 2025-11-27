  
-- ======================================================================
-- PCs (tabla principal)
-- ======================================================================
CREATE TABLE IF NOT EXISTS pcs (
  id_pc               BIGSERIAL PRIMARY KEY,
  nombre           TEXT NOT NULL,
  procesador       TEXT,
  rams             JSONB,              -- ej: [{"tipo":"DDR4","capacidad_gb":16},{"tipo":"DDR4","capacidad_gb":16}]
  rom              JSONB,              -- ej: [{"tipo":"SSD","capacidad_gb":512},{"tipo":"HDD","capacidad_gb":1000}]
  so               TEXT,
  software_dedicado JSONB,             -- ej: ["AutoCAD","3ds Max","SolidWorks"]
  gpu_id           INT REFERENCES tarrjetas_videos(id_tvideo) ON UPDATE CASCADE ON DELETE SET NULL,
  area_id          INT REFERENCES area(id_area) ON UPDATE CASCADE ON DELETE SET NULL,
  tipo             TEXT,
  responsable_id   INT REFERENCES responsables(id_responsable) ON UPDATE CASCADE ON DELETE SET NULL,
  descripcion      TEXT,
  estado           TEXT,
  categoria        TEXT,
  renovacion       TEXT,
  antivirus        BOOLEAN DEFAULT FALSE,
  disponibilidad   BOOLEAN DEFAULT TRUE,
  foto             BYTEA,              -- imagen binaria (alternativa: almacenar URL y servir desde objeto/FS)
  comprado_en      DATE,
  codigo_qr        TEXT,               -- único por tabla (parcial por soft delete)
  region_id        INT REFERENCES regiones(region_id) ON UPDATE CASCADE ON DELETE SET NULL,

  -- metadatos
  created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  is_deleted       BOOLEAN NOT NULL DEFAULT FALSE
);

-- Índices recomendados
CREATE INDEX IF NOT EXISTS pcs_gpu_id_idx         ON pcs(gpu_id);
CREATE INDEX IF NOT EXISTS pcs_area_id_idx        ON pcs(area_id);
CREATE INDEX IF NOT EXISTS pcs_responsable_id_idx ON pcs(responsable_id);
CREATE INDEX IF NOT EXISTS pcs_region_id_idx      ON pcs(region_id);
CREATE INDEX IF NOT EXISTS pcs_rams_gin           ON pcs USING GIN (rams);
CREATE INDEX IF NOT EXISTS pcs_rom_gin            ON pcs USING GIN (rom);
CREATE INDEX IF NOT EXISTS pcs_soft_gin           ON pcs USING GIN (software_dedicado);

-- Único parcial (permite reusar codigo_qr si is_deleted = TRUE)
CREATE UNIQUE INDEX IF NOT EXISTS pcs_codigo_qr_unq
  ON pcs (codigo_qr)
  WHERE is_deleted = FALSE;

-- ======================================================================
-- Accesorio
-- ======================================================================
CREATE TABLE IF NOT EXISTS accesorio (
  id               BIGSERIAL PRIMARY KEY,
  tipo             TEXT,
  marca            TEXT,
  modelo           TEXT,
  serie            TEXT,
  estado           TEXT,
  disponible       BOOLEAN DEFAULT TRUE,
  comprado_en      DATE,
  region_id        INT REFERENCES regiones(region_id) ON UPDATE CASCADE ON DELETE SET NULL,
  area_id          INT REFERENCES area(id_area) ON UPDATE CASCADE ON DELETE SET NULL,
  responsable_id   INT REFERENCES responsables(id_responsable) ON UPDATE CASCADE ON DELETE SET NULL,
  pc_id            INT REFERENCES pcs(id_pc) ON UPDATE CASCADE ON DELETE SET NULL,
  foto             BYTEA,
  codigo_qr        TEXT,
  descripcion      TEXT,

  created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  is_deleted       BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE INDEX IF NOT EXISTS accesorio_pc_id_idx         ON accesorio(pc_id);
CREATE INDEX IF NOT EXISTS accesorio_region_id_idx     ON accesorio(region_id);
CREATE INDEX IF NOT EXISTS accesorio_area_id_idx       ON accesorio(area_id);
CREATE INDEX IF NOT EXISTS accesorio_responsable_id_idx ON accesorio(responsable_id);

CREATE UNIQUE INDEX IF NOT EXISTS accesorio_codigo_qr_unq
  ON accesorio (codigo_qr)
  WHERE is_deleted = FALSE;

-- ======================================================================
-- Tablets
-- ======================================================================
CREATE TABLE IF NOT EXISTS tablets (
  id_tablet               BIGSERIAL PRIMARY KEY,
  nombre           TEXT,
  marca            TEXT,
  modelo           TEXT,
  serie            TEXT,
  capacidad        TEXT,         -- ej: "128 GB"
  ram              TEXT,         -- ej: "8 GB"
  descripcion      TEXT,
  region_id        INT REFERENCES regiones(region_id) ON UPDATE CASCADE ON DELETE SET NULL,
  responsable_id   INT REFERENCES responsables(id_responsable) ON UPDATE CASCADE ON DELETE SET NULL,
  area_id          INT REFERENCES area(id_area) ON UPDATE CASCADE ON DELETE SET NULL,
  estado           TEXT,
  comprado_en      DATE,
  disponibilidad   BOOLEAN DEFAULT TRUE,
  foto             BYTEA,
  codigo_qr        TEXT,

  created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  is_deleted       BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE INDEX IF NOT EXISTS tablets_region_id_idx      ON tablets(region_id);
CREATE INDEX IF NOT EXISTS tablets_area_id_idx        ON tablets(area_id);
CREATE INDEX IF NOT EXISTS tablets_responsable_id_idx ON tablets(responsable_id);

CREATE UNIQUE INDEX IF NOT EXISTS tablets_codigo_qr_unq
  ON tablets (codigo_qr)
  WHERE is_deleted = FALSE;

-- ======================================================================
-- Switches
-- ======================================================================
CREATE TABLE IF NOT EXISTS switches (
  id_switch               BIGSERIAL PRIMARY KEY,
  marca            TEXT,
  modelo           TEXT,
  serie            TEXT,
  puertos          INT,
  estado           TEXT,
  disponibilidad   BOOLEAN DEFAULT TRUE,
  descripcion      TEXT,
  comprado_en      DATE,
  foto             BYTEA,
  codigo_qr        TEXT,
  region_id        INT REFERENCES regiones(region_id) ON UPDATE CASCADE ON DELETE SET NULL,
  responsable_id   INT REFERENCES responsables(id_responsable) ON UPDATE CASCADE ON DELETE SET NULL,
  area_id          INT REFERENCES area(id_area) ON UPDATE CASCADE ON DELETE SET NULL,
  
  created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  is_deleted       BOOLEAN NOT NULL DEFAULT FALSE
);
CREATE INDEX IF NOT EXISTS switches_region_id_idx      ON tablets(region_id);
CREATE INDEX IF NOT EXISTS switches_area_id_idx        ON tablets(area_id);
CREATE INDEX IF NOT EXISTS switches_responsable_id_idx ON tablets(responsable_id);

CREATE UNIQUE INDEX IF NOT EXISTS switches_codigo_qr_unq
  ON switches (codigo_qr)
  WHERE is_deleted = FALSE;

-- ======================================================================
-- Routers
-- ======================================================================
CREATE TABLE IF NOT EXISTS routers (
  id_router                BIGSERIAL PRIMARY KEY,
  marca             TEXT,
  modelo            TEXT,
  serie             TEXT,
  puertos_ether     INT,
  puertos_wan       INT,
  antenas           INT,
  estado            TEXT,
  disponibilidad    BOOLEAN DEFAULT TRUE,
  descripcion       TEXT,
  comprado_en       DATE,
  foto              BYTEA,
  codigo_qr         TEXT,
  area_id           INT REFERENCES area(id_area) ON UPDATE CASCADE ON DELETE SET NULL,
  region_id         INT REFERENCES regiones(region_id) ON UPDATE CASCADE ON DELETE SET NULL,
  responsable_id    INT REFERENCES responsables(id_responsable) ON UPDATE CASCADE ON DELETE SET NULL,

  created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
  is_deleted        BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE INDEX IF NOT EXISTS routers_area_id_idx        ON routers(area_id);
CREATE INDEX IF NOT EXISTS routers_region_id_idx      ON routers(region_id);
CREATE INDEX IF NOT EXISTS routers_responsable_id_idx ON routers(responsable_id);

CREATE UNIQUE INDEX IF NOT EXISTS routers_codigo_qr_unq
  ON routers (codigo_qr)
  WHERE is_deleted = FALSE;

-- ======================================================================
-- Lector LTO
-- ======================================================================
CREATE TABLE IF NOT EXISTS lector_lto (
  id               BIGSERIAL PRIMARY KEY,
  marca            TEXT,
  modelo           TEXT,
  serie            TEXT,
  capacidad        TEXT,        -- ej: "LTO-8 12TB native"
  velocidad        TEXT,        -- ej: "360 MB/s"
  area_id          INT REFERENCES area(id_area) ON UPDATE CASCADE ON DELETE SET NULL,
  responsable_id   INT REFERENCES responsables(id_responsable) ON UPDATE CASCADE ON DELETE SET NULL,
  region_id        INT REFERENCES regiones(region_id) ON UPDATE CASCADE ON DELETE SET NULL,
  codigo_qr        TEXT,
  foto             BYTEA,
  comprado_en      DATE,

  created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  is_deleted       BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE INDEX IF NOT EXISTS lector_lto_area_id_idx        ON lector_lto(area_id);
CREATE INDEX IF NOT EXISTS lector_lto_region_id_idx      ON lector_lto(region_id);
CREATE INDEX IF NOT EXISTS lector_lto_responsable_id_idx ON lector_lto(responsable_id);

CREATE UNIQUE INDEX IF NOT EXISTS lector_lto_codigo_qr_unq
  ON lector_lto (codigo_qr)
  WHERE is_deleted = FALSE;

-- ======================================================================
-- En/De coder (codificadores/decodificadores)
-- ======================================================================
CREATE TABLE IF NOT EXISTS en_de_coder (
  id               BIGSERIAL PRIMARY KEY,
  nombre           TEXT,
  marca            TEXT,
  modelo           TEXT,
  serie            TEXT,
  descripcion      TEXT,
  disponibilidad   BOOLEAN DEFAULT TRUE,
  codigo_qr        TEXT,
  foto             BYTEA,
  comprado_en      DATE,
  area_id           INT REFERENCES area(id_area) ON UPDATE CASCADE ON DELETE SET NULL,
  region_id         INT REFERENCES regiones(region_id) ON UPDATE CASCADE ON DELETE SET NULL,
  responsable_id    INT REFERENCES responsables(id_responsable) ON UPDATE CASCADE ON DELETE SET NULL,

  created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  is_deleted       BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE INDEX IF NOT EXISTS en_de_coder_region_id_idx      ON en_de_coder(region_id);
CREATE INDEX IF NOT EXISTS en_de_coder_area_id_idx        ON en_de_coder(area_id);
CREATE INDEX IF NOT EXISTS en_de_coder_responsable_id_idx ON en_de_coder(responsable_id);

CREATE UNIQUE INDEX IF NOT EXISTS en_de_coder_codigo_qr_unq
  ON en_de_coder (codigo_qr)
  WHERE is_deleted = FALSE;

-- ======================================================================
-- Impresoras
-- ======================================================================
CREATE TABLE IF NOT EXISTS impresoras (
  id               BIGSERIAL PRIMARY KEY,
  marca            TEXT,
  modelo           TEXT,
  serie            TEXT,
  estado           TEXT,
  area_id           INT REFERENCES area(id_area) ON UPDATE CASCADE ON DELETE SET NULL,
  region_id         INT REFERENCES regiones(region_id) ON UPDATE CASCADE ON DELETE SET NULL,
  responsable_id    INT REFERENCES responsables(id_responsable) ON UPDATE CASCADE ON DELETE SET NULL,
  foto             BYTEA,
  comprado_en      DATE,
  disponibilidad   BOOLEAN DEFAULT TRUE,
  descripcion      TEXT,
  codigo_qr        TEXT,

  created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
  is_deleted       BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE INDEX IF NOT EXISTS impresoras_area_id_idx        ON impresoras(area_id);
CREATE INDEX IF NOT EXISTS impresoras_region_id_idx      ON impresoras(region_id);
CREATE INDEX IF NOT EXISTS impresoras_responsable_id_idx ON impresoras(responsable_id);

CREATE UNIQUE INDEX IF NOT EXISTS impresoras_codigo_qr_unq
  ON impresoras (codigo_qr)
  WHERE is_deleted = FALSE;

-- ======================================================================
-- Trigger opcional para updated_at (si lo quieres automático)
-- ======================================================================
CREATE OR REPLACE FUNCTION set_updated_at()
RETURNS TRIGGER AS $$
BEGIN
  NEW.updated_at := now();
  RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DO $$
BEGIN
  PERFORM 1 FROM pg_trigger WHERE tgname = 'tg_set_updated_at_pcs';
  IF NOT FOUND THEN
    CREATE TRIGGER tg_set_updated_at_pcs
    BEFORE UPDATE ON pcs
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
  END IF;

  PERFORM 1 FROM pg_trigger WHERE tgname = 'tg_set_updated_at_accesorio';
  IF NOT FOUND THEN
    CREATE TRIGGER tg_set_updated_at_accesorio
    BEFORE UPDATE ON accesorio
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
  END IF;

  PERFORM 1 FROM pg_trigger WHERE tgname = 'tg_set_updated_at_tablets';
  IF NOT FOUND THEN
    CREATE TRIGGER tg_set_updated_at_tablets
    BEFORE UPDATE ON tablets
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
  END IF;

  PERFORM 1 FROM pg_trigger WHERE tgname = 'tg_set_updated_at_switches';
  IF NOT FOUND THEN
    CREATE TRIGGER tg_set_updated_at_switches
    BEFORE UPDATE ON switches
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
  END IF;

  PERFORM 1 FROM pg_trigger WHERE tgname = 'tg_set_updated_at_routers';
  IF NOT FOUND THEN
    CREATE TRIGGER tg_set_updated_at_routers
    BEFORE UPDATE ON routers
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
  END IF;

  PERFORM 1 FROM pg_trigger WHERE tgname = 'tg_set_updated_at_lector_lto';
  IF NOT FOUND THEN
    CREATE TRIGGER tg_set_updated_at_lector_lto
    BEFORE UPDATE ON lector_lto
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
  END IF;

  PERFORM 1 FROM pg_trigger WHERE tgname = 'tg_set_updated_at_en_de_coder';
  IF NOT FOUND THEN
    CREATE TRIGGER tg_set_updated_at_en_de_coder
    BEFORE UPDATE ON en_de_coder
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
  END IF;

  PERFORM 1 FROM pg_trigger WHERE tgname = 'tg_set_updated_at_impresoras';
  IF NOT FOUND THEN
    CREATE TRIGGER tg_set_updated_at_impresoras
    BEFORE UPDATE ON impresoras
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
  END IF;
END $$;
