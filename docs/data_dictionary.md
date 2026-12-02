# Data Dictionary — Borneo Auto Prima Data Warehouse

Dokumen ini mendefinisikan struktur tabel final untuk tiga database (`staging_db`, `dwh_db`, dan `mart_db`) pada MySQL 8.4.3 (engine **InnoDB**) dengan pendekatan **Kimball Galaxy Schema (SCD Type 1)**.

---

## 1. Database `staging_db` (Bronze & Silver + Audit)

### 1.1 `etl_batch_log` (Audit & Data Lineage)
Satu `batch_id` dapat memiliki banyak baris log (satu baris per tahap ETL).

| Kolom | Tipe Data | Constraint | Keterangan |
|---|---|---|---|
| `log_id` | `BIGINT` | `AUTO_INCREMENT PRIMARY KEY` | Surrogate key log |
| `batch_id` | `VARCHAR(64)` | `NOT NULL`, `INDEX (idx_etl_batch_log_batch_id)` | ID eksekusi batch ETL (mis. `BATCH_YYYYMMDD_HHMMSS`) |
| `stage_name` | `VARCHAR(50)` | `NOT NULL` | Tahap ETL (`EXTRACT`, `TRANSFORM`, `LOAD_DIM`, `LOAD_FACT`, `REFRESH_MART`) |
| `source_filename` | `VARCHAR(255)` | `NULL` | Nama file CSV sumber |
| `rows_input` | `INT` | `NOT NULL DEFAULT 0` | Jumlah baris masuk |
| `rows_valid` | `INT` | `NOT NULL DEFAULT 0` | Jumlah baris lolos validasi |
| `rows_rejected` | `INT` | `NOT NULL DEFAULT 0` | Jumlah baris ditolak ke tabel rejected |
| `status` | `VARCHAR(20)` | `NOT NULL` | `RUNNING`, `SUCCESS`, `FAILED`, `ROLLED_BACK` |
| `error_message` | `TEXT` | `NULL` | Pesan error jika gagal |
| `started_at` | `DATETIME` | `NOT NULL` | Waktu mulai tahap |
| `finished_at` | `DATETIME` | `NULL` | Waktu selesai tahap |

### 1.2 Bronze Layer (Raw — Sesuai Sumber Asli)
- **`stg_used_cars_raw`**: Seluruh `1.553` baris dari `Used Car Dataset-selected-columns.csv` disimpan sebagai `VARCHAR`/`TEXT` apa adanya + metadata `raw_row_id` (`INT AUTO_INCREMENT PRIMARY KEY`), `source_row_number` (`INT NOT NULL`, nomor baris asli CSV), `batch_id`, `source_filename`, `load_timestamp`.
- **`stg_oil_prices_raw`**: Seluruh `2.525` baris dari `oil dataset.csv` disimpan apa adanya + metadata `raw_row_id` (`INT AUTO_INCREMENT PRIMARY KEY`), `source_row_number` (`INT NOT NULL`, nomor baris asli CSV), `batch_id`, `source_filename`, `load_timestamp`.
- **`stg_used_cars_rejected`**: Menampung baris yang gagal validasi fatal (mis. pergeseran kolom yang tidak dapat dipulihkan dengan yakin) beserta `raw_row_id`, `source_row_number`, seluruh kolom raw, `reject_reason` (`VARCHAR(255)`), `batch_id`, `load_timestamp`.

### 1.3 Silver Layer (Clean)
- **`stg_used_cars_clean`**: Data mobil hasil pembersihan, standardisasi, ekstraksi `brand` & `model`, penandaan duplikat (`is_exact_duplicate`, `duplicate_group_id`), flag kualitas data (`dq_flag`, `dq_notes`), serta `source_raw_row_id` (`INT NOT NULL`, referensi ke `stg_used_cars_raw.raw_row_id`), `batch_id`, `source_filename`, `load_timestamp`.
- **`stg_oil_prices_clean`**: Data harga BBM hasil validasi tipe numerik dan konsistensi, serta `source_raw_row_id` (`INT NOT NULL`, referensi ke `stg_oil_prices_raw.raw_row_id`), `batch_id`, `source_filename`, `load_timestamp`.

---

## 2. Database `dwh_db` (Gold — Galaxy Schema, SCD Type 1)

### 2.1 Tabel Dimensi (7 Tabel)

#### 1) `Dim_Waktu` *(Conformed Dimension — Role-Playing)*
| Kolom | Tipe Data | Constraint | Keterangan |
|---|---|---|---|
| `waktu_key` | `INT` | `AUTO_INCREMENT PRIMARY KEY` | Surrogate key |
| `tahun` | `SMALLINT` | `NOT NULL UNIQUE` | Business key tahun (`1924`–`2024`) |
| `dekade` | `VARCHAR(10)` | `NOT NULL` | Label dekade (mis. `1920s`, `2020s`) |
| `is_periode_inventaris` | `TINYINT(1)` | `NOT NULL DEFAULT 0` | `1` jika berada pada rentang tahun inventaris (`2007`–`2023`) |
| `batch_id` | `VARCHAR(64)` | `NOT NULL` | Lineage batch ETL |
| `updated_at` | `DATETIME` | `NOT NULL` | Timestamp pembaruan SCD Type 1 |

#### 2) `Dim_Mobil` *(Conformed Dimension — Atribut Deskriptif)*
- **Business Key (Natural Key):** `UNIQUE (car_name_clean, fuel_type, seats)` untuk menjamin proses *upsert* SCD Type 1 yang idempoten.
- Atribut numerik kendaraan (`engine_cc`, `mileage_kmpl`, `torque_nm`, `max_power_bhp`) dan tahun manufaktur **tidak** disimpan di `Dim_Mobil` (atribut numerik berada di `Fact_Unit_Mobil`, tahun manufaktur merujuk `Dim_Waktu`).

| Kolom | Tipe Data | Constraint | Keterangan |
|---|---|---|---|
| `mobil_key` | `INT` | `AUTO_INCREMENT PRIMARY KEY` | Surrogate key |
| `car_name_clean` | `VARCHAR(255)` | `NOT NULL` | Nama lengkap kendaraan hasil trim/standardisasi (bagian dari Business Key) |
| `brand` | `VARCHAR(80)` | `NOT NULL` | Merek kendaraan hasil ekstraksi dari `car_name_clean` |
| `model` | `VARCHAR(150)` | `NOT NULL` | Nama model/varian setelah tahun dan brand |
| `fuel_type` | `VARCHAR(20)` | `NOT NULL` | `Petrol`, `Diesel`, `CNG` (bagian dari Business Key) |
| `seats` | `TINYINT` | `NOT NULL` | Jumlah kursi valid hasil profiling: `4`, `5`, `6`, `7`, `8` (bagian dari Business Key) |
| `batch_id` | `VARCHAR(64)` | `NOT NULL` | Lineage batch ETL |
| `updated_at` | `DATETIME` | `NOT NULL` | Timestamp pembaruan SCD Type 1 |

#### 3) `Dim_Negara` *(Conformed Dimension)*
| Kolom | Tipe Data | Constraint | Keterangan |
|---|---|---|---|
| `negara_key` | `INT` | `AUTO_INCREMENT PRIMARY KEY` | Surrogate key |
| `country` | `VARCHAR(100)` | `NOT NULL UNIQUE` | Business key nama negara (25 negara, termasuk `Indonesia`) |
| `iso3` | `CHAR(3)` | `NOT NULL UNIQUE` | Kode ISO 3166-1 alpha-3 (mis. `IDN`, `IND`) |
| `currency_code` | `CHAR(3)` | `NOT NULL` | Kode mata uang lokal (mis. `IDR`, `INR`, `USD`) |
| `region` | `VARCHAR(50)` | `NOT NULL` | Wilayah geografis (9 region) |
| `batch_id` | `VARCHAR(64)` | `NOT NULL` | Lineage batch ETL |
| `updated_at` | `DATETIME` | `NOT NULL` | Timestamp pembaruan SCD Type 1 |

#### 4) `Dim_Tingkat_Harga`
| Kolom | Tipe Data | Constraint | Keterangan |
|---|---|---|---|
| `tingkat_harga_key` | `INT` | `AUTO_INCREMENT PRIMARY KEY` | Surrogate key |
| `price_tier` | `VARCHAR(50)` | `NOT NULL UNIQUE` | Business key kategori tingkat **harga bensin (`gasoline_usd_per_liter`)** dari dataset sumber (`Very Low (<$0.30)`, `Low ($0.30–$0.70)`, `Medium ($0.70–$1.10)`, `High ($1.10–$1.60)`, `Very High (>$1.60)`), bukan kategori harga solar |
| `tier_order` | `TINYINT` | `NOT NULL` | Urutan tingkat harga (`1`–`5`) untuk sorting di Power BI |
| `min_usd_per_liter` | `DECIMAL(6,2)` | `NULL` | Batas bawah kategori (USD/liter) |
| `max_usd_per_liter` | `DECIMAL(6,2)` | `NULL` | Batas atas kategori (USD/liter) |
| `batch_id` | `VARCHAR(64)` | `NOT NULL` | Lineage batch ETL |
| `updated_at` | `DATETIME` | `NOT NULL` | Timestamp pembaruan SCD Type 1 |

#### 5) `Dim_Transmisi`
| Kolom | Tipe Data | Constraint | Keterangan |
|---|---|---|---|
| `transmisi_key` | `INT` | `AUTO_INCREMENT PRIMARY KEY` | Surrogate key |
| `transmission` | `VARCHAR(30)` | `NOT NULL UNIQUE` | Business key: `Manual`, `Automatic` |
| `batch_id` | `VARCHAR(64)` | `NOT NULL` | Lineage batch ETL |
| `updated_at` | `DATETIME` | `NOT NULL` | Timestamp pembaruan SCD Type 1 |

#### 6) `Dim_Kepemilikan`
| Kolom | Tipe Data | Constraint | Keterangan |
|---|---|---|---|
| `kepemilikan_key` | `INT` | `AUTO_INCREMENT PRIMARY KEY` | Surrogate key |
| `ownership` | `VARCHAR(30)` | `NOT NULL UNIQUE` | Business key: `First Owner`, `Second Owner`, `Third Owner`, `Fifth Owner` |
| `ownership_order` | `TINYINT` | `NOT NULL` | Urutan numerik (`1`, `2`, `3`, `5`) |
| `batch_id` | `VARCHAR(64)` | `NOT NULL` | Lineage batch ETL |
| `updated_at` | `DATETIME` | `NOT NULL` | Timestamp pembaruan SCD Type 1 |

#### 7) `Dim_Asuransi`
| Kolom | Tipe Data | Constraint | Keterangan |
|---|---|---|---|
| `asuransi_key` | `INT` | `AUTO_INCREMENT PRIMARY KEY` | Surrogate key |
| `insurance_validity` | `VARCHAR(50)` | `NOT NULL UNIQUE` | Business key: `Comprehensive`, `Third Party`, `Zero Dep`, `Not Available` |
| `batch_id` | `VARCHAR(64)` | `NOT NULL` | Lineage batch ETL |
| `updated_at` | `DATETIME` | `NOT NULL` | Timestamp pembaruan SCD Type 1 |

---

### 2.2 Tabel Fakta (3 Tabel)

#### 1) `Fact_Unit_Mobil`
- **Grain:** Satu baris untuk satu rekaman unit kendaraan yang lolos validasi dan deduplikasi (`is_exact_duplicate = 0`).
- **Role-Playing `Dim_Waktu`:** Menggunakan `manufacturing_waktu_key` dan `registration_waktu_key`.
- **Composite Unique Index:** `UNIQUE (fact_unit_key, mobil_key)` (`uq_fact_unit_mobil_key_pair`) untuk mendukung integritas referensial komposit dari `Fact_Biaya_BBM_Unit`.

| Kolom | Tipe Data | Constraint | Keterangan |
|---|---|---|---|
| `fact_unit_key` | `INT` | `AUTO_INCREMENT PRIMARY KEY` | Surrogate key fakta |
| `manufacturing_waktu_key` | `INT` | `NOT NULL FK -> Dim_Waktu(waktu_key)` | Role-playing `Dim_Waktu`: tahun pembuatan (`manufacturing_year`) |
| `registration_waktu_key` | `INT` | `NULL FK -> Dim_Waktu(waktu_key)` | Role-playing `Dim_Waktu`: tahun registrasi (`registration_year`) |
| `mobil_key` | `INT` | `NOT NULL FK -> Dim_Mobil(mobil_key)` | Referensi profil deskriptif mobil |
| `transmisi_key` | `INT` | `NOT NULL FK -> Dim_Transmisi(transmisi_key)` | Jenis transmisi |
| `kepemilikan_key` | `INT` | `NOT NULL FK -> Dim_Kepemilikan(kepemilikan_key)` | Status kepemilikan |
| `asuransi_key` | `INT` | `NOT NULL FK -> Dim_Asuransi(asuransi_key)` | Status asuransi |
| `kms_driven` | `INT` | `NOT NULL` | Total jarak tempuh odometer (km) |
| `engine_cc` | `INT` | `NULL` | Kapasitas mesin (cc) hasil validasi (`NULL` jika anomali) |
| `mileage_kmpl` | `DECIMAL(6,2)` | `NULL` | Efisiensi konsumsi BBM (km/liter) hasil validasi (`NULL` jika anomali) |
| `torque_nm` | `DECIMAL(8,2)` | `NULL` | Torsi (Nm) hasil validasi (`NULL` jika anomali) |
| `max_power_bhp` | `DECIMAL(8,2)` | `NULL` | Selalu `NULL` & tidak digunakan untuk analisis (identik dengan `engine(cc)` di sumber) |
| `usia_kendaraan` | `SMALLINT` | `NOT NULL` | Usia kendaraan terhadap tahun referensi `2024` (`2024 - manufacturing_year`) |
| `kms_per_tahun` | `DECIMAL(10,2)` | `NULL` | Estimasi annualisasi odometer (`kms_driven / GREATEST(2024 - manufacturing_year, 1)`) |
| `dq_flag` | `VARCHAR(50)` | `NOT NULL` | Status kualitas numerik (`VALID`, `PARTIAL_NULL_ANOMALY`) |
| `unit_count` | `TINYINT` | `NOT NULL DEFAULT 1` | Metrik hitung unit (`1`) |
| `source_raw_row_id` | `INT` | `NOT NULL UNIQUE` | Lineage ke `stg_used_cars_raw.raw_row_id` |
| `batch_id` | `VARCHAR(64)` | `NOT NULL` | Lineage batch ETL |

#### 2) `Fact_Harga_BBM`
- **Grain:** Satu baris untuk satu negara pada satu tahun (`1924`–`2024`, 25 negara = `2.525` baris).
- **Unique Constraint Grain:** `UNIQUE (waktu_key, negara_key)` (`uq_fact_harga_bbm_grain`).

| Kolom | Tipe Data | Constraint | Keterangan |
|---|---|---|---|
| `fact_harga_bbm_key` | `INT` | `AUTO_INCREMENT PRIMARY KEY` | Surrogate key fakta |
| `waktu_key` | `INT` | `NOT NULL FK -> Dim_Waktu(waktu_key)` | Tahun harga BBM (bagian dari grain unik) |
| `negara_key` | `INT` | `NOT NULL FK -> Dim_Negara(negara_key)` | Negara (bagian dari grain unik) |
| `tingkat_harga_key` | `INT` | `NOT NULL FK -> Dim_Tingkat_Harga(tingkat_harga_key)` | Kategori tingkat harga BBM (`price_tier`) |
| `gasoline_usd_per_liter` | `DECIMAL(10,4)` | `NOT NULL` | Harga bensin nominal (USD/liter) |
| `gasoline_usd_per_gallon` | `DECIMAL(10,4)` | `NOT NULL` | Harga bensin nominal (USD/galon) |
| `gasoline_real_2024usd` | `DECIMAL(10,4)` | `NOT NULL` | Harga bensin riil disesuaikan inflasi 2024 (USD/liter) |
| `diesel_usd_per_liter` | `DECIMAL(10,4)` | `NOT NULL` | Harga solar nominal (USD/liter) |
| `selisih_harga_bbm_usd` | `DECIMAL(10,4)` | `NOT NULL` | `gasoline_usd_per_liter - diesel_usd_per_liter` |
| `oil_price_shock_idx` | `DECIMAL(6,2)` | `NOT NULL` | Indeks guncangan harga minyak |
| `inflation_deflator_2024` | `DECIMAL(10,4)` | `NOT NULL` | Deflator inflasi dasar 2024 |
| `batch_id` | `VARCHAR(64)` | `NOT NULL` | Lineage batch ETL |

#### 3) `Fact_Biaya_BBM_Unit`
- **Grain (Alternatif A):** Satu rekaman kendaraan yang lolos validasi dan deduplikasi pada tahun acuan harga BBM `2024` dan negara acuan `Indonesia`. Secara struktural relasi `Fact_Unit_Mobil` → `Fact_Biaya_BBM_Unit` memiliki kardinalitas **`1:0..1`** karena `UNIQUE (fact_unit_key)` menjamin *maksimal* satu rekaman biaya per unit. Secara operasional, ETL **wajib** menghasilkan **tepat satu** rekaman `Fact_Biaya_BBM_Unit` untuk setiap `Fact_Unit_Mobil` yang berhasil dimuat (termasuk kendaraan `CNG`, dengan `harga_bbm_usd_per_liter`, `biaya_bbm_per_km_usd`, dan `estimasi_total_biaya_bbm_usd` bernilai `NULL`), disertai validasi kelengkapan agar tidak ada unit yang terlewat.
- **Unique Constraint Grain:** `UNIQUE (fact_unit_key)` (`uq_fact_biaya_bbm_unit`).
- **Conformed Dimension `Dim_Mobil`:** Menyimpan `mobil_key` sebagai FK langsung ke `Dim_Mobil` untuk mendukung analisis lintas fakta (`Fact_Unit_Mobil` & `Fact_Biaya_BBM_Unit`). Konsistensi antara `fact_unit_key` dan `mobil_key` dijaga melalui **composite foreign key** `(fact_unit_key, mobil_key) REFERENCES Fact_Unit_Mobil(fact_unit_key, mobil_key)` serta validasi ETL. Tidak menyimpan `tingkat_harga_key` (digunakan pada `Fact_Harga_BBM`).

| Kolom | Tipe Data | Constraint | Keterangan |
|---|---|---|---|
| `fact_biaya_key` | `INT` | `AUTO_INCREMENT PRIMARY KEY` | Surrogate key fakta |
| `fact_unit_key` | `INT` | `NOT NULL UNIQUE`, `FK -> Fact_Unit_Mobil(fact_unit_key)` | Referensi unit kendaraan (1:1 dengan `Fact_Unit_Mobil`) |
| `mobil_key` | `INT` | `NOT NULL`, `FK -> Dim_Mobil(mobil_key)`, `Composite FK (fact_unit_key, mobil_key) -> Fact_Unit_Mobil` | Conformed dimension profil kendaraan (dijamin konsisten dengan `Fact_Unit_Mobil.mobil_key`) |
| `waktu_key` | `INT` | `NOT NULL FK -> Dim_Waktu(waktu_key)` | Tahun acuan harga BBM `2024` (divalidasi ETL) |
| `negara_key` | `INT` | `NOT NULL FK -> Dim_Negara(negara_key)` | Negara acuan `Indonesia` (divalidasi ETL) |
| `harga_bbm_usd_per_liter` | `DECIMAL(10,4)` | `NULL` | Gasoline untuk `Petrol`, Diesel untuk `Diesel`, `NULL` untuk `CNG` |
| `estimasi_jarak_tempuh_km` | `DECIMAL(12,2)` | `NOT NULL` | Estimasi annualisasi odometer (`kms_driven / GREATEST(2024 - manufacturing_year, 1)`) |
| `biaya_bbm_per_km_usd` | `DECIMAL(10,6)` | `NULL` | `harga_bbm_usd_per_liter / mileage_kmpl` |
| `estimasi_total_biaya_bbm_usd` | `DECIMAL(12,2)` | `NULL` | `(estimasi_jarak_tempuh_km / mileage_kmpl) * harga_bbm_usd_per_liter` |
| `batch_id` | `VARCHAR(64)` | `NOT NULL` | Lineage batch ETL |

---

## 3. Database `mart_db` (Gold — 2 Data Mart Logis dalam 3 View Power BI)

1. **Inventaris Mart:**
   - **`vw_mart_inventaris`**: Menggabungkan `Fact_Unit_Mobil` dengan `Dim_Waktu` (dua kali via `manufacturing_waktu_key` dan `registration_waktu_key`), `Dim_Mobil`, `Dim_Transmisi`, `Dim_Kepemilikan`, dan `Dim_Asuransi`.
2. **Analisis BBM Mart:**
   - **`vw_mart_harga_bbm`**: Menggabungkan `Fact_Harga_BBM` dengan `Dim_Waktu`, `Dim_Negara`, dan `Dim_Tingkat_Harga`.
   - **`vw_mart_biaya_bbm_unit`**: Menggabungkan `Fact_Biaya_BBM_Unit` dengan `Fact_Unit_Mobil`, `Dim_Mobil` (melalui `Fact_Unit_Mobil.mobil_key`), `Dim_Waktu`, `Dim_Negara`, dan `Fact_Harga_BBM` (di-join tepat pada `(waktu_key, negara_key)` yang unik sehingga **tidak** terjadi perkalian baris).
