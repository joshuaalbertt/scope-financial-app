# Scope: Product Requirements Document (PRD)

**Tanggal:** 26 Desember 2026\
**Nama produk:** Scope - Financial Management App\
**Status:** PRD pengembangan aplikasi Android dan iOS.\
**Repository:** `scope-financial-app`

# 1. Ringkasan produk

Scope adalah aplikasi pengelolaan keuangan pribadi dan bersama yang dibangun sebagai produk mandiri, dengan pengalaman mobile untuk Android dan iOS. Pengguna dapat mencatat uang masuk dan keluar, mengelola anggaran, menentukan target tabungan, serta memahami posisi keuangan dan kontribusi setiap anggota dalam satu ruang kerja. Scope dibangun dengan fondasi yang terstruktur dan teruji.

**Visi:** membantu setiap orang mengetahui ke mana uangnya pergi, apa yang sudah direncanakan, dan berapa dana yang masih tersedia, tanpa harus membuka dan mengedit spreadsheet.

Produk bersifat open source dengan lisensi MIT: kode dapat diperiksa, dikembangkan, dan di-host sendiri sesuai ketentuan lisensi. Versi ini akan siap di-deploy ke layanan hosting untuk penggunaan pribadi. Pengembang juga dapat mengadaptasinya untuk penggunaan umum. Data keuangan setiap pengguna tidak menjadi bagian dari kode publik.

# 2. Masalah yang ingin diselesaikan

- Pencatatan transaksi di spreadsheet membutuhkan terlalu banyak langkah, terutama saat uang keluar dalam aktivitas sehari-hari.

- Mengelola dana bersama memerlukan perhitungan kepemilikan dan pembagian transaksi yang konsisten; rumus manual mudah salah atau rusak.

- Anggaran, saldo, target tabungan, dan laporan sering tersebar sehingga sulit memantau kondisi keuangan dalam satu tampilan.

- Keuangan pribadi dan kelompok perlu dipisahkan, sementara anggota kelompok tetap perlu melihat informasi yang sama dan terbaru.

# 3. Tujuan, pengguna, dan batas cakupan

**Pengguna utama:** individu yang mengelola keuangan pribadi; pasangan, keluarga, teman, dan kelompok kecil yang mengelola dana bersama. Rilis pertama digunakan oleh pemilik dan orang yang diundang; pihak lain dapat melakukan hosting dan mengembangkan fitur sendiri.

**Tujuan rilis awal:** mendukung pencatatan transaksi harian, saldo otomatis, anggaran, target tabungan, alokasi dana, laporan bulanan/tahunan, kolaborasi multiuser, serta pencatatan utang dan pelunasan antaranggota dengan reminder. Integrasi model AI termasuk dalam cakupan aplikasi untuk membantu mencari data keuangan dan menjalankan permintaan terkait tujuan tabungan, misalnya membuat dompet tabungan ketika pengguna ingin menabung untuk membeli MacBook. AI dikerjakan pada tahap terakhir pengembangan; fine-tuning belum menjadi keputusan atau prasyarat. Platform yang ditargetkan hanya Android dan iOS, dengan sinkronisasi online antarkedua platform. Sasaran akhirnya adalah aplikasi siap digunakan dengan akun dan penyimpanan data nyata, bukan sekadar mockup atau prototipe.

**Di luar cakupan rilis awal:** aplikasi web; integrasi bank dan e-wallet otomatis, transfer uang sungguhan, pembayaran tagihan, investasi, pengelolaan pinjaman, rekomendasi investasi, dan OCR struk. Tidak akan ada versi aplikasi Windows atau macOS dari proyek ini; pihak lain dapat mengembangkannya sendiri dari kode sumber. Dukungan banyak mata uang dalam satu workspace dapat dinilai setelah kebutuhan terverifikasi. Tidak ada komitmen rilis web pada tahap ini.

# 4. Struktur produk dan navigasi

## Home

Ringkasan saldo total dan kontribusi masing-masing anggota, pemasukan, pengeluaran, arus kas bersih, anggaran tersisa, target terdekat, grafik perkembangan saldo, serta kategori pengeluaran terbesar. Pemilihan periode dan workspace harus mudah ditemukan.

## Transactions

Daftar transaksi dengan pencarian, filter, dan tombol tambah yang selalu mudah dijangkau. Alur utama: pilih masuk/keluar → nominal → kategori → pemilik atau pembagian → simpan. Tanggal default hari ini; keterangan bisa ditambahkan. Subtab Utang menampilkan utang antaranggota, status belum lunas, pencatatan pelunasan, dan reminder.

## Agents

Agents menempati tab tengah navigasi bawah. Akses chatbot AI melalui tab ini agar pengguna dapat mencari dan memahami data keuangan dalam workspace yang dipilih. Pengguna juga dapat meminta pembuatan dompet tabungan, misalnya untuk membeli MacBook; chatbot meminta detail yang diperlukan dan menampilkan hasilnya di Goals. Akses data mengikuti hak akses workspace, dan pengguna meninjau serta mengonfirmasi detail sebelum dompet dibuat. Jika AI belum diaktifkan, pengguna dapat melakukan setup API key tanpa kehilangan akses ke menu keuangan manual.

## Planning

Planning mengelompokkan dua fitur perencanaan keuangan dalam satu tab, dengan subtab Goals dan Budget.

### Goals

Daftar target tabungan, target nominal, dana yang dialokasikan, pemilik target, persentase tercapai, dan saldo yang belum dialokasikan.

### Budget

Batas anggaran per kategori dan periode, pengeluaran aktual, sisa anggaran, persentase penggunaan, serta peringatan visual ketika anggaran terlampaui.

## Reports

Ringkasan bulanan, tahunan, per anggota dan kategori; grafik saldo serta arus kas; filter dan ekspor. Pengguna dapat mencocokkan saldo yang dicatat dengan saldo rekening nyata.

## Settings & Workspace

Akun pengguna, ruang pribadi dan ruang bersama, anggota, hak akses, kategori, mata uang, periode laporan, ekspor data, serta pengaturan privasi.

# 5. Functional requirements

**FR-01 • Akun dan sinkronisasi (P0).** Pengguna dapat mendaftar, login, keluar, dan kembali mengakses data akun dari perangkat lain. Penyimpanan gagal harus ditampilkan dengan jelas; transaksi tidak boleh terlihat sudah tersimpan sebelum server mengonfirmasi keberhasilan.

**FR-02 • Workspace (P0).** Setiap akun dapat memiliki satu atau beberapa workspace pribadi maupun bersama. Anggota hanya melihat workspace yang mereka miliki atau ikuti. Owner dapat mengundang anggota, mengatur peran, mencabut akses, dan memindahkan kepemilikan. Pengguna dapat berpindah workspace tanpa mencampur data.

**FR-03 • Transaksi (P0).** Tambah, lihat, edit dan batalkan transaksi dengan tanggal, jenis (pemasukan/pengeluaran), nominal positif, kategori, keterangan, dan pihak terkait. Validasi nominal dan kategori di aplikasi serta server. Satu transaksi hanya boleh tercatat satu kali, termasuk saat permintaan dikirim ulang. Hanya pembuat transaksi yang memiliki hak edit yang dapat mengedit atau membatalkan transaksi tersebut, termasuk jika anggota lain berperan sebagai Owner. Catat pembuat dan riwayat perubahan untuk audit; backend harus menolak permintaan perubahan terhadap transaksi milik pengguna lain.

**FR-04 • Pembagian transaksi (P0).** Pilih satu anggota atau beberapa anggota. Dukung pembagian sama rata, persentase, dan nominal spesifik. Untuk pembagian yang menghasilkan desimal berulang, sistem menghitung bagian hingga dua angka di belakang koma dan otomatis menyesuaikan selisih menggunakan urutan sisa pecahan terbesar, dengan urutan anggota yang stabil jika sisa sama, agar totalnya tepat sama dengan nominal transaksi. Backend memvalidasi jumlah bagian, dan pembagian final ditampilkan kepada pengguna. Pembagian 50/50 menjadi salah satu pilihan, bukan aturan permanen. Workspace pribadi selalu dibebankan ke pemiliknya. Untuk pengeluaran yang dibayar dari uang pribadi, dukung pencatatan bagian sebagai utang antaranggota selain model dana bersama.

**FR-12 • Utang, pelunasan, dan reminder (P0).** Ketika seorang anggota membayar pengeluaran bersama dari uang pribadinya, Scope dapat mencatat bagian anggota lain sebagai utang kepadanya. Scope mencatat pengeluaran dan utang secara terpisah dari kas bersama. Pelunasan dari uang pribadi bukan pengeluaran baru dan tidak mengurangi saldo rekening bersama; laporan membedakan pengeluaran bersama dari uang pribadi dan arus kas rekening bersama. Pembayaran dilakukan di luar Scope. Pihak yang berutang mencatat pembayaran penuh atau sebagian; pemberi utang mengonfirmasi setiap pembayaran. Sisa utang berkurang setelah konfirmasi dan utang dinyatakan lunas setelah seluruhnya terkonfirmasi. Anggota dapat mengirim reminder manual; reminder otomatis dapat mengikuti tanggal jatuh tempo atau jadwal pilihan pengguna. Mekanisme dan kanal reminder ditentukan pada tahap desain.

**FR-05 • Saldo dan rekonsiliasi (P0).** Saldo total serta saldo kepemilikan anggota dihitung dari saldo awal dan transaksi valid. Pengguna dapat memasukkan saldo rekening yang teramati untuk melihat selisih; koreksi dibuat sebagai transaksi yang dapat diaudit, bukan menimpa saldo tanpa riwayat.

**FR-06 • Target tabungan (P0).** Buat target pribadi atau bersama, tentukan nominal dan dana yang dialokasikan, serta tampilkan progress dan dana bebas. Alokasi dapat dipindah atau dilepas tanpa mengubah saldo kas. Sistem memberi peringatan jika alokasi melebihi saldo yang tersedia. Melalui Agents, pengguna dapat mencari dan memahami data serta meminta AI menjalankan fungsi di seluruh aplikasi, termasuk mengelola transaksi, pembagian, saldo, target tabungan, anggaran, laporan, workspace, dan pengaturan sesuai fitur yang tersedia. Contohnya, AI dapat membuat dompet tabungan dan menampilkan hasilnya di Goals. AI meminta detail yang diperlukan; pengguna meninjau dan mengonfirmasi detail sebelum dompet dibuat. Akses dan tindakan mengikuti hak akses pengguna dan workspace, serta aturan dan validasi tiap fitur.

**FR-07 • Anggaran (P0).** Tentukan anggaran bulanan per kategori. Bandingkan dengan pengeluaran nyata dan tampilkan sisa, persentase, serta status melampaui anggaran. Perhitungan dapat difilter berdasarkan anggota maupun workspace.

**FR-08 • Laporan (P0).** Dashboard bulanan dan tahunan menampilkan pemasukan, pengeluaran, arus bersih, saldo akhir, tren, kategori dominan, dan rincian anggota. Pengguna dapat membuka transaksi yang membentuk angka tersebut. Angka pada dashboard, laporan, dan daftar transaksi harus konsisten untuk filter yang sama.

**FR-09 • Pengaturan & data portability (P0).** Kelola kategori, nama workspace, preferensi periode, dan mata uang dasar. Ekspor transaksi, anggaran, target, pembagian dan pengaturan ke format yang dapat dibaca (CSV/JSON; laporan ringkas CSV). Pengguna mulai dengan workspace baru dan mengisi saldo awal sendiri. Tidak ada impor otomatis, sinkronisasi, atau integrasi ke Google Sheets dalam versi pertama.

**FR-10 • Kenyamanan lanjutan (P1).** Transaksi berulang, pengingat tujuan atau anggaran, lampiran bukti, impor file opsional, dan mode offline dengan antrean sinkronisasi. Masuk backlog setelah fitur inti stabil. Reminder utang termasuk fitur inti dan diatur pada kebutuhan utang antaranggota.

**FR-11 • Agents dan integrasi AI (P0).** Pengguna dapat mengajukan pertanyaan dalam bahasa alami untuk mencari dan memahami data keuangan pada workspace yang dapat diakses, termasuk transaksi, saldo, anggaran, target tabungan, dan laporan. Agents dapat menjalankan permintaan pengguna melalui fungsi aplikasi yang tersedia, termasuk transaksi, pembagian, saldo, target tabungan, anggaran, laporan, workspace, dan pengaturan, sesuai hak akses serta validasi setiap fitur. Jika detail yang diperlukan belum lengkap, AI memintanya kepada pengguna. Sebelum membuat dompet tabungan, tampilkan detail untuk ditinjau dan dikonfirmasi pengguna; setelah berhasil, tampilkan dompet tersebut di Goals. Misalnya, permintaan menabung untuk membeli MacBook dapat menghasilkan dompet tabungan setelah detail dilengkapi dan dikonfirmasi. Tampilkan hasil tindakan atau pesan kegagalan dengan jelas; jangan menyatakan tindakan berhasil sebelum aplikasi mengonfirmasinya. Setiap tindakan AI yang mengubah data harus ditinjau dan dikonfirmasi pengguna sebelum dijalankan. Integrasi AI dikerjakan pada tahap terakhir; kebutuhan fine-tuning ditentukan setelah evaluasi teknis. Agents bersifat opsional: setiap pengguna dapat memasukkan API key miliknya sendiri untuk penyedia model yang didukung. Tanpa API key, saat AI dinonaktifkan, atau ketika layanan AI tidak tersedia, semua fitur inti non-AI tetap dapat digunakan. API key disimpan secara aman, tidak ditampilkan kepada pengguna lain, dan tidak dicatat di log atau dimasukkan ke kode publik.

# 6. Aturan perhitungan utama

Versi pertama menggunakan model saldo kepemilikan seperti spreadsheet awal: satu workspace bersama merepresentasikan satu rekening nyata yang digunakan bersama, dengan saldo kepemilikan yang diatribusikan kepada setiap anggota. Target tabungan merupakan alokasi virtual di rekening yang sama, bukan pemindahan uang ke rekening lain. Jika anggota membayar dari uang pribadi, Scope mencatat pengeluaran dan bagian anggota lain sebagai utang. Saldo kas bersama dan saldo kepemilikan setiap anggota tetap sama saat pengeluaran dicatat maupun saat utang dilunasi dari uang pribadi.

**Saldo total** = saldo awal + pemasukan ke kas workspace − pengeluaran dari kas workspace.

**Saldo anggota** = saldo awal yang dimiliki anggota + bagian pemasukan ke kas bersama − bagian pengeluaran dari kas bersama. Jumlah saldo anggota harus selalu sama dengan saldo total. Jika saldo anggota negatif, tampilkan keadaan tersebut sebagai informasi, jangan diam-diam mengubah pembagian.

**Dana belum dialokasikan** = saldo total − total dana dialokasikan ke target. Alokasi target bukan pengeluaran; jangan dikurangkan dua kali. Progress target = alokasi ÷ nominal target × 100%, tanpa membagi jika target nol.

**Pemakaian anggaran** = pengeluaran kategori dalam periode ÷ batas anggaran. Tampilkan sisa setelah pengeluaran dan kondisi jika batas nol atau tidak ditetapkan.

Contoh dummy: saldo A Rp300.000, B Rp200.000. Pengeluaran Rp80.000 dibagi 50/50, sehingga saldo A Rp260.000, B Rp160.000, total Rp420.000. Jika Rp100.000 dialokasikan ke target, saldo total tetap Rp420.000 dan dana belum dialokasikan menjadi Rp320.000. Jika Rp100.000 dibagi rata kepada tiga anggota, Scope menetapkan bagian Rp33.333,34, Rp33.333,33 dan Rp33.333,33. Selisih Rp0,01 ditambahkan otomatis ke bagian satu anggota sehingga totalnya tepat Rp100.000.

# 7. Data, hak akses, dan keamanan

**Entitas inti:** User, Workspace, Membership, Invitation, Category, Transaction, TransactionAllocation, Budget, SavingGoal, GoalAllocation, Reconciliation, Debt, DebtPayment, DebtReminder, dan AuditEvent. Setiap data keuangan memiliki ID workspace; akses diperiksa di server berdasarkan keanggotaan.

- Owner mengelola anggota, pengaturan, ekspor, dan pemindahan kepemilikan; anggota yang diberi hak edit dapat menambah transaksi, tetapi hanya mengedit atau membatalkan transaksi yang dibuatnya sendiri; Owner juga tunduk pada aturan kepemilikan transaksi ini. Viewer dapat membaca jika diberi akses. Untuk bergabung ke team, pengguna memasukkan kode undangan yang terdiri dari tepat 6 digit angka. Undangan harus terbatas tujuan, masa berlaku, dan dapat dicabut.

- Workspace pribadi tetap privat. Anggota workspace bersama dapat melihat data bersama dan saldo kepemilikan di dalamnya; mereka tidak dapat melihat workspace pribadi orang lain.

- Hanya akses minimum yang diperlukan, autentikasi aman, koneksi terenkripsi, pengujian akses lintas workspace, audit perubahan transaksi, backup dan pemulihan yang diuji. Pencabutan akses berlaku di server dan pada sinkronisasi selanjutnya.

- Nominal dicatat persis sesuai input pengguna yang valid hingga dua angka di belakang koma; input dengan ketelitian lebih tinggi ditolak dengan pesan yang jelas, bukan dibulatkan diam-diam. Perhitungan dan penyimpanan nominal menggunakan desimal eksak atau satuan integer berskala, bukan floating point biner. Aturan dua angka di belakang koma berlaku pula untuk hasil pembagian yang menghasilkan desimal berulang. Tanggal transaksi dan zona waktu laporan ditetapkan jelas; perpindahan periode tidak boleh mengubah histori.

- Data asli, email, kredensial, token, nomor rekening, dan spreadsheet sumber tidak boleh masuk repo publik maupun data pengujian. Gunakan akun dan transaksi demo sintetis. Dokumentasikan setup mandiri dan sediakan cara menghapus akun atau mengekspor data.

# 8. UX dan arsitektur yang diusulkan

**Prinsip desain:** clean, mobile-first, mudah dijangkau satu tangan, teks terbaca, kontras baik, dan hasil angka bisa ditelusuri. Antarmuka dirancang khusus untuk layar ponsel Android dan iOS, dengan perhatian pada ukuran layar, safe area, keyboard, navigasi sistem, dan aksesibilitas. Navigasi bawah terdiri dari lima tab berurutan: Home, Transactions, Agents, Planning, dan Reports. Agents berada di tengah; Planning memuat Goals dan Budget, sedangkan Utang berada di Transactions. Workspace switcher dan pengaturan melalui profil selalu tersedia.

**Arah visual:** Mengacu pada referensi UI keuangan yang diberikan: tampilan mobile yang sederhana dengan hierarki saldo yang jelas, kartu bersudut membulat untuk mengelompokkan informasi, jarak yang lega, ikon sederhana, daftar transaksi yang mudah dipindai, serta navigasi bawah yang ringkas dengan menu aktif terlihat jelas. Susun aksi utama agar mudah dijangkau dan sesuaikan isi kartu dengan fitur Scope. Warna, aksen, tipografi, serta versi light/dark akan ditentukan sesuai brand guidelines pada tahap desain visual. Warna status selalu disertai label atau ikon, dengan kontras dan ukuran teks yang mudah dibaca. Desain tetap orisinal dan tidak menyalin aset atau logo dari referensi.

**Arsitektur yang diusulkan:** Flutter sebagai satu basis kode antarmuka untuk Android dan iOS; backend API berbasis Python yang digunakan bersama oleh Android dan iOS, serta database SQLite sebagai sumber data utama, dengan autentikasi dan pembatasan akses per workspace. Backend harus dapat di-host sendiri menggunakan komponen yang terdokumentasi. Pisahkan logika keuangan, penyimpanan data, API, dan UI agar dapat diuji secara independen. Aplikasi tidak terhubung ke Google Sheets: tidak membaca, menulis, menyinkronkan, atau bergantung pada spreadsheet. Database, autentikasi, API, hosting, dan penyimpanan aplikasi berdiri sendiri. Pilihan framework backend Python serta hosting final ditetapkan setelah review teknis.

**Publikasi:** kode sumber Scope dikelola di repository publik `scope-financial-app` dengan lisensi MIT. README, panduan setup, migrasi database, pengujian, dan aturan kontribusi ditulis dalam bahasa Inggris. Pastikan kode dan riwayat commit bebas dari data pribadi serta kredensial sebelum dipublikasikan. Pengujian dan deployment data nyata tetap privat. Build serta signing Android dan iOS diverifikasi secara terpisah; distribusi publik melalui Google Play atau App Store ditentukan setelah pengujian dan kesiapan rilis.

# 9. Acceptance criteria dan metrik evaluasi

**Kriteria siap digunakan (release gate):**

- Seorang pengguna berhasil membuat workspace pribadi dan mencatat transaksi masuk/keluar dari HP.

- Tiga akun demo membuat/mengikuti workspace bersama; transaksi dengan pembagian sama rata, persentase, dan nominal menghasilkan total yang tepat. Untuk Rp100.000 dibagi rata kepada tiga anggota, verifikasi dua bagian Rp33.333,33 dan satu bagian Rp33.333,34. Jumlahnya harus tepat Rp100.000.

- Perangkat Android dan iOS dapat mengakses akun yang sama dan menampilkan data yang sama setelah sinkronisasi; pengiriman ulang atau konflik tidak membuat transaksi duplikat atau diam-diam menghapus perubahan.

- Pengguna yang bukan anggota (termasuk mantan anggota) ditolak saat mencoba mengakses data workspace, termasuk melalui API langsung. Anggota, termasuk Owner, tidak dapat mengedit atau membatalkan transaksi yang dibuat anggota lain; uji pembatasan ini juga melalui API langsung.

- Budget, Goals, Dashboard, dan Reports konsisten pada data uji; ekspor tidak kehilangan nilai, dan transaksi lama dapat ditelusuri. Jika A membayar Rp100.000 dari uang pribadi untuk A dan B dengan pembagian 50/50, catat pengeluaran Rp100.000 dan utang B kepada A sebesar Rp50.000. Saldo kas bersama harus tetap sama setelah pencatatan dan pelunasan dari uang pribadi, dan pelunasan tidak dihitung sebagai pengeluaran baru. Uji utang, cicilan, konfirmasi setiap pembayaran, sisa utang, serta reminder manual dan otomatis. Uji fitur inti tanpa API key, saat layanan AI gagal, dan penggunaan Agents dengan API key sendiri; tindakan AI harus mengikuti hak akses serta memerlukan konfirmasi sebelum mengubah data.

- Alur inti berfungsi pada perangkat fisik Android dan iOS sebelum masing-masing dinyatakan siap rilis. Uji ukuran layar ponsel, keyboard, safe area, aksesibilitas, dan kondisi jaringan gagal atau terputus. Aplikasi harus memiliki deployment online yang berfungsi dengan akun nyata, penyimpanan persisten, pemulihan data yang diuji, serta build instalasi dan jalur distribusi terverifikasi untuk kedua platform.

**KPI awal yang diusulkan untuk pilot (bukan hasil yang sudah dicapai):** minimal 90% tugas pencatatan berhasil tanpa bantuan; median waktu tambah transaksi sederhana ≤15 detik setelah pengguna familiar; ≥80% peserta dapat menemukan saldo dan sisa anggaran tanpa bantuan; 100% kasus uji aturan akuntansi inti lulus; nol kebocoran akses lintas workspace pada pengujian keamanan. Catat juga penggunaan ulang setelah tujuh hari dan alasan pengguna berhenti.

# 10. Tahapan pengembangan dan keputusan terbuka

1. Review dan setujui PRD (Android dan iOS), model dana bersama, serta struktur repository berlisensi MIT.

2. Buat user flow, wireframe, desain sistem mobile, dan prototype interaktif untuk Android dan iOS dengan data dummy. Tetapkan arsitektur, kontrak API, dan strategi pengujian sebelum implementasi.

3. Bangun autentikasi, workspace, database, transaksi dan mesin perhitungan; uji otomatis terlebih dahulu.

4. Implementasikan antarmuka utama, anggaran, target, laporan ekspor, serta utang, pelunasan dan reminder.

5. Implementasikan integrasi AI setelah fitur aplikasi lainnya; lakukan pengujian keamanan, pengujian pada Android dan iOS serta sinkronisasi lintas platform, pilot terbatas dengan data dummy, perbaikan, lalu deploy backend dan aplikasi yang benar-benar berfungsi. Setelah lulus kriteria siap digunakan, persiapkan distribusi build masing-masing platform.

**Keputusan yang belum dikunci:** framework backend Python dan penyedia hosting; versi minimum Android dan iOS; urutan rilis dan jalur distribusi kedua platform; mekanisme dan kanal reminder; dan mekanisme onboarding untuk pengisian saldo baru. Jangan menyalin data keuangan lama atau mempublikasikan data sensitif sebelum akses, backup, lisensi, dan keamanan diperiksa. SQLite sebagai database utama sudah diusulkan; fine-tuning AI belum diputuskan.
