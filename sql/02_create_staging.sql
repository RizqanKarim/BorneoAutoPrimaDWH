-- =============================================================================
-- 02_create_staging.sql
-- Borneo Auto Prima Data Warehouse - Tabel Bronze (Raw/Rejected) & Silver (Clean)
-- Target: MySQL 8.4.3 (InnoDB, utf8mb4)
-- =============================================================================

USE staging_db;

-- -----------------------------------------------------------------------------
-- 1. Bronze: staging_unit_raw (13 kolom sumber utuh + lineage)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS staging_unit_raw (
    raw_row_id           INT AUTO_INCREMENT PRIMARY KEY,
    source_dataset_id    VARCHAR(50)  NOT NULL,
    source_row_number    INT          NOT NULL,
    row_hash             CHAR(64)     NOT NULL,
    source_file_hash     CHAR(64)     NOT NULL,
    batch_id             VARCHAR(64)  NOT NULL,
    source_filename      VARCHAR(255) NOT NULL,
    load_timestamp       DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    car_name             VARCHAR(255) NULL,
    registration_year    VARCHAR(50)  NULL,
    insurance_validity   VARCHAR(100) NULL,
    fuel_type            VARCHAR(50)  NULL,
    seats                VARCHAR(50)  NULL,
    kms_driven           VARCHAR(50)  NULL,
    ownsership           VARCHAR(50)  NULL,
    transmission         VARCHAR(50)  NULL,
    manufacturing_year   VARCHAR(50)  NULL,
    mileage_kmpl_raw     VARCHAR(50)  NULL,
    engine_cc_raw        VARCHAR(50)  NULL,
    max_power_bhp_raw    VARCHAR(50)  NULL,
    torque_nm_raw        VARCHAR(50)  NULL,
    INDEX idx_stg_unit_raw_batch (batch_id),
    INDEX idx_stg_unit_raw_src (source_dataset_id, source_row_number),
    INDEX idx_stg_unit_raw_hash (row_hash)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- 2. Bronze: staging_bbm_raw (13 kolom sumber utuh + lineage)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS staging_bbm_raw (
    raw_row_id               INT AUTO_INCREMENT PRIMARY KEY,
    source_dataset_id        VARCHAR(50)  NOT NULL,
    source_row_number        INT          NOT NULL,
    row_hash                 CHAR(64)     NOT NULL,
    source_file_hash         CHAR(64)     NOT NULL,
    batch_id                 VARCHAR(64)  NOT NULL,
    source_filename          VARCHAR(255) NOT NULL,
    load_timestamp           DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    year                     VARCHAR(20)  NULL,
    country                  VARCHAR(100) NULL,
    iso3                     VARCHAR(20)  NULL,
    currency_code            VARCHAR(20)  NULL,
    region                   VARCHAR(100) NULL,
    decade                   VARCHAR(20)  NULL,
    gasoline_usd_per_liter   VARCHAR(50)  NULL,
    gasoline_usd_per_gallon  VARCHAR(50)  NULL,
    gasoline_real_2024usd    VARCHAR(50)  NULL,
    diesel_usd_per_liter     VARCHAR(50)  NULL,
    price_tier               VARCHAR(100) NULL,
    oil_price_shock_idx      VARCHAR(50)  NULL,
    inflation_deflator_2024  VARCHAR(50)  NULL,
    INDEX idx_stg_bbm_raw_batch (batch_id),
    INDEX idx_stg_bbm_raw_src (source_dataset_id, source_row_number),
    INDEX idx_stg_bbm_raw_hash (row_hash)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- 3. Bronze: staging_unit_rejected (baris gagal validasi fatal + alasan)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS staging_unit_rejected (
    rejected_id          INT AUTO_INCREMENT PRIMARY KEY,
    raw_row_id           INT          NOT NULL,
    source_dataset_id    VARCHAR(50)  NOT NULL,
    source_row_number    INT          NOT NULL,
    row_hash             CHAR(64)     NOT NULL,
    batch_id             VARCHAR(64)  NOT NULL,
    source_filename      VARCHAR(255) NOT NULL,
    load_timestamp       DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP,
    car_name             VARCHAR(255) NULL,
    registration_year    VARCHAR(50)  NULL,
    insurance_validity   VARCHAR(100) NULL,
    fuel_type            VARCHAR(50)  NULL,
    seats                VARCHAR(50)  NULL,
    kms_driven           VARCHAR(50)  NULL,
    ownsership           VARCHAR(50)  NULL,
    transmission         VARCHAR(50)  NULL,
    manufacturing_year   VARCHAR(50)  NULL,
    mileage_kmpl_raw     VARCHAR(50)  NULL,
    engine_cc_raw        VARCHAR(50)  NULL,
    max_power_bhp_raw    VARCHAR(50)  NULL,
    torque_nm_raw        VARCHAR(50)  NULL,
    reject_reason        VARCHAR(255) NOT NULL,
    INDEX idx_stg_unit_rej_batch (batch_id),
    INDEX idx_stg_unit_rej_src (source_dataset_id, source_row_number)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- 4. Silver: staging_unit_clean (tanpa max_power_bhp untuk Gold)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS staging_unit_clean (
    clean_id             INT AUTO_INCREMENT PRIMARY KEY,
    source_raw_row_id    INT           NOT NULL,
    source_dataset_id    VARCHAR(50)   NOT NULL,
    source_row_number    INT           NOT NULL,
    row_hash             CHAR(64)      NOT NULL,
    car_name_clean       VARCHAR(255)  NOT NULL,
    brand                VARCHAR(80)   NOT NULL,
    model                VARCHAR(150)  NOT NULL,
    registration_year    SMALLINT      NULL,
    manufacturing_year   SMALLINT      NOT NULL,
    insurance_validity   VARCHAR(50)   NOT NULL,
    fuel_type            VARCHAR(20)   NOT NULL,
    seats                TINYINT       NOT NULL,
    kms_driven           INT           NOT NULL,
    ownership            VARCHAR(30)   NOT NULL,
    transmission         VARCHAR(30)   NOT NULL,
    mileage_kmpl         DECIMAL(6,2)  NULL,
    engine_cc            INT           NULL,
    torque_nm            DECIMAL(8,2)  NULL,
    usia_kendaraan       SMALLINT      NOT NULL,
    kms_per_tahun        DECIMAL(10,2) NOT NULL,
    is_exact_duplicate   TINYINT(1)    NOT NULL DEFAULT 0,
    duplicate_group_id   INT           NOT NULL,
    dq_flag              VARCHAR(80)   NOT NULL,
    dq_notes             VARCHAR(255)  NULL,
    batch_id             VARCHAR(64)   NOT NULL,
    source_filename      VARCHAR(255)  NOT NULL,
    load_timestamp       DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_stg_unit_clean_src (source_dataset_id, source_row_number),
    INDEX idx_stg_unit_clean_batch (batch_id),
    INDEX idx_stg_unit_clean_dup (is_exact_duplicate),
    INDEX idx_stg_unit_clean_hash (row_hash)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- 5. Silver: staging_bbm_clean (7 kolom ruang lingkup + ukuran turunan)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS staging_bbm_clean (
    clean_id                 INT AUTO_INCREMENT PRIMARY KEY,
    source_raw_row_id        INT           NOT NULL,
    source_dataset_id        VARCHAR(50)   NOT NULL,
    source_row_number        INT           NOT NULL,
    row_hash                 CHAR(64)      NOT NULL,
    year                     SMALLINT      NOT NULL,
    country                  VARCHAR(100)  NOT NULL,
    gasoline_usd_per_liter   DECIMAL(10,4) NOT NULL,
    diesel_usd_per_liter     DECIMAL(10,4) NOT NULL,
    inflation_deflator_2024  DECIMAL(10,4) NOT NULL,
    oil_price_shock_idx      DECIMAL(6,2)  NOT NULL,
    price_tier               VARCHAR(50)   NOT NULL,
    selisih_harga_bbm_usd    DECIMAL(10,4) NOT NULL,
    gasoline_real_2024usd    DECIMAL(10,4) NOT NULL,
    diesel_real_2024usd      DECIMAL(10,4) NOT NULL,
    batch_id                 VARCHAR(64)   NOT NULL,
    source_filename          VARCHAR(255)  NOT NULL,
    load_timestamp           DATETIME      NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY uq_stg_bbm_clean_nat (year, country),
    INDEX idx_stg_bbm_clean_batch (batch_id),
    INDEX idx_stg_bbm_clean_src (source_dataset_id, source_row_number)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
