# Panduan Scheduling ETL — Borneo Auto Prima DWH

Dokumen ini menjelaskan penjadwalan ETL mingguan ke **Railway MySQL 8.4.13** menggunakan **Windows Task Scheduler** dan `etl/scheduler_runner.py`.

---

## 1. Spesifikasi Jadwal & Ketergantungan

- **Nama Task:** `BorneoAutoPrima_ETL_Railway_Weekly`
- **Target Database:** Railway MySQL (`--target railway` secara eksplisit; default umum `.env` tetap `ETL_TARGET=local`)
- **Frekuensi & Waktu:** Setiap hari **Senin pukul 02:00** (zona waktu Windows: **Asia/Makassar / WITA (UTC+08:00)**).
- **Mode Scheduler:** Fallback kode adalah `dry-run` jika `ETL_SCHEDULE_MODE` tidak diatur. Konfigurasi lingkungan proyek saat ini menggunakan `ETL_SCHEDULE_MODE=apply` sejak 7 Desember 2026.
- **Ketergantungan:** Komputer Windows harus menyala, terhubung ke internet, dan dapat menjalankan Windows Task Scheduler. `WakeToRun=False`, sehingga komputer tidak otomatis dibangunkan dari kondisi sleep.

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

## 4. Status Verifikasi Operasional (7 Desember 2026)

- **Mode aktif:** `.env` menggunakan `ETL_SCHEDULE_MODE=apply`. Pemeriksaan environment variable Process, User, dan Machine tidak menemukan nilai yang menimpa konfigurasi tersebut.
- **Target:** Task menggunakan target Railway secara eksplisit.
- **Pengujian manual APPLY:** Berhasil. Sistem mengenali hash kedua sumber identik dengan batch yang sudah selesai dan melewati pemuatan ulang.
- **Pengujian Windows Task Scheduler:** `Start-ScheduledTask` berhasil dijalankan. `LastTaskResult=0` dan log mencatat `mode=apply`, `status=SUCCESS`, serta `exit_code=0`.
- **Batasan pengujian:** Pengujian APPLY tersebut menghasilkan `SKIP` karena batch sudah selesai. Pemuatan aktual untuk batch baru belum diuji dalam rangkaian verifikasi ini.
- **Jadwal berikutnya:** Senin, 14 Desember 2026 pukul 02.00 WITA.
- **Perbaikan logging:** Parser `BATCH_ID_RE` kini mengenali format `batch_id=` dan `last_batch=`, sehingga metadata batch pada hasil `SKIP` dapat dicatat pada field `batch_id`. Tes regresi skenario `SKIP` lulus; seluruh `13` pengujian unit juga lulus pada 7 Desember 2026.
