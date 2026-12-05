-- =============================================================================
-- 07_railway_etl_rbac.sql
-- Borneo Auto Prima DWH - Pembuatan Role & Akun ETL Khusus pada MySQL Railway 8.4.13
--
-- INSTRUKSI PENGGUNAAN (JALANKAN MANUAL OLEH ADMIN DI HEIDISQL):
-- 1. Ganti '<ISI_PASSWORD_ETL_USER_KUAT>' dengan password kuat dari .env lokal.
-- 2. Jangan pernah meng-commit password asli ke GitHub.
-- 3. Akun etl_user hanya memiliki hak minimum (least privilege) sesuai operasi
--    aktual etl/load.py, wajib TLS (REQUIRE SSL), tanpa ALL PRIVILEGES/SUPER/DROP.
-- =============================================================================

-- 1. Buat role_etl jika belum ada
CREATE ROLE IF NOT EXISTS 'role_etl';

-- 2. Hak akses minimum pada staging_db (sesuai operasi aktual load_staging)
GRANT SELECT, INSERT         ON staging_db.staging_unit_raw      TO 'role_etl';
GRANT SELECT, INSERT         ON staging_db.staging_bbm_raw       TO 'role_etl';
GRANT INSERT                 ON staging_db.staging_unit_rejected TO 'role_etl';
GRANT SELECT, INSERT, UPDATE ON staging_db.staging_unit_clean    TO 'role_etl';
GRANT SELECT, INSERT, UPDATE ON staging_db.staging_bbm_clean     TO 'role_etl';


-- 3. Hak akses minimum pada dwh_db
-- Seluruh nama tabel menggunakan huruf kecil sesuai struktur Railway.

GRANT SELECT, INSERT, UPDATE ON dwh_db.dim_waktu         TO 'role_etl';
GRANT SELECT, INSERT, UPDATE ON dwh_db.dim_mobil         TO 'role_etl';
GRANT SELECT, INSERT, UPDATE ON dwh_db.dim_negara        TO 'role_etl';
GRANT SELECT, INSERT, UPDATE ON dwh_db.dim_tingkat_harga TO 'role_etl';
GRANT SELECT, INSERT, UPDATE ON dwh_db.dim_transmisi     TO 'role_etl';
GRANT SELECT, INSERT, UPDATE ON dwh_db.dim_kepemilikan   TO 'role_etl';
GRANT SELECT, INSERT, UPDATE ON dwh_db.dim_asuransi      TO 'role_etl';

GRANT SELECT, INSERT, UPDATE ON dwh_db.fact_unit_mobil   TO 'role_etl';
GRANT SELECT, INSERT, UPDATE ON dwh_db.fact_harga_bbm    TO 'role_etl';

-- PERHATIAN:
-- Hak DELETE berlaku untuk seluruh tabel.
-- Aplikasi ETL hanya menghapus fact_biaya_key yang teridentifikasi obsolete.
GRANT SELECT, INSERT, UPDATE, DELETE
    ON dwh_db.fact_biaya_bbm_unit TO 'role_etl';

GRANT SELECT, INSERT ON dwh_db.etl_audit_log TO 'role_etl';

-- 4. Buat user etl_user untuk koneksi publik Railway dengan kewajiban TLS
CREATE USER IF NOT EXISTS 'etl_user'@'%'
    IDENTIFIED BY '<ISI_PASSWORD_ETL_USER_KUAT>'
    REQUIRE SSL;

-- 5. Tetapkan role_etl sebagai role aktif default untuk etl_user
GRANT 'role_etl' TO 'etl_user'@'%';
SET DEFAULT ROLE 'role_etl' TO 'etl_user'@'%';

FLUSH PRIVILEGES;
