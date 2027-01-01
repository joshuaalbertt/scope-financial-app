# Scope 5I · Integrasi API dan operasional (S09)

## Yang bisa diperiksa tanpa HP

Hasil berikut menggunakan akun, nominal, dan kunci uji sementara. Pengujian lokal memakai Windows, Python 3.12.1 dan SQLite 3.43.1. Layanan berjalan di loopback. Pengujian perangkat dan penyambungan layar Flutter sesuai Figma ada di S10. Instalasi privat dan validasi penyimpanan pada host yang dipilih ada di S11.

| Uji | Hasil yang harus terlihat | Bukti |
| --- | --- | --- |
| Respons API | 90 operasi pada 74 path. Tiap operasi punya sedikitnya satu respons sukses yang cocok dengan OpenAPI. Respons gagal yang diuji memakai kode stabil dan ID permintaan. Format JSON, CSV dan JPEG dibedakan. | [Pemeriksa respons](../backend/tests/contract.py) dan [skenario API](../backend/tests/test_contract.py) |
| Transfer bersamaan | Empat kiriman dengan kunci yang sama mencatat satu transfer Rp300.000 dan satu biaya Rp2.500. Saldo awal Rp500.000 menjadi Rp197.500 di sumber dan Rp300.000 di tujuan. Nominal berbeda dengan kunci yang sama ditolak dengan 409. | [Tes operasi](../backend/tests/test_operations.py) |
| Dana untuk dua goal | Dua permintaan masing-masing Rp75 memakai saldo bebas Rp100. Satu berhasil, satu menerima 409. Saldo kas tetap Rp100 dan dana bebas tersisa Rp25. | [Tes konkurensi](../backend/tests/test_operations.py) |
| Database sibuk dan respons gagal | Saat penulis menahan kunci, health tetap terbaca. Penulisan yang kehabisan waktu menerima 503 dengan `Retry-After`. Respons transaksi yang gagal validasi memicu rollback. Kunci semula masih dapat dipakai untuk mencoba lagi. | [Tes percobaan ulang](../backend/tests/test_operations.py) |
| Jejak aktivitas | Transfer punya catatan di kedua workspace. Pembuat pengingat tercatat sebagai manual dan pengiriman sebagai system. SQLite menolak penggantian, perubahan dan penghapusan catatan audit. | [Migrasi 0010](../backend/alembic/versions/0010_audit.py) |
| Upgrade | Pada database sintetis versi 0009, migrasi dua kali ke 0010 mempertahankan sesi, saldo, catatan audit, dan hasil percobaan ulang. | [Uji migrasi](../backend/tests/test_upgrade.py) |
| Pemulihan | Backup termasuk transaksi yang sudah disimpan di WAL. Penulisan yang belum disahkan tidak ikut. Hasil dump logis seluruh tabel dan skema cocok sebelum aplikasi pemulihan dijalankan. Saldo, utang balik Rp25.000, transfer, riwayat, goal dan laporan tahunan tetap cocok melalui API. | [Uji backup dan restore](../backend/tests/test_backup.py) |

Cakupan operasi mengukur keberhasilan contoh nyata untuk tiap kombinasi metode dan path. Variasi izin, status dan nilai yang belum diuji tetap memerlukan audit akhir. Tes lokal juga menjalankan HTTP melalui Uvicorn, memanggil CLI backup saat server aktif, kemudian memulai server terisolasi dari hasil restore. Saldo kedua workspace dan jumlah transfer tetap sama setelah pengiriman ulang.

## Jalankan pemeriksaan

Dari root repo, gunakan Python 3.12 dan virtual environment di [panduan awal](REVIEW-5ABC.md). Perbarui dependensi untuk memakai kontrak dan enkripsi baru.

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\ruff.exe check app tests alembic
.\.venv\Scripts\ruff.exe format --check app tests alembic
.\.venv\Scripts\python.exe -m pytest -q --check-api-coverage
```

Untuk satu kelompok tes, jalankan `python -m pytest -q tests/test_backup.py` dari environment aktif tanpa opsi cakupan penuh. Setiap tes memakai database sementara. CI mewajibkan cakupan penuh pada [seluruh suite](../.github/workflows/ci.yml). Lihat kontrak yang dihasilkan dari kode di `/openapi.json`, dokumentasi interaktif di `/docs` dan versi skema di `/api/v1/health`.

## Panduan backup operator

[Modul backup](../backend/app/backup.py) berjalan di backend. Hanya operator host yang bisa menjalankan perintah ini. Tidak ada endpoint restore. Selalu uji dengan data sintetis terlebih dahulu.

1. Siapkan tiga lokasi terpisah untuk folder database, folder khusus arsip, dan file kunci. Gunakan path absolut. Buat folder arsip dan folder kunci lebih dulu di luar repositori. Batasi akses ke identitas layanan dan operator. Di Windows periksa ACL folder. Di Unix gunakan mode 0700 untuk folder privat dan 0600 untuk kunci.
2. Gunakan volume arsip yang berbeda dari penyimpanan utama saat deployment. Windows membutuhkan rename atomik yang menolak penimpaan. Pada Linux gunakan filesystem yang mendukung hard link dan sinkronisasi direktori. Pastikan volume terpasang dan dapat ditulis sebelum memulai layanan.
3. Buat kunci backup acak sekali saja. Simpan salinan pemulihan terenkripsi secara terpisah dari arsip dan di luar Git. Simpan pula `SCOPE_SECRET` aplikasi melalui pengelola rahasia tepercaya. Keduanya punya fungsi berbeda. Jika kunci backup hilang, arsip tidak dapat dipulihkan. Gunakan kunci dan folder arsip tersendiri untuk setiap instance. Saat rotasi, simpan kunci lama beserta pemetaan ke periode arsipnya di tempat aman.
4. Setel `SCOPE_DATABASE`, `SCOPE_BACKUP_DIR` dan `SCOPE_BACKUP_KEY_FILE` melalui konfigurasi layanan. Kunci mentah tidak dimasukkan ke argumen CLI. Jika kedua variabel backup kosong, penjadwal tidak aktif. Konfigurasi yang hanya menyertakan satu variabel ditolak.
5. Jalankan uji pemulihan di lokasi baru. Periksa kapasitas RAM, disk dan waktu backup pada ukuran database yang diharapkan. SQLite Online Backup API membuat snapshot di memori. Enkripsi AES-256-GCM menggunakan library cryptography dengan nonce acak per arsip dan nama bertanggal yang diautentikasi. Proses ini membutuhkan ruang memori untuk beberapa salinan snapshot. Jangan ubah nama file arsip.

### Latihan mandiri di PowerShell

Gunakan terminal baru dari folder `backend`. Contoh ini membuat database kosong di folder uji unik untuk melatih CLI. Tes otomatis di atas menggunakan data transaksi. Contoh satu disk ini hanya untuk pengujian. Simpan kunci dan arsip dari latihan secara privat, lalu bersihkan folder latihan setelah selesai.

```powershell
$lab = Join-Path $env:TEMP ("scope-5i-" + [guid]::NewGuid())
$env:SCOPE_BACKUP_DIR = Join-Path $lab "archives"
$vault = Join-Path $lab "keys"
$live = Join-Path $lab "live"
New-Item -ItemType Directory -Path $lab, $vault, $live, $env:SCOPE_BACKUP_DIR | Out-Null
$env:SCOPE_DATABASE = Join-Path $live "scope.sqlite3"
$env:SCOPE_BACKUP_KEY_FILE = Join-Path $vault "daily.key"
.\.venv\Scripts\alembic.exe upgrade head
.\.venv\Scripts\alembic.exe current
.\.venv\Scripts\python.exe -m app.backup keygen --output $env:SCOPE_BACKUP_KEY_FILE
.\.venv\Scripts\python.exe -m app.backup create
$archive = Get-ChildItem -LiteralPath $env:SCOPE_BACKUP_DIR -Filter "*.scopebak" | Select-Object -First 1
$isolated = Join-Path $lab "isolated"
.\.venv\Scripts\python.exe -m app.backup restore --archive $archive.FullName --key-file $env:SCOPE_BACKUP_KEY_FILE --into $isolated
```

### Siklus harian dan kegagalan

- Saat backend menyala, penjadwal memeriksa tanggal UTC dan mencoba lagi setiap lima menit bila gagal. Tanggal baru menghasilkan satu arsip. Dua proses yang berjalan bersamaan tidak menimpa arsip yang sudah ada. Restart maupun `create` pada hari yang sama memverifikasi arsip hari itu. Perubahan setelah snapshot masuk ke backup berikutnya. Jika perlu salinan baru sebelum migrasi pada hari yang sama, gunakan direktori arsip baru yang terpisah.
- Tujuh arsip harian terverifikasi terakhir dipertahankan secara default. Rotasi berjalan sesudah arsip baru lolos autentikasi. Arsip lama yang rusak atau tidak cocok dengan kunci dibiarkan untuk pemeriksaan. File hari ini yang rusak perlu ditinjau operator. Gunakan tujuan baru yang aman untuk mencoba kembali tanpa menimpa file tersebut.
- Pantau log sukses atau gagal dan usia arsip terakhir secara independen. Periksa ruang, izin, mount, kunci, versi skema serta integritas database bila gagal. Jangan unggah file database, kunci, token, isi transaksi, atau arsip ke GitHub, log, tiket atau artefak CI.

### Sebelum pemulihan nyata

Gunakan folder tujuan baru dengan induk privat. CLI memeriksa autentikasi, integritas SQLite, foreign key, versi skema dan kesesuaian kas dengan total kepemilikan. Folder yang sudah ada ditolak. File hasil pemulihan berupa database **tanpa enkripsi arsip** di `scope.sqlite3`. Lindungi dengan akses terbatas dan enkripsi volume.

Pisahkan instance pemulihan dari klien dan layanan produksi. Nonaktifkan penjadwal backup produksi pada instance uji. Sebelum menghubungkan aplikasi, cek versi skema dengan rilis yang sesuai. Bandingkan saldo per anggota, utang, pembayaran, revisi, izin dan audit dengan catatan pada waktu snapshot. Tinjau sesi, pencabutan akses, penghapusan akun dan perubahan lain yang terjadi setelah snapshot. Pulihkan keputusan akses terbaru sebelum mengizinkan koneksi. Simpan salinan keadaan terkini dan rencana pembatalan sebelum pergantian. CLI tidak mengganti database aktif atau menjalankan migrasi otomatis.
