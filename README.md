# Borneo Auto Prima Data Warehouse

Implementasi Data Warehouse serta Dashboard BI untuk Optimalisasi Inventaris dan Strategi Pembelian Mobil Bekas pada **Borneo Auto Prima** (studi kasus dealer mobil bekas di Banjarmasin, Kalimantan Selatan).

## Arsitektur
- **Pendekatan:** Kimball **Galaxy Schema** (7 tabel dimensi, 3 tabel fakta, SCD Type 1).
- **Database (MySQL 8.4.3 / Laragon 8.6.1):**
  1. `staging_db` (Bronze: raw & rejected + Silver: clean)
  2. `dwh_db` (Gold: Data Warehouse)
  3. `mart_db` (Gold: Data Mart Views untuk Power BI)
- **ETL:** Python `3.12.6` (`.venv`), `pandas`, `SQLAlchemy`, `PyMySQL`, `python-dotenv`.
- **BI Dashboard:** Power BI Desktop (3 halaman: Ringkasan Eksekutif, Inventaris, Analisis BBM).

## Dokumentasi Perencanaan
- [Data Dictionary](docs/data_dictionary.md)
- [Data Mapping (Raw → Clean → DWH → Mart)](docs/data_mapping.md)
- [Business Rules & Data Quality](docs/business_rules.md)
