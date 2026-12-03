-- =============================================================================
-- 06_validation_queries.sql
-- Borneo Auto Prima Data Warehouse - Query Validasi Skema, Constraint, & Data
-- Target: MySQL 8.4.3 (Read-Only SELECT queries)
-- =============================================================================

-- -----------------------------------------------------------------------------
-- 1. Pemeriksaan Daftar Tabel dan Engine pada Ketiga Database
-- -----------------------------------------------------------------------------
SELECT
    TABLE_SCHEMA,
    TABLE_NAME,
    TABLE_TYPE,
    ENGINE,
    TABLE_COLLATION
FROM information_schema.TABLES
WHERE TABLE_SCHEMA IN ('staging_db', 'dwh_db', 'mart_db')
ORDER BY TABLE_SCHEMA, TABLE_TYPE, TABLE_NAME;

-- -----------------------------------------------------------------------------
-- 2. Pemeriksaan Primary Key dan Unique Constraint
-- -----------------------------------------------------------------------------
SELECT
    tc.TABLE_SCHEMA,
    tc.TABLE_NAME,
    tc.CONSTRAINT_NAME,
    tc.CONSTRAINT_TYPE,
    GROUP_CONCAT(kcu.COLUMN_NAME ORDER BY kcu.ORDINAL_POSITION SEPARATOR ', ') AS columns_list
FROM information_schema.TABLE_CONSTRAINTS AS tc
INNER JOIN information_schema.KEY_COLUMN_USAGE AS kcu
    ON tc.CONSTRAINT_SCHEMA = kcu.CONSTRAINT_SCHEMA
   AND tc.TABLE_NAME = kcu.TABLE_NAME
   AND tc.CONSTRAINT_NAME = kcu.CONSTRAINT_NAME
WHERE tc.TABLE_SCHEMA IN ('staging_db', 'dwh_db')
  AND tc.CONSTRAINT_TYPE IN ('PRIMARY KEY', 'UNIQUE')
GROUP BY tc.TABLE_SCHEMA, tc.TABLE_NAME, tc.CONSTRAINT_NAME, tc.CONSTRAINT_TYPE
ORDER BY tc.TABLE_SCHEMA, tc.TABLE_NAME, tc.CONSTRAINT_TYPE, tc.CONSTRAINT_NAME;

-- -----------------------------------------------------------------------------
-- 3. Pemeriksaan Foreign Key dan Referensi (termasuk Composite FK)
-- -----------------------------------------------------------------------------
SELECT
    kcu.TABLE_SCHEMA,
    kcu.TABLE_NAME,
    kcu.CONSTRAINT_NAME,
    GROUP_CONCAT(kcu.COLUMN_NAME ORDER BY kcu.ORDINAL_POSITION SEPARATOR ', ') AS fk_columns,
    kcu.REFERENCED_TABLE_SCHEMA,
    kcu.REFERENCED_TABLE_NAME,
    GROUP_CONCAT(kcu.REFERENCED_COLUMN_NAME ORDER BY kcu.ORDINAL_POSITION SEPARATOR ', ') AS ref_columns,
    rc.UPDATE_RULE,
    rc.DELETE_RULE
FROM information_schema.KEY_COLUMN_USAGE AS kcu
INNER JOIN information_schema.REFERENTIAL_CONSTRAINTS AS rc
    ON kcu.CONSTRAINT_SCHEMA = rc.CONSTRAINT_SCHEMA
   AND kcu.CONSTRAINT_NAME = rc.CONSTRAINT_NAME
   AND kcu.TABLE_NAME = rc.TABLE_NAME
WHERE kcu.TABLE_SCHEMA = 'dwh_db'
  AND kcu.REFERENCED_TABLE_NAME IS NOT NULL
GROUP BY
    kcu.TABLE_SCHEMA, kcu.TABLE_NAME, kcu.CONSTRAINT_NAME,
    kcu.REFERENCED_TABLE_SCHEMA, kcu.REFERENCED_TABLE_NAME,
    rc.UPDATE_RULE, rc.DELETE_RULE
ORDER BY kcu.TABLE_NAME, kcu.CONSTRAINT_NAME;

-- -----------------------------------------------------------------------------
-- 4. Pemeriksaan Indeks pada dwh_db dan staging_db
-- -----------------------------------------------------------------------------
SELECT
    TABLE_SCHEMA,
    TABLE_NAME,
    INDEX_NAME,
    NON_UNIQUE,
    GROUP_CONCAT(COLUMN_NAME ORDER BY SEQ_IN_INDEX SEPARATOR ', ') AS index_columns
FROM information_schema.STATISTICS
WHERE TABLE_SCHEMA IN ('staging_db', 'dwh_db')
GROUP BY TABLE_SCHEMA, TABLE_NAME, INDEX_NAME, NON_UNIQUE
ORDER BY TABLE_SCHEMA, TABLE_NAME, INDEX_NAME;

-- -----------------------------------------------------------------------------
-- 5. Pemeriksaan Definisi Views di mart_db
-- -----------------------------------------------------------------------------
SELECT
    TABLE_SCHEMA,
    TABLE_NAME AS view_name,
    IS_UPDATABLE,
    SECURITY_TYPE
FROM information_schema.VIEWS
WHERE TABLE_SCHEMA = 'mart_db'
ORDER BY TABLE_NAME;

-- -----------------------------------------------------------------------------
-- 6. Pemeriksaan Integritas & Anti-Fan-Out Pasca Load ETL (Dijalankan Setelah ETL)
-- -----------------------------------------------------------------------------
-- 6a. Jumlah baris per tabel utama
SELECT 'staging_unit_raw'      AS table_name, COUNT(*) AS row_count FROM staging_db.staging_unit_raw
UNION ALL
SELECT 'staging_unit_rejected',               COUNT(*) FROM staging_db.staging_unit_rejected
UNION ALL
SELECT 'staging_unit_clean',                  COUNT(*) FROM staging_db.staging_unit_clean
UNION ALL
SELECT 'staging_bbm_raw',                     COUNT(*) FROM staging_db.staging_bbm_raw
UNION ALL
SELECT 'staging_bbm_clean',                   COUNT(*) FROM staging_db.staging_bbm_clean
UNION ALL
SELECT 'Fact_Unit_Mobil',                     COUNT(*) FROM dwh_db.Fact_Unit_Mobil
UNION ALL
SELECT 'Fact_Harga_BBM',                      COUNT(*) FROM dwh_db.Fact_Harga_BBM
UNION ALL
SELECT 'Fact_Biaya_BBM_Unit',                 COUNT(*) FROM dwh_db.Fact_Biaya_BBM_Unit
UNION ALL
SELECT 'vw_mart_inventaris',                  COUNT(*) FROM mart_db.vw_mart_inventaris
UNION ALL
SELECT 'vw_mart_harga_bbm',                   COUNT(*) FROM mart_db.vw_mart_harga_bbm
UNION ALL
SELECT 'vw_mart_biaya_bbm_unit',              COUNT(*) FROM mart_db.vw_mart_biaya_bbm_unit;

-- 6b. Validasi kelengkapan multi-tahun Fact_Biaya_BBM_Unit (harus 0 selisih)
SELECT
    fum.fact_unit_key,
    dw_mfg.tahun AS manufacturing_year,
    (2024 - dw_mfg.tahun) AS expected_periods,
    COUNT(fbb.fact_biaya_key) AS actual_periods
FROM dwh_db.Fact_Unit_Mobil AS fum
INNER JOIN dwh_db.Dim_Waktu AS dw_mfg
    ON fum.manufacturing_waktu_key = dw_mfg.waktu_key
LEFT JOIN dwh_db.Fact_Biaya_BBM_Unit AS fbb
    ON fum.fact_unit_key = fbb.fact_unit_key
GROUP BY fum.fact_unit_key, dw_mfg.tahun
HAVING expected_periods <> actual_periods;

-- 6c. Validasi konsistensi mobil_key antara Fact_Unit_Mobil dan Fact_Biaya_BBM_Unit (harus 0 baris)
SELECT
    fbb.fact_biaya_key,
    fbb.fact_unit_key,
    fbb.mobil_key AS biaya_mobil_key,
    fum.mobil_key AS unit_mobil_key
FROM dwh_db.Fact_Biaya_BBM_Unit AS fbb
INNER JOIN dwh_db.Fact_Unit_Mobil AS fum
    ON fbb.fact_unit_key = fum.fact_unit_key
WHERE fbb.mobil_key <> fum.mobil_key;

-- 6d. Validasi unit CNG pada Fact_Biaya_BBM_Unit (harga & biaya wajib NULL)
SELECT COUNT(*) AS invalid_cng_cost_rows
FROM dwh_db.Fact_Biaya_BBM_Unit AS fbb
INNER JOIN dwh_db.Dim_Mobil AS dm
    ON fbb.mobil_key = dm.mobil_key
WHERE dm.fuel_type = 'CNG'
  AND (
      fbb.harga_bbm_usd_per_liter IS NOT NULL
      OR fbb.biaya_bbm_per_km_usd IS NOT NULL
      OR fbb.estimasi_total_biaya_bbm_usd IS NOT NULL
  );
