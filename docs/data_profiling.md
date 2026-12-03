# Data Profiling Evidence — Borneo Auto Prima DWH

Dokumen ini menyimpan bukti hasil profiling aktual terhadap kedua file CSV sumber tanpa mengubah isi file raw.

---

## 1. Identitas & Integritas File Sumber

| File | Ukuran | Baris Data | Kolom | SHA-256 |
|---|---:|---:|---:|---|
| `data/raw/Used Car Dataset-selected-columns.csv` | 178.242 bytes | 1.553 | 13 | `dfdf34a359261ae55968b292e5167bb227c0ea1e50cbb3ffea54ef5e56a7058c` |
| `data/raw/oil dataset.csv` | 239.944 bytes | 2.525 | 13 | `7afc1e40402af7bf3be5c2a3a66618a9bb36452f273bd94fa159bf95019c5906` |

---

## 2. Hasil Profiling `Used Car Dataset-selected-columns.csv`

### 2.1 Ringkasan Umum
- **Total baris:** `1.553` baris (`source_row_number` 1..1553, atau baris CSV 2..1554).
- **Duplikat persis:** `424` baris (`27,30%`).
- **Baris bergeser (*column shift*):** `50` baris (`48` baris dengan nilai `'cc'` pada kolom `ownsership`, plus `2` baris pada baris CSV `800` & `820` dengan `'Third Party insurance'` pada `registration_year`).
- **Nilai valid `seats` (non-shifted):** `{4, 5, 6, 7, 8}` (`5`: 1.353, `7`: 156, `4`: 22, `6`: 18, `8`: 2; plus `67000`: 2 pada baris bergeser).
- **Komposisi `fuel_type`:** `Petrol` (`1.013`), `Diesel` (`516`), `CNG` (`22`), `'5 Seats'` (`2` pada baris bergeser).

### 2.2 Pemeriksaan `max_power(bhp)` vs `engine(cc)`
- **`1.550` dari `1.553` baris** memiliki nilai teks/angka yang **identik** antara `engine(cc)` dan `max_power(bhp)`.
- **`3` baris berbeda/kosong** (keduanya bernilai kosong/NULL, sehingga tidak ada nilai daya mesin valid):

| Baris CSV | `car_name` | `engine(cc)` | `max_power(bhp)` | Indikasi Validitas |
|---:|---|---:|---:|---|
| 515 | `2011 Toyota Etios G` | *(kosong)* | *(kosong)* | Tidak valid / NULL |
| 535 | `2011 Toyota Etios G` | *(kosong)* | *(kosong)* | Tidak valid / NULL |
| 591 | `2011 Toyota Etios G` | *(kosong)* | *(kosong)* | Tidak valid / NULL |

**Kesimpulan:** `max_power(bhp)` tidak dapat digunakan sebagai ukuran daya mesin yang valid dan diisi `NULL` pada Silver/Gold.

### 2.3 Pemeriksaan `engine(cc)` Rentang `6.500`–`10.000` (46 Baris Non-Shifted)
- Pada baris dengan `mileage(kmpl) <= 50` dan `500 <= engine(cc) <= 10.000` (`1.325` baris), rentang kapasitas mesin asli adalah **`796 cc`** (`2009 Maruti Alto 800 LXi`) hingga **`5.461 cc`** (`2014 Mercedes-Benz S-Class S 500 L`).
- Ditemukan tepat **`46` baris** non-shifted dengan `engine(cc)` antara `6.500` dan `10.000`. Seluruhnya terbukti merupakan **nilai `max_power(bhp)` tanpa titik desimal yang bergeser ke kolom `engine(cc)`** karena kolom `mileage(kmpl)` kosong (sehingga kapasitas mesin asli masuk ke kolom `mileage(kmpl)`):
  - Contoh bukti:
    - Baris CSV `150`: `2021 Maruti Baleno Sigma` → `mileage(kmpl) = 1197`, `engine(cc) = 8180` (`81,80 bhp`).
    - Baris CSV `151`: `2014 Hyundai i10 Magna 1.1L` → `mileage(kmpl) = 1086`, `engine(cc) = 6805` (`68,05 bhp`).
    - Baris CSV `278`: `2020 Kia Sonet GTX Plus Diesel BSVI` → `mileage(kmpl) = 1493`, `engine(cc) = 9863` (`98,63 bhp`).
    - Baris CSV `281`: `2020 Renault KWID 1.0 RXL BSVI` → `mileage(kmpl) = 999`, `engine(cc) = 6706` (`67,06 bhp`).
    - Baris CSV `524`: `2012 Maruti Wagon R LX BS IV` → `mileage(kmpl) = 998`, `engine(cc) = 6704` (`67,04 bhp`).
    - Baris CSV `555`: `2012 Maruti Swift Dzire LXI` → `mileage(kmpl) = 1197`, `engine(cc) = 8850` (`88,50 bhp`).
    - Baris CSV `624`: `2021 Tata Altroz XE Diesel` → `mileage(kmpl) = 1497`, `engine(cc) = 8877` (`88,77 bhp`).
    - Baris CSV `904`: `2014 Maruti Ritz VXi` → `mileage(kmpl) = 1197`, `engine(cc) = 8580` (`85,80 bhp`).
    - Baris CSV `1329`: `2013 Maruti Ritz LDi` → `mileage(kmpl) = 1248`, `engine(cc) = 7394` (`73,94 bhp`).
- **Kesimpulan batas `engine_cc`:** Rentang valid ditetapkan **`500 <= engine_cc <= 6500`**. Nilai `< 500` (`42` baris), `6500 < x <= 10000` (`46` baris), dan `> 10000` (`43` baris) ditandai `NULL` + `ANOMALY_ENGINE`.

### 2.4 Pemeriksaan `mileage(kmpl)` & `kms_driven` (1.503 Baris Non-Shifted)
- **`mileage(kmpl)`:** `3` NULL, min `7,81`, median `18,9`, `174` baris `> 50` (hingga `3.996,0`, indikasi pergeseran `engine(cc)`). Aturan valid: `0 < mileage_kmpl <= 50`.
- **`kms_driven`:** `0` NULL, min `620`, median `49.594`, p95 `103.209`, p99 `144.234`, max `810.000`.
  - Nilai ekstrem tertinggi: `810.000` (`2020 Ford Ecosport 1.5 Diesel Titanium`, baris CSV `1133`), `790.000` (`2020 Hyundai Venue SX Plus Turbo DCT`, baris CSV `1096`), dan `260.000` (`2012 Toyota Innova 2.5 VX 7 STR BSIV`, baris CSV `1422`).
  - *Hard validation:* `kms_driven > 0`. *Warning/outlier review:* `kms_driven > 200.000` atau `kms_per_tahun > 50.000` (tetap dimuat dengan flag `OUTLIER_KMS_WARNING`).

---

## 3. Hasil Profiling `oil dataset.csv`
- **Total baris:** `2.525` baris (`1924`–`2024` × `25` negara, masing-masing tepat `101` baris).
- **Nilai kosong:** `0`. **Duplikat persis / `(year, country)`:** `0`.
- **Validasi konsistensi:**
  - `gasoline_usd_per_liter`: min `0,0049`, median `0,0551`, max `2,4559`.
  - `diesel_usd_per_liter`: min `0,0030`, median `0,0502`, max `2,5788`.
  - `oil_price_shock_idx`: min `0,72`, median `1,0`, max `1,55`.
  - `inflation_deflator_2024`: min `1,0`, median `6,3692`, max `24,1538`.
  - `price_tier` (`5` kategori harga bensin): `Very Low (<$0.30)` (1.790), `Low ($0.30–$0.70)` (305), `Medium ($0.70–$1.10)` (207), `High ($1.10–$1.60)` (162), `Very High (>$1.60)` (61) — konsisten 100% dengan batas `gasoline_usd_per_liter`.
