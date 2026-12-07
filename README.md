# Borneo Auto Prima Data Warehouse

Implementasi **Data Warehouse (DWH)** dan **Business Intelligence Dashboard** untuk mendukung analisis inventaris serta strategi pembelian mobil bekas pada Borneo Auto Prima, sebuah studi kasus dealer mobil bekas fiktif di Banjarmasin, Kalimantan Selatan.

Repository ini mencakup pipeline ETL, database staging dan data warehouse, data mart, dashboard Streamlit, kontrol akses berbasis peran, penjadwalan ETL, serta backup dan verifikasi restore untuk lingkungan MySQL lokal dan Railway.

## Ringkasan Proyek

- **Data warehouse:** Kimball Galaxy Schema dengan 7 tabel dimensi dan 3 tabel fakta.
- **Database:** tiga skema MySQL, yaitu `staging_db`, `dwh_db`, dan `mart_db`.
- **ETL:** Python 3.12.6, pandas, SQLAlchemy, PyMySQL, dan python-dotenv.
- **Dashboard BI:** Streamlit dengan empat halaman: Ringkasan Eksekutif, Analisis Inventaris, Analisis BBM, dan Kualitas Data.
- **Target database:** MySQL lokal melalui Laragon (8.4.3) dan Railway MySQL (8.4.13).
- **Pemodelan historis:** SCD Type 1.

## Arsitektur Data

Aliran data proyek:

```text
CSV sumber
   |
   v
staging_db
(raw, clean, rejected)
   |
   v
dwh_db
(7 dimensi, 3 fakta, ETL audit log)
   |
   v
mart_db
(3 SQL views)
   |
   v
Streamlit BI Dashboard
```

Database dibagi menjadi tiga lapisan:

| Database | Peran | Isi utama |
|---|---|---|
| `staging_db` | Staging / persiapan data | Data raw, clean, dan rejected untuk dataset mobil dan harga BBM |
| `dwh_db` | Data warehouse | 7 dimensi, 3 fakta, dan `etl_audit_log` |
| `mart_db` | Data mart / konsumsi BI | 3 SQL views untuk dashboard |

Model data menggunakan Galaxy Schema. Detail relasi dan struktur tersedia pada [ERD Galaxy Schema](docs/erd/galaxy_schema.mmd).

## Dashboard BI

Dashboard dibangun menggunakan Streamlit dan menyediakan empat halaman:

1. **Ringkasan Eksekutif** — gambaran umum metrik utama.
2. **Analisis Inventaris** — analisis unit mobil dan karakteristik inventaris.
3. **Analisis BBM** — analisis harga dan biaya bahan bakar.
4. **Kualitas Data** — informasi kualitas dan temuan pada data.

Dashboard membaca data mart melalui akun pembaca khusus (`streamlit_reader` / `bi_reader`) dengan akses SELECT pada tiga views di `mart_db`.

Untuk menjalankan dashboard secara lokal setelah konfigurasi database selesai:

```powershell
.\.venv\Scripts\python.exe -m streamlit run dashboard/app.py
```

## Teknologi

| Area | Teknologi |
|---|---|
| Bahasa dan ETL | Python 3.12.6, pandas, SQLAlchemy, PyMySQL |
| Database | MySQL 8.4.x, InnoDB |
| Database lokal | Laragon, MySQL 8.4.3 |
| Database cloud dan lingkungan restore | Railway / Docker MySQL 8.4.13 |
| Dashboard | Streamlit |
| Penjadwalan Windows | Windows Task Scheduler, PowerShell |
| Backup | `mysqldump`, gzip, SHA-256, MySQL Login Path |
| Restore verification | Docker MySQL 8.4.13 |
| Pengujian | pytest / unittest |

Dependensi Python tersedia pada [requirements.txt](requirements.txt).

## Prasyarat

- Python 3.12.6.
- MySQL 8.4.3 untuk lingkungan lokal (misalnya melalui Laragon).
- Akses database yang sesuai untuk target lokal atau Railway.
- Sertifikat CA Railway pada `dashboard/certs/railway-ca.pem` untuk koneksi Railway.
- MySQL client utilities (`mysql`, `mysqldump`, dan `mysql_config_editor`) untuk workflow backup/restore.
- Docker dengan MySQL 8.4.13 untuk mengulang pengujian restore terisolasi.
- Windows Task Scheduler untuk menjalankan jadwal operasional yang disediakan.

## Instalasi

Buat dan aktifkan virtual environment:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

Siapkan konfigurasi lokal:

```powershell
Copy-Item .env.example .env
```

Isi nilai konfigurasi di `.env` sesuai lingkungan masing-masing. **Jangan commit file `.env`, password, atau file kredensial.** Template konfigurasi tersedia di [.env.example](.env.example).

## Menjalankan ETL

Pipeline mendukung target lokal dan Railway.

**Target lokal**

Atur `ETL_TARGET=local` di `.env`, lalu jalankan dry-run:

```powershell
.\.venv\Scripts\python.exe -m etl.run_etl --dry-run
```

**Target Railway**

Konfigurasikan variabel `RAILWAY_DB_*` dan `RAILWAY_SSL_*` pada `.env`, kemudian jalankan:

```powershell
.\.venv\Scripts\python.exe -m etl.run_etl --target railway --dry-run
```

Setelah hasil dry-run ditinjau dan konfigurasi target dipastikan benar, pemuatan data dapat dijalankan dengan `--apply`:

```powershell
.\.venv\Scripts\python.exe -m etl.run_etl --target railway --apply
```

Gunakan `--apply` dengan hati-hati karena perintah tersebut melakukan perubahan pada database target. Mekanisme ETL menggunakan hash sumber dan identitas batch untuk mengenali batch yang telah selesai; batch identik yang sudah berhasil diproses dapat dilewati.

## Penjadwalan ETL

Proyek menyediakan Windows Task Scheduler untuk ETL mingguan ke Railway:

- **Task:** `BorneoAutoPrima_ETL_Railway_Weekly`
- **Jadwal:** Senin pukul 02.00 WITA (UTC+08).
- **Target:** Railway.
- **Mode:** dikendalikan oleh `ETL_SCHEDULE_MODE`; fallback aplikasi adalah `dry-run`.
- **Log:** `logs/etl_schedule.log`.

Untuk menguji runner secara manual:

```powershell
.\.venv\Scripts\python.exe -m etl.scheduler_runner --target railway --mode dry-run
```

Untuk mendaftarkan task:

```powershell
.\scripts\register_etl_task.ps1
```

Panduan detail, retry selektif, lock, logging, dan status verifikasi tersedia pada [Panduan Scheduling ETL](docs/operations/etl_scheduling.md).


## Backup dan Disaster Recovery

Backup Railway dijalankan oleh `etl/backup_railway.py` menggunakan MySQL Login Path (bukan password di argumen CLI atau file konfigurasi proyek). Sistem mencakup:

- Backup harian dan mingguan.
- Arsip `.sql.gz`.
- Verifikasi integritas GZIP.
- Checksum SHA-256 dalam file `.sha256`.
- Retensi 7 backup harian dan 4 backup mingguan.
- Log operasional pada `logs/backup_railway.log`.

Task backup dapat didaftarkan melalui:

```powershell
.\scripts\register_backup_task.ps1
```

Secara default script mendaftarkan task dalam mode DRY-RUN. Untuk mendaftarkan task APPLY, jalankan dengan parameter `-Apply` setelah memastikan kredensial Login Path dan konfigurasi target benar:

```powershell
.\scripts\register_backup_task.ps1 -Apply
```

Task yang tersedia:

| Task | Jadwal |
|---|---|
| `BorneoAutoPrima_Backup_Railway_Daily` | Setiap hari pukul 04.00 WITA |
| `BorneoAutoPrima_Backup_Railway_Weekly` | Minggu pukul 06.00 WITA |

**Catatan operasional Windows:** task menggunakan akun Windows pemilik MySQL Login Path dengan logon interaktif. Komputer harus menyala, terhubung, dan pengguna harus masuk pada waktu task berjalan; konfigurasi tidak membangunkan komputer dari sleep.

### Status verifikasi backup dan restore

- Backup harian dan mingguan telah berhasil dijalankan melalui pemanggilan manual Windows Task Scheduler (`Start-ScheduledTask`) dengan exit code 0.
- Arsip harian dan mingguan yang diuji lulus pemeriksaan checksum SHA-256 independen dan dekompresi GZIP penuh.
- Restore terisolasi dari Railway ke Docker MySQL 8.4.13 berhasil diverifikasi: 3 database, 16 tabel, dan 3 views.
- Pemeriksaan jumlah baris restore mencakup enam objek utama, bukan perbandingan seluruh isi database secara baris demi baris.
- Pemicu otomatis pada jadwal rutin harian dan mingguan perlu diverifikasi melalui siklus jadwalnya sendiri.
- Target desain RPO 24 jam dan RTO 4 jam belum dapat dinyatakan tercapai karena titik pemulihan dan durasi restore belum diukur secara formal.

Detail prosedur dan hasil pengujian terdapat pada:

- [Panduan Backup & Disaster Recovery](docs/operations/backup_disaster_recovery.md)
- [Laporan Uji Restore 6 Desember 2026](docs/backup_restore/restore_test_2026-12-06.md)
- [Laporan Kualitas Data](docs/data_quality_report.md)

## Pengujian

Jalankan unit test lokal:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Pada verifikasi 7 Desember 2026, seluruh **13 pengujian unit lulus**. Tes mencakup operasi scheduler, retry error transien, lock, sanitasi log, backup/checksum/GZIP/retensi, serta restore guard/verifikasi menggunakan pengujian lokal atau mocked. Hasil ini bukan pengujian end-to-end untuk pemuatan batch baru ke Railway.

## Struktur Proyek

```text
BorneoAutoPrimaDWH/
├── dashboard/
│   ├── assets/
│   ├── components/
│   ├── pages/
│   └── certs/
├── data/
│   ├── raw/                  # Dataset CSV sumber
│   ├── processed/
│   └── rejected/
├── docs/
│   ├── backup_restore/
│   │   ├── evidence/
│   │   └── restore_test_2026-12-06.md
│   ├── erd/
│   ├── operations/
│   ├── data_governance.md
│   ├── data_quality_report.md
│   ├── data_dictionary.md
│   ├── data_mapping.md
│   └── data_profiling.md
├── etl/
├── scripts/
├── sql/
├── tests/
├── .env.example
├── requirements.txt
└── README.md
```

File log, backup database, `.env`, virtual environment, dan Streamlit Secrets diabaikan oleh Git. Jangan menambahkan file kredensial atau arsip backup ke repository.

## Sumber Dataset

1. **Used Car Dataset** (uploader: `rishabhkarn`, Kaggle): https://www.kaggle.com/datasets/rishabhkarn/used-car-dataset — file lokal: `data/raw/Used Car Dataset-selected-columns.csv` (1.553 baris, 13 kolom). Lisensi dataset belum diverifikasi pada salinan lokal/offline.
2. **Global Fuel Prices: 100 Years (1924–2024)** (uploader: `edudev-commons-org`, Kaggle): https://www.kaggle.com/datasets/edudev-commons-org/global-fuel-prices-100-years-19242024 — file lokal: `data/raw/oil dataset.csv` (2.525 baris, 13 kolom). Lisensi dataset belum diverifikasi pada salinan lokal/offline.

## Dokumentasi

- [Data Governance](docs/data_governance.md)
- [Laporan Kualitas Data](docs/data_quality_report.md)
- [Data Dictionary](docs/data_dictionary.md)
- [Data Mapping](docs/data_mapping.md)
- [Data Profiling](docs/data_profiling.md)
- [ERD Galaxy Schema](docs/erd/galaxy_schema.mmd)
- [Panduan Scheduling ETL](docs/operations/etl_scheduling.md)
- [Panduan Backup & Disaster Recovery](docs/operations/backup_disaster_recovery.md)
- [Laporan Uji Restore](docs/backup_restore/restore_test_2026-12-06.md)
