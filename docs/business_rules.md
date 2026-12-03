# Business Rules & Data Quality — Borneo Auto Prima DWH

Dokumen ini merangkum aturan bisnis, kualitas data, dan strategi ETL yang diselaraskan dengan Laporan UAS Bab I–II serta bukti profiling pada [data_profiling.md](data_profiling.md).

---

## 1. Pengamanan Stable Source Key & Aturan Duplikasi (`Used Car Dataset`)
- **Identitas Stabil Sumber & Hash File:**
  - `raw_row_id` hanya menjadi ID teknis per batch di `staging_unit_raw`. Identitas stabil antar eksekusi ETL untuk dataset yang sama adalah **`(source_dataset_id, source_row_number)`**, dilengkapi **`row_hash`** (SHA-256 isi baris) dan **`source_file_hash`** (SHA-256 file CSV sumber pada `dwh_db.etl_audit_log` dan staging raw).
  - `source_row_number` **tidak boleh** dianggap sebagai identitas fisik kendaraan (karena dataset tidak memiliki VIN/nomor rangka).
- **Aturan Perubahan Hash File & Baris:**
  - **Jika `source_file_hash` identik:** Sumber dianggap sama; proses *upsert* idempoten ke Silver/Gold berjalan normal tanpa menimbulkan duplikasi di Gold.
  - **Jika `source_file_hash` berbeda:** ETL **tidak boleh** langsung mengasumsikan `source_row_number` masih menunjuk kendaraan yang sama. Proses otomatis **dihentikan (`HALTED_HASH_CHANGE`)**, peringatan dicatat pada `dwh_db.etl_audit_log`, dan perubahan versi dataset wajib ditinjau serta dicatat secara eksplisit sebelum pemuatan Gold dilanjutkan.
  - **Pembaruan Fakta Biaya Tahunan Saat Atribut Kendaraan Berubah (Setelah Review Versi):** Jika atribut kendaraan (mis. `manufacturing_year`, `kms_driven`, `mileage_kmpl`, `fuel_type`) diperbarui melalui versi dataset yang disetujui, dalam transaksi InnoDB yang sama ETL menghapus baris `Fact_Biaya_BBM_Unit` untuk `fact_unit_key` terkait yang berada di luar rentang tahun baru (`< manufacturing_year + 1` atau `> 2024`), lalu melakukan *upsert* pada rentang `manufacturing_year + 1` s.d. `2024`.
- **Duplikasi (`424` dari `1.553` baris):** Dataset tidak memiliki VIN atau nomor rangka, sehingga identitas fisik kendaraan tidak dapat dipastikan 100%. Seluruh `1.553` baris dipertahankan di `staging_unit_raw`; pada `staging_unit_clean` ditandai `is_exact_duplicate` dan `duplicate_group_id`; dan hanya **satu perwakilan** dari setiap kelompok duplikat persis (`is_exact_duplicate = 0`) yang dimuat ke `Fact_Unit_Mobil`.

---

## 2. Aturan Pergeseran Kolom & Validasi Atribut
- **Pergeseran Kolom (`50` baris):** Baris dengan pergeseran kolom wajib (`48` baris berisi `'cc'` di `ownsership` + `2` baris CSV `800` & `820`) yang tidak dapat dipulihkan secara deterministik dimasukkan ke `staging_unit_rejected` beserta `source_row_number` dan `reject_reason`.
- **Validasi `seats`:** Hanya `{4, 5, 6, 7, 8}` yang valid berdasarkan profiling aktual.

---

## 3. Aturan Anomali Numerik
- **`max_power(bhp)`:** Hasil profiling membuktikan `1.550` baris identik dengan `engine(cc)` dan `3` baris (`515`, `535`, `591`) bernilai kosong pada keduanya. Kolom asli tetap dipertahankan pada `staging_unit_raw`, **tidak dibuatkan kolom `max_power_bhp` di Gold**, tidak dipakai sebagai ukuran analisis, dan tidak dilakukan konversi otomatis nilai `engine(cc)` menjadi daya mesin tanpa bukti pemetaan yang kuat.
- **`engine_cc`:** Rentang valid **`500 <= engine_cc <= 6.500`** (terbukti pada profiling: mesin asli terbesar `5.461 cc`, sedangkan `46` baris di `6.500–10.000` adalah nilai `max_power` yang bergeser). Nilai di luar `500–6.500` di-set `NULL` + `ANOMALY_ENGINE`.
- **`mileage_kmpl`:** Validasi **`0 < mileage_kmpl <= 50`** (ambang batas `50 km/l` memisahkan konsumsi mobil penumpang wajar dari `174` baris yang terisi kapasitas mesin `> 50`). Di luar batas → `NULL` + `ANOMALY_MILEAGE`.
- **`torque_nm`:** Nilai `> 1.000` (`846` baris artefak desimal/RPM) → `NULL` + `ANOMALY_TORQUE`.
- **`kms_driven`:** *Hard validation* `kms_driven > 0` (tolak/NULL jika `<= 0`). *Warning/outlier review* untuk `kms_driven > 200.000` atau `kms_per_tahun > 50.000` (tetap dimuat dengan flag `OUTLIER_KMS_WARNING`).

---

## 4. Aturan Data Eksternal & Rumus BBM
- **Batasan Kolom Silver & Gold:** Hanya `7` kolom (`year`, `country`, `gasoline_usd_per_liter`, `diesel_usd_per_liter`, `inflation_deflator_2024`, `oil_price_shock_idx`, `price_tier`). `Dim_Negara` hanya memuat `country`; `Dim_Waktu` hanya memuat `tahun`.
- **Harga Riil 2024:**
  - `gasoline_real_2024usd = gasoline_usd_per_liter * inflation_deflator_2024`
  - `diesel_real_2024usd = diesel_usd_per_liter * inflation_deflator_2024`
- **Selisih Harga BBM:**
  - `selisih_harga_bbm_usd = diesel_usd_per_liter - gasoline_usd_per_liter` *(nilai positif = solar lebih mahal daripada bensin)*.
- **Klasifikasi `Dim_Tingkat_Harga`:** `price_tier` merepresentasikan kategori **harga bensin (`gasoline_usd_per_liter`)**, bukan harga solar.

---

## 5. Grain Multi-Tahun `Fact_Biaya_BBM_Unit` *(Dasar Audit/Konsultasi — Menunggu Konfirmasi Final)*
- **Grain & Rentang Tahun:** Satu rekaman kendaraan pada satu tahun pemakaian dari **`manufacturing_year + 1` s.d. `2024`** (jumlah periode = `2024 - manufacturing_year`) dengan negara acuan **`Indonesia`** (`UNIQUE (fact_unit_key, waktu_key, negara_key)`), relasi `Fact_Unit_Mobil` → `Fact_Biaya_BBM_Unit` = **`1:N`**. Contoh: `manufacturing_year = 2020` membentuk `4` baris (`2021`, `2022`, `2023`, `2024`), dan jumlah record per kendaraan harus sama dengan jumlah tahun pemakaian yang dibentuk. *(Catatan: perubahan ke grain multi-tahun mengikuti hasil audit; jika belum tercantum eksplisit pada `Laporan_Bab_I_II.docx`, status persetujuan finalnya ditandai menunggu konfirmasi).*
- **Annualisasi Odometer:** `kms_per_tahun = kms_driven / GREATEST(2024 - manufacturing_year, 1)`. Setiap tahun pemakaian memakai rata-rata `kms_per_tahun` sebagai **estimasi annualisasi odometer, bukan histori odometer/penggunaan aktual**.
- **CNG & Kelengkapan:** Kendaraan `CNG` tetap memiliki baris fakta biaya untuk setiap tahun (`manufacturing_year + 1`..`2024`), dengan seluruh kolom harga dan biaya bernilai `NULL`.
- **Integritas `mobil_key`:** Dijaga melalui *composite FK* `(fact_unit_key, mobil_key) REFERENCES Fact_Unit_Mobil(fact_unit_key, mobil_key)`.

---

## 6. Strategi Load ETL: Incremental Idempoten
- Sesuai Bab II subbab 2.7, strategi utama adalah **incremental load yang idempoten** (bukan *full refresh* sebagai strategi utama) dalam transaksi InnoDB:
  1. **Dimensi (SCD Type 1):** *Upsert* berdasarkan business key masing-masing (mis. `Dim_Mobil`: `UNIQUE(car_name_clean, fuel_type, seats)`).
  2. **`Fact_Unit_Mobil`:** *Upsert* idempoten berdasarkan `UNIQUE(source_dataset_id, source_row_number)`.
  3. **`Fact_Harga_BBM`:** *Upsert* idempoten berdasarkan `UNIQUE(waktu_key, negara_key)`.
  4. **`Fact_Biaya_BBM_Unit`:** *Upsert* idempoten berdasarkan `UNIQUE(fact_unit_key, waktu_key, negara_key)`.
- Seluruh proses eksekusi dibungkus transaksi dengan `ROLLBACK` otomatis bila gagal dan dicatat di `dwh_db.etl_audit_log` (lokasi di `dwh_db` sesuai Gambar 2.10 laporan Bab II, dengan hak `SELECT`, `INSERT`, dan `UPDATE` untuk `role_etl`).
