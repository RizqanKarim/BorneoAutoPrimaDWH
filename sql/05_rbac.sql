-- =============================================================================
-- 05_rbac.sql
-- Borneo Auto Prima Data Warehouse - Role-Based Access Control (Least Privilege)
-- Target: MySQL 8.4.3
--
-- CATATAN KEAMANAN:
-- File ini hanya mendefinisikan ROLE dan hak aksesnya.
-- Jangan menaruh password atau kredensial langsung di dalam file SQL.
-- Pembuatan akun user (mis. 'etl_user'@'127.0.0.1', 'bi_reader'@'127.0.0.1')
-- dilakukan terpisah oleh DBA dengan password dari file .env lokal, lalu
-- diberikan role yang sesuai (GRANT '<role>' TO '<user>'@'127.0.0.1';
-- SET DEFAULT ROLE '<role>' TO '<user>'@'127.0.0.1';).
-- =============================================================================

-- 1. Pembuatan 7 Role Sesuai Bab II Tabel 2.8
CREATE ROLE IF NOT EXISTS
    'role_owner',
    'role_inventory',
    'role_sales',
    'role_finance',
    'role_etl',
    'role_dba',
    'bi_reader';

-- 2. Hak Akses Pengguna Dashboard & Bisnis (mart_db saja)
GRANT SELECT ON mart_db.vw_mart_inventaris     TO 'role_owner';
GRANT SELECT ON mart_db.vw_mart_harga_bbm      TO 'role_owner';
GRANT SELECT ON mart_db.vw_mart_biaya_bbm_unit TO 'role_owner';

GRANT SELECT ON mart_db.vw_mart_inventaris     TO 'role_inventory';

GRANT SELECT ON mart_db.vw_mart_inventaris     TO 'role_sales';
GRANT SELECT ON mart_db.vw_mart_harga_bbm      TO 'role_sales';
GRANT SELECT ON mart_db.vw_mart_biaya_bbm_unit TO 'role_sales';

GRANT SELECT ON mart_db.vw_mart_harga_bbm      TO 'role_finance';
GRANT SELECT ON mart_db.vw_mart_biaya_bbm_unit TO 'role_finance';

-- Akun Power BI: hanya membaca tiga view pada mart_db
GRANT SELECT ON mart_db.vw_mart_inventaris     TO 'bi_reader';
GRANT SELECT ON mart_db.vw_mart_harga_bbm      TO 'bi_reader';
GRANT SELECT ON mart_db.vw_mart_biaya_bbm_unit TO 'bi_reader';

-- 3. Hak Akses Pipeline ETL (Least Privilege tanpa DROP/ALTER/CREATE)
GRANT SELECT, INSERT, UPDATE, DELETE ON staging_db.* TO 'role_etl';

GRANT SELECT, INSERT, UPDATE ON dwh_db.Dim_Waktu          TO 'role_etl';
GRANT SELECT, INSERT, UPDATE ON dwh_db.Dim_Mobil          TO 'role_etl';
GRANT SELECT, INSERT, UPDATE ON dwh_db.Dim_Negara         TO 'role_etl';
GRANT SELECT, INSERT, UPDATE ON dwh_db.Dim_Tingkat_Harga  TO 'role_etl';
GRANT SELECT, INSERT, UPDATE ON dwh_db.Dim_Transmisi      TO 'role_etl';
GRANT SELECT, INSERT, UPDATE ON dwh_db.Dim_Kepemilikan    TO 'role_etl';
GRANT SELECT, INSERT, UPDATE ON dwh_db.Dim_Asuransi       TO 'role_etl';

GRANT SELECT, INSERT, UPDATE ON dwh_db.Fact_Unit_Mobil    TO 'role_etl';
GRANT SELECT, INSERT, UPDATE ON dwh_db.Fact_Harga_BBM     TO 'role_etl';
-- DELETE pada Fact_Biaya_BBM_Unit hanya untuk penyesuaian rentang tahun saat atribut unit berubah
GRANT SELECT, INSERT, UPDATE, DELETE ON dwh_db.Fact_Biaya_BBM_Unit TO 'role_etl';

-- Hak audit ETL pada dwh_db.etl_audit_log
GRANT SELECT, INSERT, UPDATE ON dwh_db.etl_audit_log      TO 'role_etl';

-- 4. Hak Akses Administrator Sistem / DBA (termasuk kebutuhan backup/restore)
GRANT ALL PRIVILEGES ON staging_db.* TO 'role_dba';
GRANT ALL PRIVILEGES ON dwh_db.*     TO 'role_dba';
GRANT ALL PRIVILEGES ON mart_db.*    TO 'role_dba';
GRANT PROCESS, RELOAD, LOCK TABLES ON *.* TO 'role_dba';

FLUSH PRIVILEGES;
