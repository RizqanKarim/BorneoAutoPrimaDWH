# Data Mapping — Borneo Auto Prima Data Warehouse

Dokumen ini memetakan alur transformasi kolom dari sumber **Bronze (Raw)** → **Silver (Clean)** → **Gold (DWH & Data Mart)**.

---

## 1. Mapping `Used Car Dataset-selected-columns.csv`

| Kolom Raw (`stg_used_cars_raw`) | Transformasi ke Silver (`stg_used_cars_clean`) | Target Gold (`dwh_db`) |
|---|---|---|
| *(Metadata baris CSV)* | Simpan `source_row_number` di raw; teruskan `raw_row_id` sebagai `source_raw_row_id` di clean | `Fact_Unit_Mobil.source_raw_row_id` |
| `car_name` | Trim spasi; ekstrak `brand` (kata setelah tahun 4 digit) & `model` | `Dim_Mobil.car_name_clean`, `Dim_Mobil.brand`, `Dim_Mobil.model` |
| `registration_year` | Ekstrak tahun 4 digit: `MMM-YY` (`Jul-17` → `2017`), `YYYY` (`2014` → `2014`); nilai non-tahun → cek pergeseran kolom / rejected | `Dim_Waktu.tahun` → `Fact_Unit_Mobil.registration_waktu_key` |
| `insurance_validity` | Normalisasi `'Third Party insurance'` → `'Third Party'`; validasi (`Comprehensive`, `Third Party`, `Zero Dep`, `Not Available`) | `Dim_Asuransi.insurance_validity` |
| `fuel_type` | Validasi nilai sah (`Petrol`, `Diesel`, `CNG`); nilai lain (mis. `'5 Seats'`) → cek pergeseran kolom / rejected | `Dim_Mobil.fuel_type` |
| `seats` | Cast integer; validasi nilai sah hasil profiling **`{4, 5, 6, 7, 8}`**; nilai di luar daftar (mis. `67000`) → cek pergeseran kolom / rejected | `Dim_Mobil.seats` |
| `kms_driven` | Cast integer; validasi `> 0` | `Fact_Unit_Mobil.kms_driven` |
| `ownsership` | Rename kolom → `ownership`; validasi (`First Owner`, `Second Owner`, `Third Owner`, `Fifth Owner`); nilai `'cc'`/`YYYY` → cek pergeseran kolom / rejected | `Dim_Kepemilikan.ownership` |
| `transmission` | Validasi (`Manual`, `Automatic`); nilai tahun / `'Power Windows Front'` → cek pergeseran kolom / rejected | `Dim_Transmisi.transmission` |
| `manufacturing_year` | Cast `SMALLINT` 4 digit (`2007`–`2023`); nilai teks fitur (`'Power Steering'`, dll.) → cek pergeseran kolom / rejected | `Dim_Waktu.tahun` → `Fact_Unit_Mobil.manufacturing_waktu_key` |
| `mileage(kmpl)` | Cast decimal; jika `> 50` (indikasi pergeseran `engine(cc)`) → set `NULL` + `dq_flag` | `Fact_Unit_Mobil.mileage_kmpl` |
| `engine(cc)` | Cast integer; jika `< 500` atau `> 10.000` → set `NULL` + `dq_flag` | `Fact_Unit_Mobil.engine_cc` |
| `max_power(bhp)` | **Tidak dipakai** (100% identik dengan `engine(cc)` di sumber) → set `NULL` | `Fact_Unit_Mobil.max_power_bhp` (`NULL`) |
| `torque(Nm)` | Cast decimal; jika `> 1.000` (artefak desimal/RPM) → set `NULL` + `dq_flag` | `Fact_Unit_Mobil.torque_nm` |
| *(Kolom Turunan)* | `usia_kendaraan = 2024 - manufacturing_year`; `kms_per_tahun = kms_driven / GREATEST(2024 - manufacturing_year, 1)` | `Fact_Unit_Mobil.usia_kendaraan`, `Fact_Unit_Mobil.kms_per_tahun` |

---

## 2. Mapping `oil dataset.csv`

| Kolom Raw (`stg_oil_prices_raw`) | Transformasi ke Silver (`stg_oil_prices_clean`) | Target Gold (`dwh_db`) |
|---|---|---|
| *(Metadata baris CSV)* | Simpan `source_row_number` di raw; teruskan `raw_row_id` sebagai `source_raw_row_id` di clean | Lineage batch di `staging_db` |
| `year` | Cast `SMALLINT`, validasi `1924`–`2024` | `Dim_Waktu.tahun` → `Fact_Harga_BBM.waktu_key` |
| `decade` | Trim string (`1920s`–`2020s`) | `Dim_Waktu.dekade` |
| `country` | Trim string (25 negara) | `Dim_Negara.country` → `Fact_Harga_BBM.negara_key` |
| `iso3` | Trim, uppercase `CHAR(3)` | `Dim_Negara.iso3` |
| `currency_code` | Trim, uppercase `CHAR(3)` | `Dim_Negara.currency_code` |
| `region` | Trim string | `Dim_Negara.region` |
| `price_tier` | Trim string; tambahkan `tier_order` (`1`–`5`) dan batas numerik | `Dim_Tingkat_Harga.*` → `Fact_Harga_BBM.tingkat_harga_key` |
| `gasoline_usd_per_liter` | Cast `DECIMAL(10,4)` | `Fact_Harga_BBM.gasoline_usd_per_liter` |
| `gasoline_usd_per_gallon` | Cast `DECIMAL(10,4)` | `Fact_Harga_BBM.gasoline_usd_per_gallon` |
| `gasoline_real_2024usd` | Cast `DECIMAL(10,4)` | `Fact_Harga_BBM.gasoline_real_2024usd` |
| `diesel_usd_per_liter` | Cast `DECIMAL(10,4)` | `Fact_Harga_BBM.diesel_usd_per_liter` |
| *(Kolom Turunan)* | `gasoline_usd_per_liter - diesel_usd_per_liter` | `Fact_Harga_BBM.selisih_harga_bbm_usd` |
| `oil_price_shock_idx` | Cast `DECIMAL(6,2)` | `Fact_Harga_BBM.oil_price_shock_idx` |
| `inflation_deflator_2024` | Cast `DECIMAL(10,4)` | `Fact_Harga_BBM.inflation_deflator_2024` |

---

## 3. Mapping Integrasi `Fact_Biaya_BBM_Unit` & Data Mart (`mart_db`)

1. **Integrasi `Fact_Biaya_BBM_Unit` (Alternatif A — Tahun Acuan 2024):**
   - Mengambil setiap unit dari `Fact_Unit_Mobil` (`fact_unit_key`, `mobil_key`, `mileage_kmpl`, `kms_per_tahun`) + `Dim_Mobil` (`fuel_type`).
   - Melakukan *join* ke `Fact_Harga_BBM` tepat pada `Dim_Negara.country = 'Indonesia'` dan `Dim_Waktu.tahun = 2024` (ETL memvalidasi bahwa `waktu_key` = `2024` dan `negara_key` = `Indonesia`).
   - Meneruskan `mobil_key` dari `Fact_Unit_Mobil` ke `Fact_Biaya_BBM_Unit` sebagai *conformed dimension* (dijaga konsistensinya oleh *composite FK* `(fact_unit_key, mobil_key)`).
   - Memastikan **tepat satu** baris `Fact_Biaya_BBM_Unit` terbentuk untuk setiap baris `Fact_Unit_Mobil` yang berhasil dimuat (termasuk `CNG` dengan nilai harga/biaya `NULL`), serta menjalankan validasi kelengkapan (`COUNT(Fact_Biaya_BBM_Unit) = COUNT(Fact_Unit_Mobil)` dan tidak ada `fact_unit_key` yang tertinggal).
   - Memilih `harga_bbm_usd_per_liter`:
     - `fuel_type = 'Petrol'` → `gasoline_usd_per_liter`
     - `fuel_type = 'Diesel'` → `diesel_usd_per_liter`
     - `fuel_type = 'CNG'` → `NULL`
   - Mengisi `estimasi_jarak_tempuh_km = kms_per_tahun` (`kms_driven / GREATEST(2024 - manufacturing_year, 1)`).
   - Menghitung `biaya_bbm_per_km_usd` dan `estimasi_total_biaya_bbm_usd` (`NULL` jika `mileage_kmpl` atau `harga_bbm_usd_per_liter` bernilai `NULL`).

2. **Data Mart (`mart_db` — 2 Data Mart Logis, 3 View):**
   - **`vw_mart_inventaris` (Inventaris Mart):** `Fact_Unit_Mobil` + `Dim_Waktu` (`manufacturing_waktu_key` & `registration_waktu_key`) + `Dim_Mobil` + `Dim_Transmisi` + `Dim_Kepemilikan` + `Dim_Asuransi`.
   - **`vw_mart_harga_bbm` (Analisis BBM Mart):** `Fact_Harga_BBM` + `Dim_Waktu` + `Dim_Negara` + `Dim_Tingkat_Harga`.
   - **`vw_mart_biaya_bbm_unit` (Analisis BBM Mart):** `Fact_Biaya_BBM_Unit` + `Fact_Unit_Mobil` + `Dim_Mobil` (melalui `Fact_Biaya_BBM_Unit.mobil_key` yang konsisten dengan `Fact_Unit_Mobil.mobil_key`) + `Dim_Waktu` + `Dim_Negara` + `Fact_Harga_BBM` (join 1:1 pada `(waktu_key, negara_key)` sehingga tidak terjadi perkalian baris).
