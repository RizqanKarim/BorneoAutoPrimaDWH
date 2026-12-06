# Borneo Auto Prima Data Warehouse

Implementasi Data Warehouse serta Dashboard BI untuk Optimalisasi Inventaris dan Strategi Pembelian Mobil Bekas pada **Borneo Auto Prima** (studi kasus dealer mobil bekas fiktif di Banjarmasin, Kalimantan Selatan).

## Arsitektur
- **Pendekatan:** Kimball **Galaxy Schema** (7 tabel dimensi, 3 tabel fakta, SCD Type 1).
- **Database (MySQL 8.4.3 / Laragon 8.6.1, engine InnoDB):**
  1. `staging_db` (Bronze: `staging_unit_raw`, `staging_bbm_raw`, `staging_unit_rejected`; Silver: `staging_unit_clean`, `staging_bbm_clean`)
  2. `dwh_db` (Gold: 7 Dimensi, 3 Fakta, dan `etl_audit_log` sesuai Gambar 2.10 Bab II)
  3. `mart_db` (Gold: 2 Data Mart logis dalam 3 SQL views untuk Power BI)
- **ETL:** Python `3.12.6` (`.venv`), `pandas`, `SQLAlchemy`, `PyMySQL`, `cryptography`, `python-dotenv`.
- **BI Dashboard:** Power BI Desktop (3 halaman: Ringkasan Eksekutif, Inventaris, Analisis BBM).

## Prasyarat & Instalasi
1. **MySQL 8.4.3** (via Laragon 8.6.1) aktif di `127.0.0.1:3306`.
2. **Python 3.12.6** dengan virtual environment `.venv`:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements.txt
   ```
3. Salin `.env.example` menjadi `.env` dan isi kredensial lokal (jangan commit `.env`).

## Cara Menjalankan ETL (Lokal Laragon & Cloud Railway)
Pipeline ETL mendukung dua target tanpa mengubah kode atau menaruh password di repositori:
- **Mode Lokal (Default — `ETL_TARGET=local`):** Menggunakan variabel `DB_HOST`, `DB_PORT`, `DB_ETL_USER`, `DB_ETL_PASSWORD` pada `.env`.
  ```powershell
  .\.venv\Scripts\python.exe -m etl.run_etl --dry-run
  ```
- **Mode Cloud Railway (`ETL_TARGET=railway` atau `--target railway`):** Menggunakan variabel `RAILWAY_DB_*` dan `RAILWAY_SSL_*` pada `.env` dengan sertifikat CA `dashboard/certs/railway-ca.pem` (`RAILWAY_SSL_VERIFY_CERT=true`, `RAILWAY_SSL_VERIFY_IDENTITY=false` karena sertifikat server Railway tidak memiliki SAN).
  ```powershell
  .\.venv\Scripts\python.exe -m etl.run_etl --target railway --dry-run
  ```
- Untuk mengeksekusi pemuatan data sesungguhnya, ganti `--dry-run` menjadi `--apply` setelah peninjauan.
- Hubungkan dashboard Streamlit ke `mart_db` menggunakan akun `streamlit_reader` (`bi_reader`).

## Struktur Proyek
```text
BorneoAutoPrimaDWH/
├── backup/
├── dashboard/screenshots/
├── data/
│   ├── raw/          # Dataset CSV asli (tidak diubah)
│   ├── processed/
│   └── rejected/
├── docs/
│   ├── erd/galaxy_schema.mmd
│   ├── operations/
│   │   ├── etl_scheduling.md
│   │   └── backup_disaster_recovery.md
│   ├── business_rules.md
│   ├── data_dictionary.md
│   ├── data_governance.md
│   ├── data_mapping.md
│   └── data_profiling.md
├── etl/
├── logs/
├── scripts/
├── sql/
├── tests/
├── .env.example
├── .gitignore
├── requirements.txt
└── README.md
```

## Sumber Dataset
1. **Used Car Dataset** (uploader: `rishabhkarn`, Kaggle): https://www.kaggle.com/datasets/rishabhkarn/used-car-dataset — File lokal: `data/raw/Used Car Dataset-selected-columns.csv` (`1.553` baris, `13` kolom). *Lisensi dataset: belum terverifikasi pada salinan lokal/offline.*
2. **Global Fuel Prices: 100 Years (1924–2024)** (uploader: `edudev-commons-org`, Kaggle): https://www.kaggle.com/datasets/edudev-commons-org/global-fuel-prices-100-years-19242024 — File lokal: `data/raw/oil dataset.csv` (`2.525` baris, `13` kolom). *Lisensi dataset: belum terverifikasi pada salinan lokal/offline.*

## Dokumentasi Tata Kelola & Operasional
- [Data Governance](docs/data_governance.md)
- [Panduan Scheduling ETL](docs/operations/etl_scheduling.md)
- [Panduan Backup & Disaster Recovery](docs/operations/backup_disaster_recovery.md)
