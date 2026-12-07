# Panduan Backup & Disaster Recovery — Borneo Auto Prima DWH

Dokumen ini menjelaskan rancangan pencadangan (*backup*) dan verifikasi pemulihan (*restore verification*) untuk database Railway MySQL 8.4.13 (`staging_db`, `dwh_db`, `mart_db`).

---

## 1. Sasaran Desain (Target RPO & RTO)

- **Target RPO (*Recovery Point Objective*):** **24 jam** *(target desain). Restore terisolasi tanggal 6 Desember 2026 berhasil, tetapi jarak antara titik backup dan titik pemulihan belum diukur sehingga pencapaian target RPO belum dapat dipastikan.*
- **Target RTO (*Recovery Time Objective*):** **4 jam** *(target desain). Restore terisolasi tanggal 6 Desember 2026 berhasil, tetapi total durasi pemulihan belum dicatat sehingga pencapaian target RTO belum dapat dipastikan.*

---

## 2. Arsitektur Backup via MySQL Login Path (`etl/backup_railway.py`)

- **Autentikasi Login Path (`RAILWAY_BACKUP_LOGIN_PATH=railway-backup`):**
  - Tidak menggunakan `MYSQL_PWD`, tidak menyimpan password di `.env` atau objek Python, dan tidak mengirim password di argumen CLI.
  - *Catatan Keamanan Windows:* `mysql_config_editor` menyimpan kredensial secara *obfuscated* di `%APPDATA%\MySQL\.mylogin.cnf` (bukan enkripsi penuh). Pastikan izin file NTFS `%APPDATA%\MySQL\.mylogin.cnf` dibatasi hanya untuk akun Windows pemilik proyek.
- **Opsi `mysqldump` yang Disesuaikan Kondisi Aktual Railway:**
  ```text
  --login-path=railway-backup --single-transaction --quick --no-tablespaces
  --set-gtid-purged=OFF --skip-triggers --ssl-mode=VERIFY_CA
  --ssl-ca=dashboard/certs/railway-ca.pem --databases staging_db dwh_db mart_db
  ```
  - Tidak memakai `--routines`, `--events`, `--triggers`, `--lock-tables`, maupun hak `PROCESS` karena seluruh `16` tabel fisik menggunakan InnoDB, tidak ada routines/events/triggers, dan `3` views `mart_db` tetap ikut ter-dump.
  - `ssl_verify_identity` tetap `False` karena sertifikat server Railway belum memiliki SAN.
- **Integritas & Retensi:**
  - Setiap backup dikompres ke `.sql.gz`, diuji dekompresi penuh (*gzip CRC/integrity check*), dibuatkan checksum `.sha256`, dan dicatat ke `logs/backup_railway.log`.
  - Retensi (`7` harian, `4` mingguan) hanya menghapus file lama **setelah** backup baru lolos pemeriksaan integritas dan tidak pernah menghapus backup valid terbaru.

### Cara Membuat Login Path Secara Manual (Tanpa Menulis Password ke File/Log)
Jalankan perintah berikut secara interaktif di terminal Windows (Anda akan diminta mengetikkan password secara tersembunyi):
```powershell
mysql_config_editor set --login-path=railway-backup --host=maglev.proxy.rlwy.net --port=38880 --user=backup_user --password
```

---

## 3. Verifikasi Restore Terisolasi (`etl/restore_verify.py`)

- **Guard Target Produksi:** `validate_restore_target()` menolak keras host Railway (`rlwy.net`, `railway`, `maglev.proxy`), menolak skema aktif lokal (`staging_db`, `dwh_db`, `mart_db`), dan mewajibkan `--confirm-isolated-target`.
- **Verifikasi Pasca-Restore (`verify_restored_databases`):** Menggunakan Login Path terpisah (`--login-path=railway-restore-test`) untuk memverifikasi keberadaan 3 database, `16` tabel fisik, `3` views, nama objek penting, serta jumlah baris fakta & view Data Mart.
- **Catatan `DEFINER = root@localhost`:** Ketiga view `mart_db` menggunakan `DEFINER = root@localhost`. Saat memulihkan dump ke instance uji terisolasi, pastikan akun `root@localhost` tersedia pada instance uji tersebut (jangan memberikan `SET_ANY_DEFINER` kepada `backup_user`).

## 4. Status Operasional dan Bukti Pengujian (7 Desember 2026)

### 4.1 Backup Aktual

- Backup manual harian berhasil dibuat pada 7 Desember 2026.
- File: `borneo_railway_daily_20261207_094716_UTC.sql.gz`.
- Ukuran file: 832.586 bytes.
- SHA-256: `2887e0c9886d236c6dc49136dcd64534669fc464dc02a1f04cf28b67fde1d19c`.
- Verifikasi checksum independen: PASS.
- Verifikasi dekompresi GZIP penuh: PASS.
- Task backup harian berhasil diuji melalui pemanggilan manual `Start-ScheduledTask` pada 7 Desember 2026 sekitar pukul 18.00 WITA. Task mencatat `LastTaskResult=0` dan `BACKUP_SUCCESS`; wrapper berakhir dengan exit code 0. Pemicu otomatis pukul 04.00 WITA masih menunggu siklus jadwal berikutnya.


#### Bukti Backup Mingguan melalui Task Scheduler

- Task mingguan dijalankan melalui pemanggilan manual `Start-ScheduledTask` pada 7 Desember 2026 pukul 19.06 WITA.
- `LastTaskResult=0`, status akhir task `Ready`, dan wrapper mencatat exit code 0.
- File: `borneo_railway_weekly_20261207_110608_UTC.sql.gz`.
- Ukuran file: 832.587 bytes.
- SHA-256: `7b1f6cf6586be038267d28a415a4f0a41e331409565d06a67c13222705641427`.
- Verifikasi SHA-256 independen dan file `.sha256`: PASS.
- Verifikasi dekompresi GZIP penuh: PASS, menghasilkan 4.063.511 bytes.
- Jadwal otomatis berikutnya: Minggu, 13 Desember 2026 pukul 06.00 WITA. Pemicu otomatis pada jadwal rutin tersebut belum diuji.

### 4.2 Status Jadwal

- Backup harian: mode `APPLY`, telah diuji melalui Windows Task Scheduler.
- Backup mingguan: mode `APPLY` telah didaftarkan untuk Minggu pukul 06.00 WITA. Task mingguan berhasil diuji melalui pemanggilan manual `Start-ScheduledTask` pada 7 Desember 2026 pukul 19.06 WITA. `LastTaskResult=0` dan wrapper exit code 0. Pemicu otomatis pada jadwal Minggu pukul 06.00 WITA belum teruji.
- Retensi yang dikonfigurasi: 7 backup harian dan 4 backup mingguan.

### 4.3 Hasil Restore

Uji pemulihan tanggal 6 Desember 2026 ke Docker MySQL 8.4.13 berstatus `SUCCESS`. Hasil pemeriksaan mencakup 3 database, 16 tabel, 3 views, serta jumlah baris pada enam objek utama. Pemeriksaan ini bukan perbandingan seluruh isi database secara baris demi baris.

### 4.4 Batasan RPO dan RTO

Target RPO 24 jam dan RTO 4 jam masih merupakan target desain. Pengujian restore telah berhasil, tetapi durasi pemulihan dan titik pemulihan belum diukur secara formal. Karena itu, pencapaian target RPO/RTO belum dapat diklaim.
