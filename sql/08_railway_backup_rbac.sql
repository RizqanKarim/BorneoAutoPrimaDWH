-- =============================================================================
-- 08_railway_backup_rbac.sql
-- Borneo Auto Prima DWH - Rancangan Role & Akun Backup Khusus (MySQL Railway 8.4.13)
--
-- INSTRUKSI PENGGUNAAN (TEMPLATE - JANGAN DIJALANKAN OTOMATIS):
-- 1. Ganti '<ISI_PASSWORD_BACKUP_USER_KUAT>' dengan password kuat.
-- 2. Jangan pernah meng-commit password asli ke GitHub.
-- 3. Akun backup_user terpisah dari etl_user dan streamlit_reader, wajib TLS
--    (REQUIRE SSL), dan hanya memiliki hak SELECT + SHOW VIEW sesuai opsi
--    mysqldump (--single-transaction --quick --no-tablespaces --skip-triggers).
-- 4. Tidak diberikan: PROCESS, SUPER, SET_ANY_DEFINER, LOCK TABLES, EVENT,
--    TRIGGER, DROP, maupun GRANT OPTION.
-- =============================================================================

-- 1. Buat role khusus backup
CREATE ROLE IF NOT EXISTS 'role_backup';

-- 2. Hak akses minimum pada ketiga database (16 tabel InnoDB + 3 views mart_db)
GRANT SELECT, SHOW VIEW ON staging_db.* TO 'role_backup';
GRANT SELECT, SHOW VIEW ON dwh_db.*     TO 'role_backup';
GRANT SELECT, SHOW VIEW ON mart_db.*    TO 'role_backup';

-- 3. Buat user backup_user dengan kewajiban SSL
CREATE USER IF NOT EXISTS 'backup_user'@'%'
    IDENTIFIED BY '<ISI_PASSWORD_BACKUP_USER_KUAT>'
    REQUIRE SSL;

GRANT 'role_backup' TO 'backup_user'@'%';
SET DEFAULT ROLE 'role_backup' TO 'backup_user'@'%';

FLUSH PRIVILEGES;
