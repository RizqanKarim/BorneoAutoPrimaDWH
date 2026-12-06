# Panduan Backup & Disaster Recovery — Borneo Auto Prima DWH

Dokumen ini menjelaskan rancangan pencadangan (*backup*) dan verifikasi pemulihan (*restore verification*) untuk database Railway MySQL 8.4.13 (`staging_db`, `dwh_db`, `mart_db`).

---

## 1. Sasaran Desain (Target RPO & RTO)

- **Target RPO (*Recovery Point Objective*):** **24 jam** *(target desain — belum terbukti hingga uji restore aktual dilakukan)*.
- **Target RTO (*Recovery Time Objective*):** **4 jam** *(target desain — belum terbukti hingga uji restore aktual dilakukan)*.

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
