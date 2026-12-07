
# Backup and Restore Verification Record

## 1. Informasi Pengujian

- Tanggal pengujian: 6 Desember 2026
- Sumber backup: Railway MySQL
- Versi MySQL sumber: 8.4.13
- Versi MySQL target restore: 8.4.13
- Metode pengujian: Restore ke Docker MySQL terisolasi
- Status akhir: SUCCESS

## 2. Informasi File Backup

- Nama file:
  `borneo_railway_daily_20261206_060629_UTC.sql.gz`
- Lokasi:
  `backup/railway/daily/`
- Ukuran: 832.586 bytes
- SHA-256:
  `90328df324fb2fdbb808057be57f2f6b8fe1cd0c5a530dbebcc1e2ecf57982d0`
- Verifikasi checksum: PASS
- Verifikasi integritas GZIP: PASS

## 3. Lingkungan Restore

- Docker container: `bap-restore-mysql84`
- Docker volume: `bap-restore-data`
- Image: `mysql:8.4.13`
- Host: `127.0.0.1`
- Port lokal: `3307`
- Port internal MySQL: `3306`
- Server hostname: `d3557c3d59d6`
- Login account: `root@%`

## 4. Hasil Restore

- Status import SQL: SUCCESS
- Status restore guard: PASS
- Status restore verification: PASS

### Struktur Database

| Database | Tables | Views |
|---|---:|---:|
| staging_db | 5 | 0 |
| dwh_db | 11 | 0 |
| mart_db | 0 | 3 |
| Total | 16 | 3 |

### Verifikasi Jumlah Baris

| Objek | Jumlah Baris |
|---|---:|
| fact_unit_mobil | 1.106 |
| fact_harga_bbm | 2.525 |
| fact_biaya_bbm_unit | 7.381 |
| vw_mart_inventaris | 1.106 |
| vw_mart_harga_bbm | 2.525 |
| vw_mart_biaya_bbm_unit | 7.381 |

### Verifikasi View

Ketiga view berhasil dipulihkan dengan konfigurasi:
- DEFINER: `root@localhost`
- SECURITY_TYPE: `DEFINER`

## 5. Kesimpulan

Proses pemulihan backup dari Railway ke lingkungan
Docker MySQL 8.4.13 berhasil dilakukan.

Seluruh tiga database berhasil diverifikasi dengan
16 tabel dan 3 view. Jumlah baris pada tiga tabel fakta
dan tiga view Data Mart yang diperiksa sesuai dengan
hasil yang diharapkan.

Pengujian ini membuktikan bahwa proses impor dan
pemeriksaan struktur database berhasil dilakukan pada
lingkungan pengujian yang terisolasi.

Catatan: Verifikasi jumlah baris dilakukan pada enam
objek yang disebutkan, bukan perbandingan seluruh isi
database secara baris demi baris.

## 6. Bukti Pengujian

- 01_backup_checksum.png
- 02_restore_import.png
- 03_restore_verify.png
- 04_docker_container.png
