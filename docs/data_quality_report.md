# Laporan Kualitas Data
## Borneo Auto Prima Data Warehouse

Tanggal: 7 Desember 2026

### 1. Informasi Dataset

- Nama: Used Car Dataset-selected-columns.csv
- Jumlah baris: 1.553
- Jumlah kolom: 13
- SHA-256: DFDF34A359261AE55968B292E5167BB227C0EA1E50CBB3FFEA54EF5E56A7058C

Dataset asli dipertahankan dan tidak diubah secara langsung.
Cars Datasets 2025.csv tidak digunakan sebagai pengganti karena merupakan dataset berbeda.

### 2. Hasil Validasi Sebelumnya

Berdasarkan hasil ETL dry-run tanggal 6 Desember 2026:

| Temuan | Jumlah |
|---|---:|
| REJECTED_SHIFTED_ROWS | 50 |
| EXACT_DUPLICATES | 424 |
| ANOMALY_MILEAGE | 174 |
| ANOMALY_ENGINE | 131 |
| ANOMALY_TORQUE | 846 |
| OUTLIER_KMS_WARNING | 3 |
| CNG_NO_FUEL_PRICE | 17 |

Error: 0
Warning: 7 kategori

Angka di atas merupakan hasil pemeriksaan sebelumnya dan perlu diverifikasi kembali melalui dry-run terbaru.

### 3. Kebijakan Penanganan Torque

- Data torque raw tetap dipertahankan.
- Nilai torque bersih harus memenuhi rentang lebih dari 0 hingga 1.000 Nm.
- Nilai yang tidak memenuhi aturan tersebut tidak digunakan sebagai nilai bersih dan ditetapkan NULL.
- Tidak dilakukan pembagian otomatis dengan 10 atau 100.
- Anomali tetap dicatat dalam hasil validasi.

### 4. Kebijakan Temuan Lain

- Duplikasi dicatat dan tidak langsung dihapus dari data raw.
- Baris bergeser ditangani melalui mekanisme rejected data.
- Anomali mileage dan engine mengikuti aturan validasi ETL.
- Outlier kms tetap dicatat untuk pemeriksaan.
- CNG tanpa harga BBM tidak diberi harga pengganti secara otomatis.

### 5. Kesimpulan

Dataset memiliki sejumlah temuan kualitas data yang perlu ditangani melalui proses validasi, transformasi, dan pencatatan rejected data.

Data raw dipertahankan untuk menjaga keterlacakan sumber data. Perbaikan hanya dilakukan apabila terdapat bukti yang dapat dipertanggungjawabkan.
