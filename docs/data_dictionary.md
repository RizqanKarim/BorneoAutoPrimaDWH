# Data Dictionary — Borneo Auto Prima Data Warehouse

Dokumen ini mendefinisikan struktur tabel final untuk tiga database (`staging_db`, `dwh_db`, dan `mart_db`) pada MySQL 8.4.3 (engine **InnoDB**) dengan pendekatan **Kimball Galaxy Schema (SCD Type 1)**.

---

## 1. Pemetaan Istilah Laporan ke Nama Fisik Database

| Istilah / Nama pada Laporan Bab II | Nama Fisik Database | Keterangan |
|---|---|---|
| Tabel log audit ETL (Subbab 2.8 & Gambar 2.10) | `dwh_db.etl_audit_log` | Ditempatkan di `dwh_db` sesuai Gambar 2.10 laporan Bab II |
| Staging unit mentah | `staging_db.staging_unit_raw` | Seluruh `1.553` baris raw per batch |
| Staging BBM mentah | `staging_db.staging_bbm_raw` | Seluruh `2.525` baris raw (`13` kolom utuh) per batch |
| Staging unit ditolak *(tambahan teknis)* | `staging_db.staging_unit_rejected` | Baris gagal validasi fatal + `reject_reason` |
| Staging unit bersih | `staging_db.staging_unit_clean` | Data unit bersih, deduplikasi, & flag kualitas |
| Staging BBM bersih | `staging_db.staging_bbm_clean` | Data BBM bersih (`7` kolom ruang lingkup + ukuran turunan) |
| `unit_key` (Tabel 2.4) | `fact_unit_key` | PK `Fact_Unit_Mobil` |
| `harga_key` (Tabel 2.4) | `fact_harga_bbm_key` | PK `Fact_Harga_BBM` |
| `biaya_key` (Tabel 2.4) | `fact_biaya_key` | PK `Fact_Biaya_BBM_Unit` |
| `Dim_Mobil.tahun_pembuatan` (Tabel 2.5) | `Fact_Unit_Mobil.manufacturing_waktu_key` | Direferensikan melalui `Dim_Waktu` agar tidak duplikat |

---

## 2. Database `staging_db` (Bronze & Silver)

### 2.1 Bronze Layer (Raw — Seluruh Kolom Sumber Utuh)
- **`staging_unit_raw`**: Menyimpan seluruh `1.553` baris dan `13` kolom dari `Used Car Dataset-selected-columns.csv` apa adanya (termasuk `max_power(bhp)`), ditambah `raw_row_id` (`INT AUTO_INCREMENT PK`, teknis per batch), `source_dataset_id` (`VARCHAR(50) NOT NULL`), `source_row_number` (`INT NOT NULL`), `row_hash` (`CHAR(64) NOT NULL`, SHA-256 isi baris raw), `source_file_hash` (`CHAR(64) NOT NULL`, SHA-256 file CSV), `batch_id`, `source_filename`, `load_timestamp`.
- **`staging_bbm_raw`**: Menyimpan seluruh `2.525` baris dan seluruh `13` kolom dari `oil dataset.csv` apa adanya, ditambah `raw_row_id` (`INT AUTO_INCREMENT PK`), `source_dataset_id`, `source_row_number`, `row_hash`, `source_file_hash` (`CHAR(64) NOT NULL`), `batch_id`, `source_filename`, `load_timestamp`.
- **`staging_unit_rejected`**: Menampung baris gagal validasi fatal (mis. pergeseran kolom) beserta `raw_row_id`, `source_dataset_id`, `source_row_number`, `row_hash`, seluruh kolom raw, `reject_reason` (`VARCHAR(255)`), `batch_id`, `load_timestamp`.

### 2.2 Silver Layer (Clean)
- **`staging_unit_clean`**: Data mobil hasil pembersihan, standardisasi, ekstraksi `brand` & `model`, penandaan duplikat (`is_exact_duplicate`, `duplicate_group_id`), flag kualitas data (`dq_flag`, `dq_notes`), serta identitas stabil `(source_dataset_id, source_row_number)`, `row_hash`, `source_raw_row_id`, `batch_id`, `source_filename`, `load_timestamp`. *(Kolom `max_power(bhp)` tidak diteruskan ke Gold karena keterbatasan kualitas data).*
- **`staging_bbm_clean`**: Hanya memuat **7 kolom ruang lingkup** (`year`, `country`, `gasoline_usd_per_liter`, `diesel_usd_per_liter`, `inflation_deflator_2024`, `oil_price_shock_idx`, `price_tier`) beserta kolom turunan (`selisih_harga_bbm_usd`, `gasoline_real_2024usd`, `diesel_real_2024usd`) + lineage (`source_dataset_id`, `source_row_number`, `row_hash`, `source_raw_row_id`, `batch_id`, `source_filename`, `load_timestamp`).

---

## 3. Database `dwh_db` (Gold — Galaxy Schema, SCD Type 1, & Audit)

### 3.0 `etl_audit_log` (Audit & Data Lineage di `dwh_db`)
Ditempatkan di `dwh_db` sesuai Gambar 2.10 laporan Bab II. Satu `batch_id` dapat memiliki banyak baris log (satu baris per tahap ETL). `role_etl` memiliki hak `SELECT`, `INSERT`, dan `UPDATE` pada tabel ini.

| Kolom | Tipe Data | Constraint | Keterangan |
|---|---|---|---|
| `log_id` | `BIGINT` | `AUTO_INCREMENT PRIMARY KEY` | Surrogate key log |
| `batch_id` | `VARCHAR(64)` | `NOT NULL`, `INDEX (idx_etl_audit_batch)` | ID eksekusi batch ETL |
| `stage_name` | `VARCHAR(50)` | `NOT NULL` | `EXTRACT`, `TRANSFORM`, `LOAD_DIM`, `LOAD_FACT`, `REFRESH_MART` |
| `source_filename` | `VARCHAR(255)` | `NULL` | Nama file CSV sumber |
| `source_file_hash` | `CHAR(64)` | `NULL` | SHA-256 file CSV sumber untuk deteksi perubahan versi dataset |
| `rows_input` | `INT` | `NOT NULL DEFAULT 0` | Jumlah baris masuk |
| `rows_valid` | `INT` | `NOT NULL DEFAULT 0` | Jumlah baris lolos validasi |
| `rows_rejected` | `INT` | `NOT NULL DEFAULT 0` | Jumlah baris ditolak |
| `status` | `VARCHAR(20)` | `NOT NULL` | `RUNNING`, `SUCCESS`, `FAILED`, `ROLLED_BACK`, `HALTED_HASH_CHANGE` |
| `error_message` | `TEXT` | `NULL` | Pesan error / peringatan perubahan hash file |
| `started_at` | `DATETIME` | `NOT NULL` | Waktu mulai |
| `finished_at` | `DATETIME` | `NULL` | Waktu selesai |

### 3.1 Tabel Dimensi (7 Tabel)

1. **`Dim_Waktu`** *(Conformed Dimension — Role-Playing)*
   - `waktu_key` (`INT AUTO_INCREMENT PRIMARY KEY`)
   - `tahun` (`SMALLINT NOT NULL UNIQUE`) — rentang `1924`–`2024` *(sesuai batasan laporan Bab II: hanya atribut tahun)*
   - `batch_id`, `updated_at`
2. **`Dim_Mobil`** *(Conformed Dimension — Atribut Deskriptif)*
   - `mobil_key` (`INT AUTO_INCREMENT PRIMARY KEY`)
   - `car_name_clean` (`VARCHAR(255) NOT NULL`)
   - `brand` (`VARCHAR(80) NOT NULL`)
   - `model` (`VARCHAR(150) NOT NULL`)
   - `fuel_type` (`VARCHAR(20) NOT NULL`) — `Petrol`, `Diesel`, `CNG`
   - `seats` (`TINYINT NOT NULL`) — nilai valid `{4, 5, 6, 7, 8}`
   - **Composite Business Key:** `UNIQUE (car_name_clean, fuel_type, seats)`
   - `batch_id`, `updated_at`
3. **`Dim_Negara`** *(Conformed Dimension)*
   - `negara_key` (`INT AUTO_INCREMENT PRIMARY KEY`)
   - `country` (`VARCHAR(100) NOT NULL UNIQUE`) — 25 negara *(sesuai batasan laporan Bab II: hanya atribut nama negara; `iso3`, `currency_code`, `region` tidak dimasukkan ke Gold)*
   - `batch_id`, `updated_at`
4. **`Dim_Tingkat_Harga`**
   - `tingkat_harga_key` (`INT AUTO_INCREMENT PRIMARY KEY`)
   - `price_tier` (`VARCHAR(50) NOT NULL UNIQUE`) — kategori **harga bensin (`gasoline_usd_per_liter`)**, bukan solar
   - `tier_order` (`TINYINT NOT NULL`) — `1`–`5`
   - `batch_id`, `updated_at`
5. **`Dim_Transmisi`**
   - `transmisi_key` (`INT AUTO_INCREMENT PRIMARY KEY`)
   - `transmission` (`VARCHAR(30) NOT NULL UNIQUE`) — `Manual`, `Automatic`
   - `batch_id`, `updated_at`
6. **`Dim_Kepemilikan`**
   - `kepemilikan_key` (`INT AUTO_INCREMENT PRIMARY KEY`)
   - `ownership` (`VARCHAR(30) NOT NULL UNIQUE`) — `First Owner`, `Second Owner`, `Third Owner`, `Fifth Owner`
   - `ownership_order` (`TINYINT NOT NULL`) — `1`, `2`, `3`, `5`
   - `batch_id`, `updated_at`
7. **`Dim_Asuransi`**
   - `asuransi_key` (`INT AUTO_INCREMENT PRIMARY KEY`)
   - `insurance_validity` (`VARCHAR(50) NOT NULL UNIQUE`) — `Comprehensive`, `Third Party`, `Zero Dep`, `Not Available`
   - `batch_id`, `updated_at`

### 3.2 Tabel Fakta (3 Tabel)

#### 1) `Fact_Unit_Mobil`
- **Grain:** Satu baris untuk satu rekaman kendaraan yang lolos validasi dan deduplikasi (`is_exact_duplicate = 0`, 1 perwakilan per kelompok duplikat).
- **Stable Source Key:** `UNIQUE (source_dataset_id, source_row_number)` (`uq_fact_unit_source`).
- **Composite Index Target FK:** `UNIQUE (fact_unit_key, mobil_key)` (`uq_fact_unit_mobil_pair`).

| Kolom | Tipe Data | Constraint | Keterangan |
|---|---|---|---|
| `fact_unit_key` | `INT` | `AUTO_INCREMENT PRIMARY KEY` | Surrogate key fakta |
| `manufacturing_waktu_key` | `INT` | `NOT NULL FK -> Dim_Waktu(waktu_key)` | Role-playing tahun pembuatan |
| `registration_waktu_key` | `INT` | `NULL FK -> Dim_Waktu(waktu_key)` | Role-playing tahun registrasi |
| `mobil_key` | `INT` | `NOT NULL FK -> Dim_Mobil(mobil_key)` | Profil deskriptif mobil |
| `transmisi_key` | `INT` | `NOT NULL FK -> Dim_Transmisi(transmisi_key)` | Jenis transmisi |
| `kepemilikan_key` | `INT` | `NOT NULL FK -> Dim_Kepemilikan(kepemilikan_key)` | Status kepemilikan |
| `asuransi_key` | `INT` | `NOT NULL FK -> Dim_Asuransi(asuransi_key)` | Status asuransi |
| `source_dataset_id` | `VARCHAR(50)` | `NOT NULL` | Bagian 1/2 stable source key |
| `source_row_number` | `INT` | `NOT NULL` | Bagian 2/2 stable source key |
| `row_hash` | `CHAR(64)` | `NOT NULL` | Hash isi baris raw untuk deteksi perubahan |
| `kms_driven` | `INT` | `NOT NULL` | Total odometer (km), validasi `> 0` |
| `engine_cc` | `INT` | `NULL` | Kapasitas mesin valid (`500`–`6.500` cc; `NULL` jika anomali) |
| `mileage_kmpl` | `DECIMAL(6,2)` | `NULL` | Efisiensi konsumsi BBM (`> 0` dan `<= 50`; `NULL` jika anomali) |
| `torque_nm` | `DECIMAL(8,2)` | `NULL` | Torsi (`<= 1.000` Nm; `NULL` jika anomali) |
| `usia_kendaraan` | `SMALLINT` | `NOT NULL` | `2024 - manufacturing_year` |
| `kms_per_tahun` | `DECIMAL(10,2)` | `NOT NULL` | Estimasi annualisasi odometer (`kms_driven / GREATEST(2024 - manufacturing_year, 1)`) |
| `dq_flag` | `VARCHAR(80)` | `NOT NULL` | Flag kualitas/outlier (mis. `VALID`, `PARTIAL_NULL_ANOMALY`, `OUTLIER_KMS_WARNING`) |
| `unit_count` | `TINYINT` | `NOT NULL DEFAULT 1` | Hitungan unit (`1`) |
| `batch_id` | `VARCHAR(64)` | `NOT NULL` | Lineage batch ETL |

#### 2) `Fact_Harga_BBM`
- **Grain:** Satu baris untuk satu negara pada satu tahun (`1924`–`2024`, 25 negara = `2.525` baris).
- **Unique Constraint Grain:** `UNIQUE (waktu_key, negara_key)` (`uq_fact_harga_bbm_grain`).

| Kolom | Tipe Data | Constraint | Keterangan |
|---|---|---|---|
| `fact_harga_bbm_key` | `INT` | `AUTO_INCREMENT PRIMARY KEY` | Surrogate key fakta |
| `waktu_key` | `INT` | `NOT NULL FK -> Dim_Waktu(waktu_key)` | Tahun harga BBM |
| `negara_key` | `INT` | `NOT NULL FK -> Dim_Negara(negara_key)` | Negara |
| `tingkat_harga_key` | `INT` | `NOT NULL FK -> Dim_Tingkat_Harga(tingkat_harga_key)` | Kategori tingkat harga bensin |
| `gasoline_usd_per_liter` | `DECIMAL(10,4)` | `NOT NULL` | Harga bensin nominal (USD/liter) |
| `diesel_usd_per_liter` | `DECIMAL(10,4)` | `NOT NULL` | Harga solar nominal (USD/liter) |
| `selisih_harga_bbm_usd` | `DECIMAL(10,4)` | `NOT NULL` | `diesel_usd_per_liter - gasoline_usd_per_liter` (positif = solar lebih mahal) |
| `inflation_deflator_2024` | `DECIMAL(10,4)` | `NOT NULL` | Deflator inflasi dasar 2024 |
| `gasoline_real_2024usd` | `DECIMAL(10,4)` | `NOT NULL` | `gasoline_usd_per_liter * inflation_deflator_2024` |
| `diesel_real_2024usd` | `DECIMAL(10,4)` | `NOT NULL` | `diesel_usd_per_liter * inflation_deflator_2024` |
| `oil_price_shock_idx` | `DECIMAL(6,2)` | `NOT NULL` | Indeks guncangan harga minyak |
| `batch_id` | `VARCHAR(64)` | `NOT NULL` | Lineage batch ETL |

#### 3) `Fact_Biaya_BBM_Unit`
- **Grain (Multi-Tahun):** Satu rekaman kendaraan pada satu tahun pemakaian (`manufacturing_year + 1` s.d. `2024`, jumlah periode = `2024 - manufacturing_year`) dengan negara acuan `Indonesia` (kardinalitas `Fact_Unit_Mobil` → `Fact_Biaya_BBM_Unit` = **`1:N`**). Contoh: `manufacturing_year = 2020` menghasilkan `4` baris untuk tahun `2021`, `2022`, `2023`, dan `2024`.
- **Unique Constraint Grain:** `UNIQUE (fact_unit_key, waktu_key, negara_key)` (`uq_fact_biaya_bbm_grain`).
- **Composite FK:** `FOREIGN KEY (fact_unit_key, mobil_key) REFERENCES Fact_Unit_Mobil(fact_unit_key, mobil_key)` untuk menjamin `mobil_key` selalu konsisten.

| Kolom | Tipe Data | Constraint | Keterangan |
|---|---|---|---|
| `fact_biaya_key` | `INT` | `AUTO_INCREMENT PRIMARY KEY` | Surrogate key fakta |
| `fact_unit_key` | `INT` | `NOT NULL FK -> Fact_Unit_Mobil(fact_unit_key)` | Bagian 1/3 grain unik |
| `mobil_key` | `INT` | `NOT NULL FK -> Dim_Mobil(mobil_key)` | Conformed dimension profil kendaraan |
| `waktu_key` | `INT` | `NOT NULL FK -> Dim_Waktu(waktu_key)` | Tahun pemakaian (`manufacturing_year + 1`..`2024`, bagian 2/3 grain unik) |
| `negara_key` | `INT` | `NOT NULL FK -> Dim_Negara(negara_key)` | Negara acuan `Indonesia` (bagian 3/3 grain unik) |
| `harga_bbm_usd_per_liter` | `DECIMAL(10,4)` | `NULL` | Gasoline (`Petrol`), Diesel (`Diesel`), `NULL` (`CNG`) |
| `harga_bbm_real_2024usd_per_liter` | `DECIMAL(10,4)` | `NULL` | Harga riil (`harga_bbm_usd_per_liter * inflation_deflator_2024`), `NULL` (`CNG`) |
| `estimasi_jarak_tempuh_km` | `DECIMAL(12,2)` | `NOT NULL` | Estimasi annualisasi odometer (`kms_per_tahun`), **bukan** histori aktual tahunan |
| `biaya_bbm_per_km_usd` | `DECIMAL(10,6)` | `NULL` | `harga_bbm_usd_per_liter / mileage_kmpl` |
| `biaya_bbm_per_km_real_2024usd` | `DECIMAL(10,6)` | `NULL` | `harga_bbm_real_2024usd_per_liter / mileage_kmpl` |
| `estimasi_total_biaya_bbm_usd` | `DECIMAL(12,2)` | `NULL` | `(estimasi_jarak_tempuh_km / mileage_kmpl) * harga_bbm_usd_per_liter` |
| `batch_id` | `VARCHAR(64)` | `NOT NULL` | Lineage batch ETL |

---

## 4. Database `mart_db` (Gold — 2 Data Mart Logis dalam 3 View Power BI)

1. **`vw_mart_inventaris` (Inventaris Mart):** `Fact_Unit_Mobil` + `Dim_Waktu` (role-playing manufaktur & registrasi) + `Dim_Mobil` + `Dim_Transmisi` + `Dim_Kepemilikan` + `Dim_Asuransi`.
2. **`vw_mart_harga_bbm` (Analisis BBM Mart):** `Fact_Harga_BBM` + `Dim_Waktu` + `Dim_Negara` + `Dim_Tingkat_Harga`.
3. **`vw_mart_biaya_bbm_unit` (Analisis BBM Mart):** `Fact_Biaya_BBM_Unit` + `Fact_Unit_Mobil` + `Dim_Mobil` + `Dim_Waktu` + `Dim_Negara` + `Fact_Harga_BBM` (di-join tepat pada `(waktu_key, negara_key)` yang unik sehingga tidak terjadi perkalian baris).
