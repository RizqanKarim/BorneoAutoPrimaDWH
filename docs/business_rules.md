# Business Rules & Data Quality — Borneo Auto Prima DWH

Dokumen ini merangkum aturan bisnis, aturan kualitas data (*cleansing & validation*), dan keputusan arsitektur yang mengacu pada Laporan UAS Bab I–II serta hasil profiling data aktual.

---

## 1. Aturan Duplikasi (`Used Car Dataset`)
- Ditemukan **424 baris duplikat persis** dari `1.553` baris (`27,3%`).
- **Keterbatasan Identifikasi Unit:** Dataset tidak memiliki kolom ID kendaraan unik (VIN, nomor rangka, atau nomor polisi). Oleh karena itu, rekaman non-duplikat tidak menjamin identitas fisik kendaraan yang unik, dan dua baris identik tidak dapat dipastikan 100% sebagai satu kendaraan fisik yang sama atau dua unit dengan spesifikasi identik.
- **Aturan ETL:**
  1. Seluruh `1.553` baris tetap dipertahankan utuh pada `stg_used_cars_raw` (Bronze) dengan `source_row_number`.
  2. Pada Silver (`stg_used_cars_clean`), baris duplikat persis ditandai `is_exact_duplicate = 1` (baris pertama dipertahankan sebagai `0`) dan tetap menyimpan `source_raw_row_id`.
  3. Pada `Fact_Unit_Mobil` (Gold), **keputusan sementara:** hanya rekaman non-duplikat (`is_exact_duplicate = 0`) yang dimuat ke fakta utama agar total unit pada dashboard tidak terhitung ganda.

---

## 2. Aturan Pergeseran Kolom (`50` Baris Terindikasi)
- **48 baris:** Kolom `ownsership` terisi kapasitas mesin (`1995 cc`, `1498 cc`, dll.), `transmission` terisi tahun (`2017`, `2014`, dll.), dan `manufacturing_year` terisi `'Power Steering'`/`'Power Windows Front'`.
- **2 baris (baris 800 & 820):** Pergeseran terjadi sejak kolom `registration_year` (`'Third Party insurance'`).
- **Aturan ETL:**
  - Tidak ada baris yang dihapus tanpa pencatatan.
  - Pemulihan hanya dilakukan jika pemetaan kolom dapat dibuktikan secara deterministik. Baris yang pergeseran kolom wajibnya (`fuel_type`, `transmission`, `ownership`, `manufacturing_year`, `seats`) tidak dapat dipulihkan dengan yakin dimasukkan ke `stg_used_cars_rejected` (serta diekspor ke `data/rejected/`) beserta `source_row_number` dan `reject_reason`.

---

## 3. Aturan Validasi Atribut & Anomali Numerik
- **Validasi `seats`:** Nilai valid yang diakui berdasarkan profiling aktual adalah **`4`, `5`, `6`, `7`, dan `8`**. Nilai di luar himpunan tersebut (mis. `67000` pada baris bergeser) tidak diasumsikan valid dan diproses melalui pengecekan pergeseran/penolakan.
- **`max_power(bhp)`:** Seluruh `1.553` baris identik dengan `engine(cc)`. Kolom ini bernilai `NULL` pada Silver & `Fact_Unit_Mobil`, dan **tidak digunakan** sebagai ukuran analisis.
- **Validasi numerik pada `Fact_Unit_Mobil` tanpa membuang seluruh baris:**
  - `mileage(kmpl) > 50` (terdeteksi `174` baris non-shifted) → set `NULL`, flag `ANOMALY_MILEAGE`.
  - `engine(cc) < 500` (`42` baris) atau `> 10.000` (`43` baris) → set `NULL`, flag `ANOMALY_ENGINE`.
  - `torque(Nm) > 1.000` (`846` baris) → set `NULL`, flag `ANOMALY_TORQUE`.
  - Nilai pengganti tidak boleh dikarang/diimputasi.

---

## 4. Aturan Standardisasi & Natural Key `Dim_Mobil`
- Rename `ownsership` → `ownership`.
- Normalisasi `insurance_validity`: `'Third Party insurance'` → `'Third Party'`.
- Seragamkan `registration_year`: `MMM-YY` (mis. `Jul-17` → `2017`) dan `YYYY` menjadi tahun numerik 4 digit (dipetakan ke `registration_waktu_key` pada `Fact_Unit_Mobil`).
- Standarkan `fuel_type` (`Petrol`, `Diesel`, `CNG`) dan `transmission` (`Manual`, `Automatic`).
- **Business Key `Dim_Mobil` & Penanganan Konflik:**
  - Business key yang digunakan adalah kombinasi **`(car_name_clean, fuel_type, seats)`** (`UNIQUE`).
  - `brand` dan `model` diturunkan secara deterministik dari `car_name_clean`, sehingga tidak menimbulkan konflik untuk `car_name_clean` yang sama.
  - Jika nama kendaraan sama memiliki `fuel_type` atau `seats` berbeda, kombinasi tersebut membentuk profil baris tersendiri di `Dim_Mobil`. Proses *upsert* SCD Type 1 memperbarui `brand`, `model`, `batch_id`, dan `updated_at` secara idempoten.

---

## 5. Negara Referensi & Grain `Fact_Biaya_BBM_Unit`

### 5.1 Negara Referensi (`Indonesia`)
- **Indonesia** dipertahankan sebagai negara referensi pada `Fact_Biaya_BBM_Unit` sesuai konteks studi kasus **Borneo Auto Prima** di Banjarmasin.
- **Disclaimer:** Karena dataset mobil berasal dari karakteristik pasar India, angka biaya BBM merupakan **estimasi menggunakan harga BBM Indonesia terhadap karakteristik kendaraan dataset**, bukan biaya operasional aktual di lapangan.

### 5.2 Grain & Rumus (Alternatif A — Disetujui)
- **Grain & Kardinalitas:** Satu rekaman kendaraan yang lolos validasi dan deduplikasi pada **tahun acuan harga BBM `2024`** dan negara acuan **`Indonesia`**. Secara skema relasional (`UNIQUE (fact_unit_key)`), kardinalitas `Fact_Unit_Mobil` → `Fact_Biaya_BBM_Unit` adalah **`1:0..1`** (maksimal satu rekaman biaya per unit). Namun secara aturan ETL, pipeline **wajib** menghasilkan **tepat satu** rekaman `Fact_Biaya_BBM_Unit` untuk setiap `Fact_Unit_Mobil` yang berhasil dimuat—termasuk unit berbahan bakar `CNG` (nilai `harga_bbm_usd_per_liter`, `biaya_bbm_per_km_usd`, dan `estimasi_total_biaya_bbm_usd` bernilai `NULL`).
- **Validasi Kelengkapan & Referensi:** ETL wajib memvalidasi bahwa: (1) seluruh baris `Fact_Biaya_BBM_Unit` menggunakan `waktu_key` tahun `2024` dan `negara_key` negara `Indonesia`, dan (2) tidak ada `fact_unit_key` di `Fact_Unit_Mobil` yang terlewat pada `Fact_Biaya_BBM_Unit` (`LEFT JOIN` check = 0 baris kosong).
- **Conformed Dimension `Dim_Mobil`:** `Fact_Biaya_BBM_Unit` menyimpan `mobil_key` langsung ke `Dim_Mobil` untuk mendukung analisis lintas fakta bersama `Fact_Unit_Mobil`. Konsistensi `mobil_key` antar kedua tabel fakta dijamin oleh *composite foreign key* `(fact_unit_key, mobil_key) REFERENCES Fact_Unit_Mobil(fact_unit_key, mobil_key)` dan validasi ETL.
- **Estimasi jarak tempuh tahunan:**
  `estimasi_jarak_tempuh_km = kms_driven / GREATEST(2024 - manufacturing_year, 1)`
  *(Merupakan estimasi annualisasi odometer, bukan histori aktual jarak tempuh per tahun).*
- **Rumus biaya BBM (satuan USD):**
  - `biaya_bbm_per_km_usd = harga_bbm_usd_per_liter / mileage_kmpl`
  - `estimasi_total_biaya_bbm_usd = (estimasi_jarak_tempuh_km / mileage_kmpl) * harga_bbm_usd_per_liter`
  - `Petrol` → `gasoline_usd_per_liter`; `Diesel` → `diesel_usd_per_liter`; `CNG` → `NULL`.

---

## 6. Strategi Load (Full Refresh Transaksional), Audit, & RBAC
- **Pemisahan DDL & Runtime ETL:** DDL (pembuatan schema/tabel/constraint) dijalankan terpisah dari transaksi runtime ETL.
- **Full Refresh Tanpa `TRUNCATE`:** Karena `TRUNCATE` menyebabkan *implicit commit* pada MySQL, proses Full Refresh wajib menggunakan **`DELETE` transaksional** pada tabel InnoDB dalam satu transaksi berurutan sesuai ketergantungan *foreign key*:
  1. Hapus `Fact_Biaya_BBM_Unit`
  2. Hapus `Fact_Unit_Mobil` dan `Fact_Harga_BBM`
  3. Lakukan *upsert* SCD Type 1 pada 7 tabel dimensi (atau `DELETE` + `INSERT` jika refresh penuh dimensi)
  4. Muat ulang tabel fakta; jika terjadi error, lakukan `ROLLBACK` penuh dan catat `ROLLED_BACK`/`FAILED` pada `etl_batch_log`.
- **RBAC (`05_rbac.sql`):** Prinsip *least privilege* untuk `etl_user`, `bi_reader` (hanya `SELECT` pada `mart_db`), `dba`, `owner`, `inventory`, `sales`, dan `finance`.
