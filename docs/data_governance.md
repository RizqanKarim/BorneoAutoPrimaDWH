# Data Governance — Borneo Auto Prima Data Warehouse

Dokumen ini menetapkan tata kelola data, kontrol akses, keamanan, kualitas data, *lineage*, retensi, dan penanganan insiden pada proyek **Borneo Auto Prima Data Warehouse (BorneoAutoPrimaDWH)**.

---

## 1. Status Implementasi Komponen Tata Kelola

| Komponen | Status | Keterangan |
|---|---|---|
| Skema 3 database (`staging_db`, `dwh_db`, `mart_db`) | **Sudah diimplementasikan & diuji** | 5 tabel staging, 11 tabel DWH (lowercase di Railway `lower_case_table_names=0`), 3 views (`DEFINER = root@localhost`, `SECURITY_TYPE = DEFINER`) |
| Akun & RBAC ETL (`etl_user` / `role_etl`) | **Sudah diimplementasikan & diuji** | `SELECT, INSERT` pada `etl_audit_log` (tanpa `UPDATE`); `REQUIRE SSL` di Railway |
| Akun & RBAC Dashboard (`streamlit_reader` / `bi_reader`) | **Sudah diimplementasikan & diuji** | `SELECT-only` pada 3 views `mart_db`; `REQUIRE SSL` di Railway |
| Akun & RBAC Backup (`backup_user` / `role_backup`) | **Login Path dan hak efektif RBAC terverifikasi** | Akun `backup_user@%` menggunakan `role_backup@%`. `SHOW GRANTS FOR CURRENT_USER USING 'role_backup'@'%'` mengonfirmasi hak efektif `SELECT, SHOW VIEW` pada `staging_db`, `dwh_db`, dan `mart_db`. Definisi role tidak diperiksa langsung karena akun backup tidak memiliki akses ke tabel sistem MySQL. |
| Scheduling ETL (`etl/scheduler_runner.py`, `scripts/*.ps1`) | **Sudah diimplementasikan & diuji melalui Task Scheduler** | Target Railway, mode APPLY, status SUCCESS dan exit code 0. Batch identik dilewati; pemuatan batch baru belum diuji. |
| Backup & Restore Guard (`etl/backup_railway.py`, `etl/restore_verify.py`) | **Backup aktual & restore terisolasi berhasil diuji** | Backup harian dan mingguan berhasil diuji melalui Windows Task Scheduler. Integritas arsip mingguan diverifikasi melalui SHA-256 independen dan dekompresi GZIP penuh; restore Docker MySQL 8.4.13 juga berhasil. |

---

## 2. Tata Kelola dan Peran

| Peran | Status | Deskripsi & Wewenang |
|---|---|---|
| **Database Administrator (`root@%` / `root@localhost`)** | **Aktual** | Mengelola DDL, struktur skema, pembuatan akun/role, serta pemulihan bencana. Tidak digunakan untuk operasi harian ETL atau dashboard. |
| **Data Engineer / ETL Operator (`etl_user` / `role_etl`)** | **Aktual** | Menjalankan pipeline Extract–Transform–Validate–Load ke `staging_db` dan `dwh_db` dengan prinsip *least privilege* dan `REQUIRE SSL`. |
| **BI Analyst / Dashboard Consumer (`streamlit_reader` / `bi_reader`)** | **Aktual** | Akses *SELECT-only* ke tiga view Data Mart di `mart_db` untuk Streamlit Community Cloud. |
| **Backup Operator (`backup_user` / `role_backup`)** | **Kredensial dan hak efektif RBAC terverifikasi** | Login Path `railway-backup` berhasil digunakan. Akun `backup_user@%` dan hak efektif melalui `role_backup@%` telah diverifikasi menggunakan `SHOW GRANTS`. |
| **Data Owner & Data Steward** | **Konseptual (Studi Kasus)** | Peran konseptual pemilik kebijakan & peninjau anomali/perubahan `source_file_hash` (`HALTED_HASH_CHANGE`). Organisasi BAP bersifat fiktif sehingga tidak ada penanggung jawab individu nyata. |

---

## 3. Data Access Control & Matriks RBAC

| Peran / Akun | `staging_db` | `dwh_db` | `mart_db` | Batasan |
|---|---|---|---|---|
| `root` (Admin) | `ALL` | `ALL` | `ALL` | Administrasi & DDL saja |
| `etl_user` (`role_etl`) | `SELECT, INSERT` (raw); `INSERT` (rejected); `SELECT, INSERT, UPDATE` (clean) | `SELECT, INSERT, UPDATE` (Dim, `fact_unit_mobil`, `fact_harga_bbm`); `SELECT, INSERT` (`etl_audit_log`, **bukan `UPDATE`**); `SELECT, INSERT, UPDATE, DELETE` pada `fact_biaya_bbm_unit` *(catatan: `DELETE` adalah privilege tingkat tabel; pembatasan `fact_biaya_key` dilakukan oleh logika aplikasi ETL)* | *(Tidak ada akses tulis)* | Tanpa `DROP`, `ALTER`, `CREATE`, `SUPER`, `GRANT OPTION` |
| `streamlit_reader` (`bi_reader`) | *(Tidak ada akses)* | *(Tidak ada akses)* | `SELECT` hanya pada 3 views (`vw_mart_*`) | Dibatasi ke `mart_db` saja |
| `backup_user` (`role_backup`) *(Template)* | `SELECT, SHOW VIEW` | `SELECT, SHOW VIEW` | `SELECT, SHOW VIEW` | Tanpa `PROCESS`, `SUPER`, `SET_ANY_DEFINER`, `LOCK TABLES`, `EVENT`, `TRIGGER`, `DROP`, `GRANT OPTION` |

*Catatan objek database Railway:* Pemeriksaan aktual Railway MySQL 8.4.13 (`lower_case_table_names=0`) mengonfirmasi seluruh `16` tabel fisik menggunakan InnoDB dengan penamaan lowercase (`dim_waktu`, `fact_unit_mobil`, `fact_biaya_bbm_unit`, dst.), `3` views ber-`DEFINER = root@localhost`, serta **tidak ditemukan** stored procedures, functions, events, maupun triggers.

---

## 4. Data Security

- **Manajemen Rahasia:** Kredensial lokal disimpan di `.env`, kredensial cloud Streamlit di **Streamlit Secrets** (`.streamlit/secrets.toml` diabaikan Git), dan kredensial backup telah dikonfigurasi menggunakan **MySQL Login Path (`railway-backup`)** pada `.mylogin.cnf`. Backup aktual berhasil dijalankan tanpa password di `.env`, Python, CLI, atau log.
- **Pembatasan Akses `.mylogin.cnf` di Windows:** MySQL Login Path menggunakan penyimpanan *obfuscated* (bukan enkripsi penuh yang tak dapat ditembus). Oleh karena itu, file `%APPDATA%\MySQL\.mylogin.cnf` wajib dijaga hak akses NTFS-nya hanya untuk akun pengguna Windows operator backup.
- **Enkripsi Transport (TLS):**
  - Koneksi Railway menggunakan sertifikat CA publik `dashboard/certs/railway-ca.pem` (`ssl_verify_cert=True`, `REQUIRE SSL`).
  - **Keterbatasan TLS:** `ssl_verify_identity` bernilai `false` (`check_hostname=False`) karena sertifikat server Railway belum memiliki *Subject Alternative Name (SAN)*. Verifikasi rantai CA aktif, tetapi verifikasi identitas *hostname* belum dilakukan.

---

## 5. Data Quality, Lineage, Retensi, & Incident Handling

- **Alur Lineage:** `CSV Raw (data/raw/)` → `staging_unit_raw` & `staging_bbm_raw` → `staging_unit_clean` / `staging_unit_rejected` & `staging_bbm_clean` → `dwh_db` (`7` Dimensi, `3` Fakta, `etl_audit_log`) → `mart_db` (`3` Views) → `Streamlit Dashboard`.
- **Kontrol Kualitas:** `source_file_hash` (SHA-256 file, berhenti `HALTED_HASH_CHANGE` jika berubah), `row_hash` (SHA-256 baris), `(source_dataset_id, source_row_number)`, `batch_id`, `is_exact_duplicate`, `dq_flag`, serta penolakan `50` baris bergeser ke `staging_unit_rejected`.
- **Retensi & Pemulihan:** Target desain RPO **24 jam** dan RTO **4 jam**. Uji restore terisolasi tanggal 6 Desember 2026 berhasil, tetapi target RPO/RTO belum dapat dinyatakan tercapai karena durasi pemulihan dan titik pemulihan belum diukur. Retensi 7 backup harian dan 4 backup mingguan telah dikonfigurasi. Task harian dan mingguan telah diuji melalui pemanggilan manual Windows Task Scheduler. Pemicu otomatis pada waktu jadwal rutin masing-masing masih menunggu siklus jadwal berikutnya.
- **Insiden:** Kegagalan jaringan/koneksi transien di-retry oleh `etl/scheduler_runner.py` (`RETRY_MAX=3`, `RETRY_DELAY_SECONDS=300`); error validasi, hash mismatch, lock/deadlock (`1205`, `1213`), permission (`1044`/`1045`), dan syntax error **tidak** di-retry.

## 6. Status Operasional Terverifikasi (7 Desember 2026)

- **ETL Scheduler:** Task Railway telah diuji melalui Windows Task Scheduler dalam mode `APPLY`. Eksekusi tercatat `SUCCESS` dengan exit code 0. Batch yang identik dengan data yang sudah selesai dimuat dilewati. Pemuatan batch sumber baru belum diuji.
- **Backup harian:** Backup aktual berhasil dijalankan secara manual dan melalui Windows Task Scheduler. Pemanggilan task melalui `Start-ScheduledTask` mencatat `BACKUP_SUCCESS` dan exit code 0; pemicu otomatis pukul 04.00 WITA masih menunggu siklus jadwal berikutnya.
- **Backup mingguan:** Task telah dikonfigurasi dalam mode `APPLY` dengan jadwal Minggu pukul 06.00 WITA. Task mingguan berhasil dijalankan melalui pemanggilan manual pada 7 Desember 2026: `LastTaskResult=0`, `BACKUP_SUCCESS`, dan wrapper exit code 0. Pemicu otomatis pada jadwal rutin Minggu pukul 06.00 WITA belum teruji; jadwal berikutnya 13 Desember 2026 pukul 06.00 WITA.
- **Restore:** Pemulihan ke Docker MySQL 8.4.13 pada 6 Desember 2026 berhasil dengan 16 tabel dan 3 views. Verifikasi jumlah baris dilakukan pada enam objek utama.
- **Pencatatan audit log ETL:** Parser scheduler kini mengenali format `batch_id=` dan `last_batch=`. Perbaikan pencatatan batch pada hasil `SKIP` telah diverifikasi melalui tes regresi; seluruh `13` pengujian unit lulus pada 7 Desember 2026. Pemuatan batch sumber baru masih belum diuji.
