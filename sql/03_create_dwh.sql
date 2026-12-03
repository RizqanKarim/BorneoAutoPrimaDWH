-- =============================================================================
-- 03_create_dwh.sql
-- Borneo Auto Prima Data Warehouse - Gold (Kimball Galaxy Schema + Audit)
-- 7 Tabel Dimensi, 3 Tabel Fakta, etl_audit_log
-- Target: MySQL 8.4.3 (InnoDB, utf8mb4, SCD Type 1)
-- =============================================================================

USE dwh_db;

-- -----------------------------------------------------------------------------
-- 0. Tabel Audit ETL (dwh_db.etl_audit_log sesuai Gambar 2.10 Bab II)
-- -----------------------------------------------------------------------------
CREATE TABLE IF NOT EXISTS etl_audit_log (
    log_id           BIGINT AUTO_INCREMENT PRIMARY KEY,
    batch_id         VARCHAR(64)  NOT NULL,
    stage_name       VARCHAR(50)  NOT NULL,
    source_filename  VARCHAR(255) NULL,
    source_file_hash CHAR(64)     NULL,
    rows_input       INT          NOT NULL DEFAULT 0,
    rows_valid       INT          NOT NULL DEFAULT 0,
    rows_rejected    INT          NOT NULL DEFAULT 0,
    status           VARCHAR(20)  NOT NULL,
    error_message    TEXT         NULL,
    started_at       DATETIME     NOT NULL,
    finished_at      DATETIME     NULL,
    INDEX idx_etl_audit_batch (batch_id),
    INDEX idx_etl_audit_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- 1. Level 0: 7 Tabel Dimensi (SCD Type 1)
-- -----------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS Dim_Waktu (
    waktu_key  INT AUTO_INCREMENT PRIMARY KEY,
    tahun      SMALLINT    NOT NULL,
    batch_id   VARCHAR(64) NOT NULL,
    updated_at DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_dim_waktu_tahun (tahun)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS Dim_Mobil (
    mobil_key      INT AUTO_INCREMENT PRIMARY KEY,
    car_name_clean VARCHAR(255) NOT NULL,
    brand          VARCHAR(80)  NOT NULL,
    model          VARCHAR(150) NOT NULL,
    fuel_type      VARCHAR(20)  NOT NULL,
    seats          TINYINT      NOT NULL,
    batch_id       VARCHAR(64)  NOT NULL,
    updated_at     DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_dim_mobil_bk (car_name_clean, fuel_type, seats),
    INDEX idx_dim_mobil_brand (brand),
    INDEX idx_dim_mobil_fuel (fuel_type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS Dim_Negara (
    negara_key INT AUTO_INCREMENT PRIMARY KEY,
    country    VARCHAR(100) NOT NULL,
    batch_id   VARCHAR(64)  NOT NULL,
    updated_at DATETIME     NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_dim_negara_country (country)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS Dim_Tingkat_Harga (
    tingkat_harga_key INT AUTO_INCREMENT PRIMARY KEY,
    price_tier        VARCHAR(50) NOT NULL,
    tier_order        TINYINT     NOT NULL,
    batch_id          VARCHAR(64) NOT NULL,
    updated_at        DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_dim_tingkat_harga_tier (price_tier)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS Dim_Transmisi (
    transmisi_key INT AUTO_INCREMENT PRIMARY KEY,
    transmission  VARCHAR(30) NOT NULL,
    batch_id      VARCHAR(64) NOT NULL,
    updated_at    DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_dim_transmisi (transmission)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS Dim_Kepemilikan (
    kepemilikan_key INT AUTO_INCREMENT PRIMARY KEY,
    ownership       VARCHAR(30) NOT NULL,
    ownership_order TINYINT     NOT NULL,
    batch_id        VARCHAR(64) NOT NULL,
    updated_at      DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_dim_kepemilikan (ownership)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS Dim_Asuransi (
    asuransi_key       INT AUTO_INCREMENT PRIMARY KEY,
    insurance_validity VARCHAR(50) NOT NULL,
    batch_id           VARCHAR(64) NOT NULL,
    updated_at         DATETIME    NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY uq_dim_asuransi (insurance_validity)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- 2. Level 1: Fakta Dasar (Fact_Unit_Mobil, Fact_Harga_BBM)
-- -----------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS Fact_Unit_Mobil (
    fact_unit_key           INT AUTO_INCREMENT PRIMARY KEY,
    manufacturing_waktu_key INT           NOT NULL,
    registration_waktu_key  INT           NULL,
    mobil_key               INT           NOT NULL,
    transmisi_key           INT           NOT NULL,
    kepemilikan_key         INT           NOT NULL,
    asuransi_key            INT           NOT NULL,
    source_dataset_id       VARCHAR(50)   NOT NULL,
    source_row_number       INT           NOT NULL,
    row_hash                CHAR(64)      NOT NULL,
    kms_driven              INT           NOT NULL,
    engine_cc               INT           NULL,
    mileage_kmpl            DECIMAL(6,2)  NULL,
    torque_nm               DECIMAL(8,2)  NULL,
    usia_kendaraan          SMALLINT      NOT NULL,
    kms_per_tahun           DECIMAL(10,2) NOT NULL,
    dq_flag                 VARCHAR(80)   NOT NULL,
    unit_count              TINYINT       NOT NULL DEFAULT 1,
    batch_id                VARCHAR(64)   NOT NULL,
    UNIQUE KEY uq_fact_unit_source (source_dataset_id, source_row_number),
    UNIQUE KEY uq_fact_unit_mobil_pair (fact_unit_key, mobil_key),
    INDEX idx_fact_unit_mfg_waktu (manufacturing_waktu_key),
    INDEX idx_fact_unit_reg_waktu (registration_waktu_key),
    INDEX idx_fact_unit_mobil (mobil_key),
    INDEX idx_fact_unit_transmisi (transmisi_key),
    INDEX idx_fact_unit_kepemilikan (kepemilikan_key),
    INDEX idx_fact_unit_asuransi (asuransi_key),
    INDEX idx_fact_unit_batch (batch_id),
    CONSTRAINT fk_fact_unit_mfg_waktu
        FOREIGN KEY (manufacturing_waktu_key) REFERENCES Dim_Waktu (waktu_key)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_fact_unit_reg_waktu
        FOREIGN KEY (registration_waktu_key) REFERENCES Dim_Waktu (waktu_key)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_fact_unit_mobil
        FOREIGN KEY (mobil_key) REFERENCES Dim_Mobil (mobil_key)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_fact_unit_transmisi
        FOREIGN KEY (transmisi_key) REFERENCES Dim_Transmisi (transmisi_key)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_fact_unit_kepemilikan
        FOREIGN KEY (kepemilikan_key) REFERENCES Dim_Kepemilikan (kepemilikan_key)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_fact_unit_asuransi
        FOREIGN KEY (asuransi_key) REFERENCES Dim_Asuransi (asuransi_key)
        ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS Fact_Harga_BBM (
    fact_harga_bbm_key      INT AUTO_INCREMENT PRIMARY KEY,
    waktu_key               INT           NOT NULL,
    negara_key              INT           NOT NULL,
    tingkat_harga_key       INT           NOT NULL,
    gasoline_usd_per_liter  DECIMAL(10,4) NOT NULL,
    diesel_usd_per_liter    DECIMAL(10,4) NOT NULL,
    selisih_harga_bbm_usd   DECIMAL(10,4) NOT NULL,
    inflation_deflator_2024 DECIMAL(10,4) NOT NULL,
    gasoline_real_2024usd   DECIMAL(10,4) NOT NULL,
    diesel_real_2024usd     DECIMAL(10,4) NOT NULL,
    oil_price_shock_idx     DECIMAL(6,2)  NOT NULL,
    batch_id                VARCHAR(64)   NOT NULL,
    UNIQUE KEY uq_fact_harga_bbm_grain (waktu_key, negara_key),
    INDEX idx_fact_harga_waktu (waktu_key),
    INDEX idx_fact_harga_negara (negara_key),
    INDEX idx_fact_harga_tingkat (tingkat_harga_key),
    INDEX idx_fact_harga_batch (batch_id),
    CONSTRAINT fk_fact_harga_waktu
        FOREIGN KEY (waktu_key) REFERENCES Dim_Waktu (waktu_key)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_fact_harga_negara
        FOREIGN KEY (negara_key) REFERENCES Dim_Negara (negara_key)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_fact_harga_tingkat
        FOREIGN KEY (tingkat_harga_key) REFERENCES Dim_Tingkat_Harga (tingkat_harga_key)
        ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- -----------------------------------------------------------------------------
-- 3. Level 2: Fakta Turunan (Fact_Biaya_BBM_Unit - Multi-Tahun mfg+1..2024)
-- -----------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS Fact_Biaya_BBM_Unit (
    fact_biaya_key                   INT AUTO_INCREMENT PRIMARY KEY,
    fact_unit_key                    INT           NOT NULL,
    mobil_key                        INT           NOT NULL,
    waktu_key                        INT           NOT NULL,
    negara_key                       INT           NOT NULL,
    harga_bbm_usd_per_liter          DECIMAL(10,4) NULL,
    harga_bbm_real_2024usd_per_liter DECIMAL(10,4) NULL,
    estimasi_jarak_tempuh_km         DECIMAL(12,2) NOT NULL,
    biaya_bbm_per_km_usd             DECIMAL(10,6) NULL,
    biaya_bbm_per_km_real_2024usd    DECIMAL(10,6) NULL,
    estimasi_total_biaya_bbm_usd     DECIMAL(12,2) NULL,
    batch_id                         VARCHAR(64)   NOT NULL,
    UNIQUE KEY uq_fact_biaya_bbm_grain (fact_unit_key, waktu_key, negara_key),
    INDEX idx_fact_biaya_unit (fact_unit_key),
    INDEX idx_fact_biaya_mobil (mobil_key),
    INDEX idx_fact_biaya_waktu_negara (waktu_key, negara_key),
    INDEX idx_fact_biaya_negara (negara_key),
    INDEX idx_fact_biaya_batch (batch_id),
    CONSTRAINT fk_fact_biaya_unit
        FOREIGN KEY (fact_unit_key) REFERENCES Fact_Unit_Mobil (fact_unit_key)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_fact_biaya_mobil
        FOREIGN KEY (mobil_key) REFERENCES Dim_Mobil (mobil_key)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_fact_biaya_unit_mobil_pair
        FOREIGN KEY (fact_unit_key, mobil_key) REFERENCES Fact_Unit_Mobil (fact_unit_key, mobil_key)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_fact_biaya_waktu
        FOREIGN KEY (waktu_key) REFERENCES Dim_Waktu (waktu_key)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_fact_biaya_negara
        FOREIGN KEY (negara_key) REFERENCES Dim_Negara (negara_key)
        ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
