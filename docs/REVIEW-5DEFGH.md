# Scope 5D–5H · Panduan review tanpa HP

Tahap ini mencakup logika keuangan, penyimpanan SQLite dan API. Gunakan data simulasi. Layar Flutter untuk alur lengkap dan penyelarasan Figma masuk 5J. Pengujian perangkat dan audit akhir masih menunggu.

## Contoh yang bisa diperiksa

| Tahap | Skenario | Hasil yang diharapkan | Bukti |
| --- | --- | --- | --- |
| 5D | Rp100.000 dibagi rata ke tiga anggota | Rp33.333,34, Rp33.333,33 dan Rp33.333,33. ID keanggotaan terkecil mendapat sisa satu sen. | [Ledger](../backend/tests/test_ledger.py) |
| 5E | Transfer Rp300.000 dari Personal ke Together dengan biaya Rp2.500 | Personal berkurang Rp302.500, Together bertambah Rp300.000. Hanya biaya yang masuk pengeluaran. Kegagalan di tengah proses membatalkan semua perubahan. | [Transfer](../backend/tests/test_transfers.py) |
| 5F | Alex membayar Rp200.000 dari uang pribadi untuk dua orang. Jamie sudah melunasi Rp100.000. Alex mendapat refund Rp50.000. | Bagian bersih Rp75.000 per orang. Alex berutang balik Rp25.000 kepada Jamie. Riwayat lunas tetap utuh dan kas bersama tidak berubah. | [Utang dan refund](../backend/tests/test_debts.py) |
| 5G | Dua anggota mengalokasikan dana ke tujuan bersama lalu membatalkannya | Setiap bagian kembali ke dana bebas kontributornya. Saldo kas tetap. Limit Rp0 berbeda dari kategori tanpa limit. | [Planning](../backend/tests/test_planning.py) |
| 5H | Anggota yang hanya boleh melihat laporan mencoba mengekspor | API menolak. Penerima transfer tanpa akses ke sisi pengirim tidak melihat identitas atau saldo workspace pengirim di CSV maupun JSON. | [Laporan dan privasi](../backend/tests/test_reports.py) |

### Cek satu alur dari awal sampai akhir

1. Mulai dengan Rp500.000 di Personal dan Rp0 di Together.
2. Catat transfer beserta biaya seperti pada 5E. Sisa Personal Rp197.500. Mengulangi permintaan yang sama setelah respons hilang menghasilkan satu transfer.
3. Di Together alokasikan Rp250.000 ke goal. Kas Rp300.000 dan dana bebas Rp50.000. Preview tidak mengubah saldo.
4. Catat pengeluaran nyata Rp80.000. Kas menjadi Rp220.000. Alokasi dipertahankan dan muncul kekurangan Rp30.000.
5. Untuk bulan yang sama, bandingkan Home, laporan dan ekspor. Ketiganya menunjukkan Rp220.000. Pemasukan Rp0, pengeluaran Rp80.000. [Lihat tes lintas fitur](../backend/tests/test_cross_feature.py).

## Keputusan akses

- Viewer dapat mengajukan pembayaran utangnya sendiri sebagai debitur. Sebagai kreditur, ia dapat mengonfirmasi atau menolak dengan alasan serta mengatur pengingat. Izin ini tidak memperbolehkan perubahan transaksi, pengelolaan workspace, atau akses ke ekspor.
- Pengaju sengketa atau Owner dapat menandai sengketa selesai dengan catatan wajib. Status sengketa tidak mengubah saldo. Koreksi keuangan tetap memerlukan tindakan terpisah.
- Pencipta transaksi dengan izin edit dapat mengubah atau membatalkan transaksi yang memenuhi syarat. Riwayat versi tetap tersedia. Setelah pembayaran terkonfirmasi, gunakan koreksi tertaut. Owner bisa mencatat koreksi tertaut untuk transaksi mantan anggota.
- Transfer hanya mencatat perpindahan selesai antara dua workspace berbeda dengan mata uang sama. Sumber dan tujuan harus mengizinkan pembuatan transaksi. Masing-masing sisi memakai keanggotaan pengguna yang mencatat. Biaya terpisah dibebankan ke sisi sumber.
- Penghapusan akun membersihkan data pribadi. Transaksi di sisi bersama tetap ada. Penutupan workspace menggunakan soft deletion dan menyimpan riwayat.

## Jalankan pemeriksaan

Dari root repo di Windows dengan Python 3.12, ikuti [setup 5A–5C](REVIEW-5ABC.md) untuk membuat virtual environment dan memasang dependensi. Perintah berikut menggunakan database uji sementara dan tidak memerlukan server aktif.

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m pytest -v tests/test_cross_feature.py
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\ruff.exe check app tests alembic
.\.venv\Scripts\ruff.exe format --check app tests alembic
```

Untuk tes manual gunakan [instance lokal terisolasi](REVIEW-5ABC.md#start-an-isolated-local-instance). Migrasikan database uji dengan `alembic upgrade head`. Verifikasi `alembic current` dan `GET /api/v1/health` menunjukkan `0010`. Database yang sudah diinisialisasi tidak perlu admin baru. Jangan jalankan migrasi pada data nyata untuk review ini.

## Cara mencoba API

Gunakan [Swagger lokal](http://127.0.0.1:8000/docs) saat server pengujian aktif. Masuk lewat `POST /api/v1/auth/login` dan pakai token di Authorize. Contoh di bawah relatif terhadap `/api/v1`. Ganti ID sesuai respons. Nominal dikirim sebagai string desimal tanpa pemisah ribuan. Tanggal bisnis mengikuti zona waktu workspace.

Setiap penulisan keuangan memakai header `Idempotency-Key` berupa UUID baru per tindakan. Buat dengan `[guid]::NewGuid()` di PowerShell. Ketika hasilnya belum pasti, kirim ulang isi dan kunci yang sama. Mengubah isi dengan kunci yang sama menghasilkan 409. Untuk edit gunakan versi terbaru.

1. Buat kategori dengan `POST /workspaces/{w}/categories` dan isi `{"name":"Makan","direction":"expense"}`.
2. Ambil ID anggota aktif dari `GET /workspaces/{w}/memberships`. Gunakan `POST /workspaces/{w}/transactions/preview` dengan contoh di bawah, lalu simpan melalui `POST /workspaces/{w}/transactions`.

```json
{
  "kind": "privately_funded_shared_expense",
  "amount": "200000.00",
  "currency": "IDR",
  "business_date": "2025-01-15",
  "category_id": 1,
  "payer": 1,
  "split": {"method":"equal","membership_ids":[1,2]}
}
```

3. Untuk persentase gunakan `"method":"percentage"` dan `"values":["40","60"]`. Untuk nominal tetap gunakan `"method":"fixed"` dan `"values":["80000","120000"]`. Urutan nilai mengikuti ID anggota. Untuk pengeluaran kas gunakan `shared_cash_expense` tanpa payer.
4. Di `/workspaces/{w}/debts`, masuk sebagai debitur dan ajukan `POST .../{d}/payments` dengan `{"amount":"100000","payment_date":"2025-01-16"}`. Kreditur mengirim `{}` ke `.../{d}/payments/{p}/confirm` atau `{"reason":"Belum diterima"}` ke `.../reject`.
5. Coba `POST /workspaces/{w}/transactions/{t}/refunds/preview` dengan `{"amount":"50000","business_date":"2025-02-14"}`. Periksa jumlah dan arah utang, lalu konfirmasi di `.../refunds` dengan isi yang sama. Saldo dan pembayaran diperiksa ulang saat simpan.
6. Untuk transfer buka `GET /workspaces/{w}/transfer-destinations`. Kirim `{"source":1,"destination":2,"principal":"300000","fee":"2500","business_date":"2025-02-01"}` ke `POST /transfers/preview`. Tambahkan `"confirm":true` saat mencatat di `POST /transfers`.
7. Untuk laporan pilih `GET /workspaces/{w}/reports/monthly?year=2025&month=1` atau `.../reports/annual?year=2025`. Tambahkan `member` untuk filter anggota. Gunakan `.../reports/breakdown` untuk menelusuri transaksi. Saldo awal tercatat pada tanggal pembukaan, sehingga transaksi sebelum pembukaan muncul di periode historisnya sendiri.
8. Coba `GET /workspaces/{w}/exports/preview?year=2025&dataset=all&format=csv` dan unduh melalui `.../exports` dengan parameter identik. Pilih JSON bila dibutuhkan. Hak ekspor diperiksa ulang saat pengunduhan. Ekspor laporan membutuhkan izin laporan juga.

## Catatan untuk uji berikutnya

- Pengingat berada di dalam aplikasi. Kirim `{}` untuk pengingat langsung atau `{"due_at":...}` dengan waktu Unix dalam detik untuk jadwal sekali kirim. Server memeriksa saat mulai dan setiap 30 detik. Pilihan tampilan notifikasi hanya nama aplikasi atau teks generik. Layanan push perangkat belum diaktifkan.
- Pilihan bahasa, tema, urutan Home yang mempertahankan Budget left, dan privasi notifikasi disimpan melalui `/me/preferences`. Pilihan periode per pengguna disimpan di `/workspaces/{w}/period`. Katalog sementara `icon_key` dan `color_key` ada di [planning.py](../backend/app/planning.py) untuk dicocokkan dengan Figma pada 5J.
- Ekspor transaksi menggunakan tanggal bisnis, pembayaran menggunakan tanggal bayar, kontribusi menggunakan waktu pencatatan di zona workspace. Detail goal dan utang yang terpilih menunjukkan status saat ekspor. Pengaturan dan kategori merupakan data saat ini. Ekspor laporan menggunakan batas periode yang dipilih.
- [5I](REVIEW-5I.md) mencakup pemeriksaan kontrak, operasi, pencadangan dan pemulihan. Uji di HP, aksesibilitas, tampilan akhir, serta instalasi privat tetap terpisah.
