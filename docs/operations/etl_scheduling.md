# Panduan Scheduling ETL — Borneo Auto Prima DWH

Dokumen ini menjelaskan penjadwalan ETL mingguan ke **Railway MySQL 8.4.13** menggunakan **Windows Task Scheduler** dan `etl/scheduler_runner.py`.

---

## 1. Spesifikasi Jadwal & Ketergantungan

- **Nama Task:** `BorneoAutoPrima_ETL_Railway_Weekly`
- **Target Database:** Railway MySQL (`--target railway` secara eksplisit; default umum `.env` tetap `ETL_TARGET=local`)
- **Frekuensi & Waktu:** Setiap hari **Senin pukul 02:00** (zona waktu Windows: **Asia/Pontianak / WIB**)
- **Mode Default Aman:** `ETL_SCHEDULE_MODE=dry-run` (mode `apply` hanya aktif bila diubah secara eksplisit oleh pengguna)
- **Ketergantungan:** Komputer Windows harus dalam keadaan **menyala**, **tidak sleep**, dan **terhubung ke internet**.

---

## 2. Lock File, Retry Selektif, & Logging

- **Owner-Safe Stale Lock (`logs/etl_railway.lock`):**
  - Menyimpan `pid` dan timestamp UTC proses pemilik lock.
  - Jika lock sudah ada dan `pid` masih aktif berjalan, eksekusi baru ditolak.
  - Jika lock berasal dari proses yang sudah mati (*stale lock*), lock diambil alih secara aman; hanya proses pemilik (`owner_pid`) yang berhak menghapus lock saat selesai.
- **Retry Selektif (`RETRY_MAX=3`, `RETRY_DELAY_SECONDS=300`):**
  - **Di-retry:** Hanya gangguan koneksi/jaringan sementara yang disetujui (`1040`, `2002`, `2003`, `2006`, `2013`, `TimeoutError`, `ConnectionError`).
  - **TIDAK di-retry:** Error lock/deadlock (`1205`, `1213`), validation error (`exit code 1`), hash mismatch (`exit code 2`), permission denied (`1044`/`1045`/`1142`), SQL syntax (`1064`), missing table/column (`1146`/`1054`), maupun error konfigurasi.
- **Logging Terstruktur (`logs/etl_schedule.log`):** Mencatat `started_at_utc`, `finished_at_utc`, `duration_seconds`, `batch_id` (bila tersedia), `target`, `mode`, `status`, `attempts`, `error_type`, `error_detail` (disanitasi, bebas password/URL), dan `exit_code`. Folder `logs/` diabaikan Git.

---

## 3. Langkah Penggunaan Manual

1. **Uji dry-run terjadwal secara manual:**
   ```powershell
   .\.venv\Scripts\python.exe -m etl.scheduler_runner --target railway --mode dry-run
   ```
2. **Daftarkan Task Scheduler (dilakukan manual setelah disetujui):**
   ```powershell
   .\scripts\register_etl_task.ps1
   ```
3. **Nonaktifkan / hapus task:**
   ```powershell
   .\scripts\unregister_etl_task.ps1 -Action Disable
   ```
