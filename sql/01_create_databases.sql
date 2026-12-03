-- =============================================================================
-- 01_create_databases.sql
-- Borneo Auto Prima Data Warehouse - Inisialisasi 3 Database
-- Target: MySQL 8.4.3 (InnoDB, utf8mb4)
-- =============================================================================

CREATE DATABASE IF NOT EXISTS staging_db
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

CREATE DATABASE IF NOT EXISTS dwh_db
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

CREATE DATABASE IF NOT EXISTS mart_db
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;
