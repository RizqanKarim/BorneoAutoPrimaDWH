-- =============================================================================
-- 04_create_mart_views.sql
-- Borneo Auto Prima Data Warehouse - 2 Data Mart Logis dalam 3 SQL Views
-- Database: mart_db (dibaca oleh Power BI via akun bi_reader)
-- Target: MySQL 8.4.3
-- =============================================================================

USE mart_db;

-- -----------------------------------------------------------------------------
-- 1. Inventaris Mart: vw_mart_inventaris
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_mart_inventaris AS
SELECT
    fum.fact_unit_key,
    fum.source_dataset_id,
    fum.source_row_number,
    dw_mfg.tahun            AS manufacturing_year,
    dw_reg.tahun            AS registration_year,
    dm.mobil_key,
    dm.car_name_clean,
    dm.brand,
    dm.model,
    dm.fuel_type,
    dm.seats,
    dt.transmission,
    dk.ownership,
    dk.ownership_order,
    da.insurance_validity,
    fum.kms_driven,
    fum.engine_cc,
    fum.mileage_kmpl,
    fum.torque_nm,
    fum.usia_kendaraan,
    fum.kms_per_tahun,
    fum.dq_flag,
    fum.unit_count,
    fum.batch_id
FROM dwh_db.Fact_Unit_Mobil AS fum
INNER JOIN dwh_db.Dim_Waktu AS dw_mfg
    ON fum.manufacturing_waktu_key = dw_mfg.waktu_key
LEFT JOIN dwh_db.Dim_Waktu AS dw_reg
    ON fum.registration_waktu_key = dw_reg.waktu_key
INNER JOIN dwh_db.Dim_Mobil AS dm
    ON fum.mobil_key = dm.mobil_key
INNER JOIN dwh_db.Dim_Transmisi AS dt
    ON fum.transmisi_key = dt.transmisi_key
INNER JOIN dwh_db.Dim_Kepemilikan AS dk
    ON fum.kepemilikan_key = dk.kepemilikan_key
INNER JOIN dwh_db.Dim_Asuransi AS da
    ON fum.asuransi_key = da.asuransi_key;

-- -----------------------------------------------------------------------------
-- 2. Analisis BBM Mart (Bagian 1): vw_mart_harga_bbm
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_mart_harga_bbm AS
SELECT
    fhb.fact_harga_bbm_key,
    dw.tahun AS tahun_harga,
    dn.country,
    dth.price_tier,
    dth.tier_order,
    fhb.gasoline_usd_per_liter,
    fhb.diesel_usd_per_liter,
    fhb.selisih_harga_bbm_usd,
    fhb.inflation_deflator_2024,
    fhb.gasoline_real_2024usd,
    fhb.diesel_real_2024usd,
    fhb.oil_price_shock_idx,
    fhb.batch_id
FROM dwh_db.Fact_Harga_BBM AS fhb
INNER JOIN dwh_db.Dim_Waktu AS dw
    ON fhb.waktu_key = dw.waktu_key
INNER JOIN dwh_db.Dim_Negara AS dn
    ON fhb.negara_key = dn.negara_key
INNER JOIN dwh_db.Dim_Tingkat_Harga AS dth
    ON fhb.tingkat_harga_key = dth.tingkat_harga_key;

-- -----------------------------------------------------------------------------
-- 3. Analisis BBM Mart (Bagian 2): vw_mart_biaya_bbm_unit
-- Join Fact_Biaya_BBM_Unit <-> Fact_Harga_BBM dikunci tepat pada (waktu_key, negara_key)
-- yang merupakan UNIQUE KEY di Fact_Harga_BBM sehingga bebas fan-out / penggandaan baris.
-- -----------------------------------------------------------------------------
CREATE OR REPLACE VIEW vw_mart_biaya_bbm_unit AS
SELECT
    fbb.fact_biaya_key,
    fbb.fact_unit_key,
    dw_use.tahun            AS tahun_pemakaian,
    dw_mfg.tahun            AS manufacturing_year,
    dn.country              AS negara_acuan,
    dm.mobil_key,
    dm.car_name_clean,
    dm.brand,
    dm.model,
    dm.fuel_type,
    dm.seats,
    fum.engine_cc,
    fum.mileage_kmpl,
    fum.kms_driven,
    fum.kms_per_tahun,
    dth.price_tier          AS tingkat_harga_bensin,
    dth.tier_order,
    fhb.oil_price_shock_idx,
    fhb.inflation_deflator_2024,
    fbb.harga_bbm_usd_per_liter,
    fbb.harga_bbm_real_2024usd_per_liter,
    fbb.estimasi_jarak_tempuh_km,
    fbb.biaya_bbm_per_km_usd,
    fbb.biaya_bbm_per_km_real_2024usd,
    fbb.estimasi_total_biaya_bbm_usd,
    fbb.batch_id
FROM dwh_db.Fact_Biaya_BBM_Unit AS fbb
INNER JOIN dwh_db.Fact_Unit_Mobil AS fum
    ON fbb.fact_unit_key = fum.fact_unit_key
INNER JOIN dwh_db.Dim_Mobil AS dm
    ON fbb.mobil_key = dm.mobil_key
INNER JOIN dwh_db.Dim_Waktu AS dw_use
    ON fbb.waktu_key = dw_use.waktu_key
INNER JOIN dwh_db.Dim_Waktu AS dw_mfg
    ON fum.manufacturing_waktu_key = dw_mfg.waktu_key
INNER JOIN dwh_db.Dim_Negara AS dn
    ON fbb.negara_key = dn.negara_key
INNER JOIN dwh_db.Fact_Harga_BBM AS fhb
    ON fbb.waktu_key = fhb.waktu_key
   AND fbb.negara_key = fhb.negara_key
INNER JOIN dwh_db.Dim_Tingkat_Harga AS dth
    ON fhb.tingkat_harga_key = dth.tingkat_harga_key;
