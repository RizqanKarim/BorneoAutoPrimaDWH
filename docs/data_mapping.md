# Data Mapping — Borneo Auto Prima Data Warehouse

Dokumen ini memetakan alur transformasi kolom dari **Bronze (Raw)** → **Silver (Clean)** → **Gold (DWH & Data Mart)**.

---

## 1. Mapping `Used Car Dataset-selected-columns.csv`

| Kolom Raw (`staging_unit_raw`) | Transformasi ke Silver (`staging_unit_clean`) | Target Gold (`dwh_db`) |
|---|---|---|
| *(Identitas stabil)* | `source_dataset_id = 'used_cars_csv'`, `source_row_number` (nomor baris data 1..1553), `row_hash` (SHA-256 isi baris) | `Fact_Unit_Mobil.(source_dataset_id, source_row_number, row_hash)` |
| `car_name` | Trim; ekstrak `brand` & `model` | `Dim_Mobil.car_name_clean`, `brand`, `model` |
| `registration_year` | Ekstrak tahun 4 digit (`Jul-17` → `2017`, `2014` → `2014`) | `Dim_Waktu.tahun` → `Fact_Unit_Mobil.registration_waktu_key` |
| `insurance_validity` | Normalisasi `'Third Party insurance'` → `'Third Party'` | `Dim_Asuransi.insurance_validity` |
| `fuel_type` | Validasi (`Petrol`, `Diesel`, `CNG`) | `Dim_Mobil.fuel_type` |
| `seats` | Cast integer; validasi himpunan `{4, 5, 6, 7, 8}` | `Dim_Mobil.seats` |
| `kms_driven` | Cast integer; hard check `> 0`; outlier warning `> 200.000` | `Fact_Unit_Mobil.kms_driven` |
| `ownsership` | Rename → `ownership`; validasi (`First/Second/Third/Fifth Owner`) | `Dim_Kepemilikan.ownership` |
| `transmission` | Validasi (`Manual`, `Automatic`) | `Dim_Transmisi.transmission` |
| `manufacturing_year` | Cast `SMALLINT` 4 digit (`2007`–`2023`) | `Dim_Waktu.tahun` → `Fact_Unit_Mobil.manufacturing_waktu_key` |
| `mileage(kmpl)` | Cast decimal; validasi `0 < x <= 50` (selain itu `NULL` + flag) | `Fact_Unit_Mobil.mileage_kmpl` |
| `engine(cc)` | Cast integer; validasi `500 <= x <= 6.500` (selain itu `NULL` + flag) | `Fact_Unit_Mobil.engine_cc` |
| `max_power(bhp)` | **Tidak dipetakan ke Gold** (`1.550` identik `engine(cc)`, `3` kosong); tetap dipertahankan pada `staging_unit_raw` | *(Tidak dibuat di `Fact_Unit_Mobil`)* |
| `torque(Nm)` | Cast decimal; jika `> 1.000` → `NULL` + flag | `Fact_Unit_Mobil.torque_nm` |
| *(Kolom Turunan)* | `usia_kendaraan = 2024 - manufacturing_year`; `kms_per_tahun = kms_driven / GREATEST(usia_kendaraan, 1)` | `Fact_Unit_Mobil.usia_kendaraan`, `kms_per_tahun` |

---

## 2. Mapping `oil dataset.csv` (Batasan 7 Kolom pada Silver & Gold)

Seluruh `13` kolom disimpan utuh di `staging_bbm_raw`. Kolom `iso3`, `currency_code`, `region`, `decade`, dan `gasoline_usd_per_gallon` **tidak** dimuat ke Silver/Gold. Kolom `gasoline_real_2024usd` sumber hanya dipakai sebagai pembanding validasi (bukan ukuran utama Gold).

| Kolom Raw (`staging_bbm_raw`) | Transformasi ke Silver (`staging_bbm_clean`) | Target Gold (`dwh_db`) |
|---|---|---|
| `year` | Cast `SMALLINT` (`1924`–`2024`) | `Dim_Waktu.tahun` → `Fact_Harga_BBM.waktu_key` |
| `country` | Trim string (25 negara) | `Dim_Negara.country` → `Fact_Harga_BBM.negara_key` |
| `price_tier` | Trim string; `tier_order` (`1`–`5`) *(kategori harga bensin)* | `Dim_Tingkat_Harga.*` → `Fact_Harga_BBM.tingkat_harga_key` |
| `gasoline_usd_per_liter` | Cast `DECIMAL(10,4)` | `Fact_Harga_BBM.gasoline_usd_per_liter` |
| `diesel_usd_per_liter` | Cast `DECIMAL(10,4)` | `Fact_Harga_BBM.diesel_usd_per_liter` |
| `inflation_deflator_2024` | Cast `DECIMAL(10,4)` | `Fact_Harga_BBM.inflation_deflator_2024` |
| `oil_price_shock_idx` | Cast `DECIMAL(6,2)` | `Fact_Harga_BBM.oil_price_shock_idx` |
| *(Turunan Selisih)* | `diesel_usd_per_liter - gasoline_usd_per_liter` | `Fact_Harga_BBM.selisih_harga_bbm_usd` |
| *(Turunan Riil Bensin)* | `gasoline_usd_per_liter * inflation_deflator_2024` | `Fact_Harga_BBM.gasoline_real_2024usd` |
| *(Turunan Riil Solar)* | `diesel_usd_per_liter * inflation_deflator_2024` | `Fact_Harga_BBM.diesel_real_2024usd` |

---

## 3. Mapping Integrasi `Fact_Biaya_BBM_Unit` (Multi-Tahun: `manufacturing_year + 1` s.d. `2024`) & Data Mart

1. **Integrasi `Fact_Biaya_BBM_Unit`:**
   - Untuk setiap unit pada `Fact_Unit_Mobil`, diekspansi pada setiap tahun `tahun_pemakaian` dari `manufacturing_year + 1` sampai `2024` (jumlah record per unit = `2024 - manufacturing_year`; contoh: `2020` → `2021, 2022, 2023, 2024`).
   - Join ke `Fact_Harga_BBM` pada `Dim_Negara.country = 'Indonesia'` dan `Dim_Waktu.tahun = tahun_pemakaian`.
   - `mobil_key` diteruskan dari `Fact_Unit_Mobil` (dijaga konsistensinya oleh *composite FK* `(fact_unit_key, mobil_key)`).
   - `estimasi_jarak_tempuh_km = kms_per_tahun` (rata-rata annualisasi odometer).
   - `Petrol` → harga gasoline; `Diesel` → harga diesel; `CNG` → baris tetap dibuat per tahun dengan seluruh kolom harga dan biaya bernilai `NULL`.
2. **Data Mart (`mart_db`):**
   - `vw_mart_inventaris`: `Fact_Unit_Mobil` + `Dim_Waktu` (2×) + `Dim_Mobil` + `Dim_Transmisi` + `Dim_Kepemilikan` + `Dim_Asuransi`.
   - `vw_mart_harga_bbm`: `Fact_Harga_BBM` + `Dim_Waktu` + `Dim_Negara` + `Dim_Tingkat_Harga`.
   - `vw_mart_biaya_bbm_unit`: `Fact_Biaya_BBM_Unit` + `Fact_Unit_Mobil` + `Dim_Mobil` + `Dim_Waktu` + `Dim_Negara` + `Fact_Harga_BBM` (join 1:1 pada `(waktu_key, negara_key)`).
