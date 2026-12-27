# Dokumentasi Sistem Pembiayaan BMT M3

**Panduan teknis, operasional, dan pemecahan masalah**  
**Paket lengkap (sudah memuat semua pembaruan sampai Update 10)**  
**Desember 2026**

---

## 1. Ringkasan

Sistem ini adalah aplikasi web untuk mengelola pembiayaan di BMT M3: pengajuan, verifikasi, disposisi, penilaian, persetujuan berlapis, memo usulan, sampai ekspor data. Aplikasi berjalan di satu laptop yang menjadi server, dan diakses staf lewat browser di jaringan WiFi yang sama.

| Komponen | Pilihan saat ini | Rencana |
|----------|------------------|---------|
| Bahasa dan framework | Python 3.14, Django 5.2 | Sama |
| Database | SQLite (file `db.sqlite3`) | PostgreSQL di cloud |
| Server | `runserver` di laptop macOS | Docker dan server cloud |
| Konfigurasi | File `.env` | Sama |
| Sumber pengajuan | Google Form lewat Google Sheet | Sama, bisa akun layanan Google |

**Status verifikasi.** Paket lengkap diuji dipasang dari nol di lingkungan pengembang: migrasi, data awal, 52 tes otomatis, dan pemuatan semua halaman utama berhasil. Pemakaian di Mac pemilik dan lewat WiFi kantor untuk paket 3 sampai Update 10 belum diuji langsung. Gunakan bagian Pemecahan masalah bila ada galat.

**Yang sudah ada:**
1. Login, peran, dan hak akses per peran.
2. Impor dan sinkron Google Sheet (manual dan otomatis tiap 30 menit), impor file CSV.
3. Pembacaan angka rupiah dari format apa pun, tampil sebagai Rp 2.000.000.
4. Alur persetujuan berbasis tahap yang bisa diatur Admin, termasuk disposisi Ketua.
5. Mesin form: MRBH04 (ceklist verifikasi), MRBH05b (scoring 5C dengan kesimpulan otomatis), MRBH08 (ceklist syariah dan usulan AO), dengan **Editor form** khusus Admin.
6. Analisa kelayakan angsuran: CR (Cash Ratio), DR (Disposable Ratio), dan RF untuk skor MRBH05b.
7. Memo usulan yang bisa dicetak atau disimpan PDF, lengkap dengan lampiran form.
8. Formulir pendukung dari Google Form (MRBH02A kafil, MRBH02B agunan barang, MRBH03 pemilik agunan) yang ditautkan ke permohonan.
9. Beranda dengan counter, daftar yang bisa diurutkan, ekspor CSV dan Excel.
10. Pengaturan tampilan: logo, warna, foto akun.
11. Riwayat tiap tahap dan log audit.
12. **Studio Memo:** konfigurasi baris data memo dan kolom tanda tangan dengan unggah gambar TTD per penanda tangan.

**Belum ada:** akad, SPB, BAST, realisasi, jadwal angsuran, kolektibilitas Kol 1 sampai 4, unduh lampiran Drive ke penyimpanan sendiri, Docker, dan backup otomatis.

---

## 2. Struktur proyek

```text
bmtm3/
├── config/        settings.py, urls.py, wsgi.py
├── core/          pengguna, peran, tampilan, audit, beranda, pengaturan
├── members/       data anggota
├── financing/     permohonan, alur, form, editor form, analisa, memo, ekspor
├── intake/        impor dan sinkron Google Sheet, formulir pendukung
├── templates/     halaman HTML
├── static/css/    tampilan (app.css)
├── tests/         tes otomatis
├── docs/          catatan alur
├── media/         logo, foto, tanda tangan (dibuat otomatis)
├── venv/          lingkungan Python (dibuat saat pasang)
├── db.sqlite3     database (dibuat saat migrate)
├── .env           pengaturan rahasia dan lokal
├── jalankan.sh    menyalakan server setiap hari
└── manage.py

| Aplikasi  | Tanggung jawab                                                                                     | File kunci                                                                                                   |   |   |
|-----------|----------------------------------------------------------------------------------------------------|--------------------------------------------------------------------------------------------------------------|---|---|
| core      | User, Profile (peran), AppSetting (logo, warna), AuditLog, beranda, halaman Pengaturan             | models.py, theme.py, roles.py, admin.py                                                                      |   |   |
| members   | Data anggota, dicocokkan lewat nomor anggota lalu NIK                                              | models.py                                                                                                    |   |   |
| financing | Jenis pembiayaan, tahap alur, permohonan, riwayat, form dan editornya, analisa rasio, memo, ekspor | workflow.py, formengine.py, formeditor.py, memodata.py, memostudio.py, analysis.py, defaults.py, exporter.py |   |   |
| intake    | Baca Google Sheet dan CSV, sinkron otomatis, formulir pendukung                                    | sheet.py, external.py, moneyparse.py, autosync.py                                                            |   |   |
|           |                                                                                                    |                                                                                                              |   |   |

Alamat halaman:
/ Beranda
/masuk/ Login
/pengaturan/ Pengaturan akun dan tampilan
/pembiayaan/ Daftar permohonan
/pembiayaan/baru/ Input permohonan
/pembiayaan/<id>/ Detail permohonan
/pembiayaan/<id>/ubah/ Ubah data permohonan
/pembiayaan/<id>/memo/ Cetak Memo Usulan Pembiayaan
/pembiayaan/memo-studio/ Studio Memo (khusus Admin)
/pembiayaan/ekspor/ Ekspor CSV/Excel
/pembiayaan/alur/ Alur proses (khusus Admin)
/pembiayaan/form-editor/ Editor form (khusus Admin)
/anggota/ Data anggota
/impor/ Impor dan sinkron
/admin/ Panel admin Django

3. Pasang dari awal

Bagian ini untuk komputer yang belum punya aplikasinya. Seluruh aplikasi ada dalam satu berkas, bmtm3_lengkap.zip, termasuk folder config, berkas migrasi, .env.example, requirements.txt, dan jalankan.sh. Tidak ada lagi paket pembaruan yang dipasang berurutan.

3.1 Prasyarat (macOS)

Python 3 dari Homebrew (/opt/homebrew/bin/python3), bukan Python bawaan sistem.
Visual Studio Code dan aplikasi Terminal.
Koneksi internet untuk instalasi paket dan sinkron Google Sheet.

3.2 Langkah pasang

cd ~/Documents
unzip ~/Downloads/bmtm3_lengkap.zip
cd bmtm3
/opt/homebrew/bin/python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python manage.py migrate
python manage.py seed_initial
python manage.py createsuperuser
python manage.py test tests

Sebelum menjalankan server, buka .env (lihat bagian 4) dan isi DJANGO_SECRET_KEY dengan teks acak panjang serta GOOGLE_SHEET_URL. Hasil test yang benar berakhir dengan OK.

| Perintah        | Fungsi                                                                                                                                                                    |   |   |   |
|-----------------|---------------------------------------------------------------------------------------------------------------------------------------------------------------------------|---|---|---|
| migrate         | Membuat tabel database. Berkas migrasi sudah disertakan, jadi makemigrations tidak perlu dijalankan pada pasang baru.                                                     |   |   |   |
| seed_initial    | Membuat jenis Murabahah, alur bawaan, form MRBH04, MRBH05b, MRBH08, sumber formulir pendukung, batas CR/DR, baris data memo, dan kolom tanda tangan bawaan. Aman diulang. |   |   |   |
| createsuperuser | Membuat akun Administrator pertama.                                                                                                                                       |   |   |   |

3.3 Isi config/settings.py

Sudah disertakan dan tidak perlu diedit untuk pemakaian biasa. Isi pentingnya, bila suatu saat perlu diperiksa:
INSTALLED_APPS memuat django.contrib.humanize, core, members, financing, intake.
MIDDLEWARE memuat core.middleware.RequestIdMiddleware di akhir daftar.
TEMPLATES: DIRS berisi BASE_DIR / "templates" dan context processor core.context.nav.
AUTH_USER_MODEL = "core.User" (jangan diubah setelah database dibuat).
STATICFILES_DIRS, LOGIN_URL, LOGIN_REDIRECT_URL, LOGOUT_REDIRECT_URL, USE_THOUSAND_SEPARATOR = True, GOOGLE_SHEET_CSV_URL, dan konfigurasi LOGGING.
config/urls.py memuat: admin/, "" (core.urls), anggota/ (members.urls), pembiayaan/ (financing.urls), impor/ (intake.urls).

3.4 Memperbarui instalasi yang sudah berisi data

Jangan menimpakan paket lengkap ke folder lama yang sudah berisi data: berkas migrasinya akan bentrok dengan database yang berjalan. Pembaruan dipasang lewat patch kecil, selalu dengan cadangan dulu:
cp -R ~/Documents/bmtm3 ~/Documents/bmtm3_backup      # cadangan dulu
cd ~/Downloads && unzip -o NAMA_PATCH.zip
rsync -av NAMA_FOLDER/ ~/Documents/bmtm3/ --exclude README_PATCH.md
cd ~/Documents/bmtm3 && source venv/bin/activate
python manage.py makemigrations     # hanya bila patch mengubah model
python manage.py migrate
python manage.py seed_initial
python manage.py test tests

rsync tidak menghapus venv, db.sqlite3, .env, dan folder migrations. Setelah itu matikan server (Ctrl+C) lalu nyalakan lagi. Setiap patch menyertakan README_PATCH.md yang menyebut langkah mana yang diperlukan.
3.5 Memindahkan data lama ke instalasi baru

Salin db.sqlite3 dan folder media/ dari folder lama ke folder baru, lalu jalankan python manage.py migrate. Cara ini hanya aman bila skema database lama sama dengan paket baru, jadi cadangkan dulu kedua berkas. Bila ragu, gunakan jalur patch pada 3.4.


4. Konfigurasi .env

DJANGO_SECRET_KEY=teks-acak-panjang
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost,*
DB_ENGINE=sqlite
DB_NAME=db.sqlite3
GOOGLE_SHEET_URL="https://docs.google.com/spreadsheets/d/ID-SHEET/edit?gid=ID-TAB"
AUTOSYNC_MINUTES=30

| Variabel                           | Fungsi                                                                                       | File kunci                                                                                                   |   |   |
|------------------------------------|----------------------------------------------------------------------------------------------|--------------------------------------------------------------------------------------------------------------|---|---|
| DJANGO_DEBUG                       | Harus True saat memakai runserver agar tampilan (CSS) termuat                                | models.py, theme.py, roles.py, admin.py                                                                      |   |   |
| DJANGO_ALLOWED_HOSTS               | Alamat yang boleh mengakses. Tanda * mengizinkan semua (cukup untuk jaringan kantor)         | models.py                                                                                                    |   |   |
| GOOGLE_SHEET_URL                   | Tautan Google Sheet biasa dari browser. GOOGLE_SHEET_CSV_URL juga diterima                   | workflow.py, formengine.py, formeditor.py, memodata.py, memostudio.py, analysis.py, defaults.py, exporter.py |   |   |
| AUTOSYNC_MINUTES                   | Interval sinkron otomatis. 0 untuk mematikan                                                 | sheet.py, external.py, moneyparse.py, autosync.py                                                            |   |   |
| GOOGLE_SERVICE_ACCOUNT_FILE        | Opsional. Jalur berkas JSON akun layanan agar Sheet tetap privat (butuh pip install gspread) |                                                                                                              |   |   |
| DB_ENGINE, DB_HOST, dan seterusnya | postgresql untuk cloud, lalu isi DB_HOST, DB_NAME, DB_USER, DB_PASSWORD, DB_PORT             |                                                                                                              |   |   |

Penting: perubahan .env hanya terbaca saat server dinyalakan. Matikan server (Ctrl+C) lalu nyalakan lagi.
Google Sheet: bagikan ke "Siapa saja yang memiliki link: Pelihat". Sheet berisi NIK, alamat, dan nomor HP, jadi jangan bagikan tautannya. Untuk pemakaian sungguhan, beralih ke akun layanan Google.

5. Menjalankan server

5.1 Setiap hari (di laptop server)

cd ~/Documents/bmtm3
./jalankan.sh

jalankan.sh mengaktifkan venv, menampilkan alamat untuk staf, lalu menjalankan caffeinate -i python manage.py runserver 0.0.0.0:8000. Cara manual setara:

cd ~/Documents/bmtm3
source venv/bin/activate
caffeinate -i python manage.py runserver 0.0.0.0:8000

Awalan (venv) di Terminal menandakan lingkungan aktif. Tanpa itu, perintah python tidak dikenal.
0.0.0.0:8000 membuat server bisa diakses perangkat lain. Tanpa ini hanya laptop itu sendiri yang bisa membuka.
caffeinate -i mencegah Mac tidur selama server berjalan. Jendela Terminal harus tetap terbuka.
Untuk berhenti: tekan Ctrl+C.


5.2 Mengetahui alamat server

ipconfig getifaddr en0

Hasilnya berbentuk 192.168.x.x. Alamat akses staf: http://192.168.x.x:8000. Bila kosong, coba en1.

5.3 Syarat jaringan

Laptop server dan perangkat staf berada di WiFi yang sama.
Firewall macOS: bila muncul pertanyaan izin koneksi masuk untuk Python, pilih Allow.
Beri laptop server alamat IP tetap lewat pengaturan router (DHCP reservation), agar alamat tidak berubah.
Matikan fitur "AP isolation" atau "client isolation" di WiFi (sering aktif di WiFi tamu).
Hotspot HP: HP pembagi hotspot umumnya tidak bisa membuka halaman di laptop yang tersambung ke hotspotnya sendiri. Uji dari perangkat lain di hotspot yang sama. IP di hotspot bisa berganti tiap tersambung.

5.4 Pertama kali sesudah pasang

Buka http://127.0.0.1:8000/, masuk sebagai Administrator.
Buat akun staf (bagian 10.1).
Buka Pengaturan: isi nama aplikasi, logo, dan margin murabahah (bagian 6.8).
Buka Panel admin > Sumber formulir pendukung: isi tautan Google Sheet untuk MRBH02A, 02B, dan 03.
Buka Panel admin > Batas analisa CR dan DR: atur persentase CR, DR, dan kebijakan kelayakan.
Buka Alur proses, Editor form, dan Studio Memo untuk memeriksa tahap, form, dan konfigurasi memo bawaan.

5.5 Sinkron otomatis

Berjalan sendiri selama server menyala: pertama sekitar 20 detik setelah server hidup, lalu tiap 30 menit. Hanya menambah permohonan baru, tidak menimpa data yang sudah diubah AO. Statusnya tampil di halaman Impor dan sinkron. Bila server mati, pengajuan yang masuk tetap tertarik saat server menyala lagi. Formulir pendukung MRBH02A, 02B, dan 03 ikut ditarik pada sinkron yang sama dan ditautkan ke permohonan lewat nomor formulir, lalu NIK atau nomor anggota sebagai cadangan.

6. Panduan pengguna

6.1 Masuk

Buka http://IP-SERVER:8000 di browser HP atau laptop.
Masuk dengan nama pengguna dan kata sandi dari Administrator.
Ganti kata sandi di Pengaturan → Ganti kata sandi.
Tambahkan alamat ke layar utama HP (menu browser: Add to Home Screen) agar mudah dibuka.

6.2 Hak akses per peran

| Peran                | Menu                                                                   | Yang dilakukan                                                                                                              |   |   |
|----------------------|------------------------------------------------------------------------|-----------------------------------------------------------------------------------------------------------------------------|---|---|
| Unit Support         | Beranda, Permohonan, Anggota, Impor dan sinkron, Pengaturan            | Verifikasi data, kembalikan ke pemohon, ajukan ulang, sinkron data                                                          |   |   |
| Account Officer (AO) | Sama, ditambah Input permohonan                                        | Menginput dan mengubah semua data pengajuan, mengisi form MRBH04, 05b, 08, penilaian, ajukan ulang                          |   |   |
| Manajer              | Beranda, Permohonan, Anggota, Pengaturan                               | Riviu atau memutuskan sesuai alur                                                                                           |   |   |
| Komite               | Beranda, Permohonan, Pengaturan                                        | Hanya melihat pengajuan yang melewati tahap Komite (pokok ≥ Rp100 juta), dan memutuskan di tahapnya                         |   |   |
| Ketua                | Beranda, Permohonan, Anggota, Pengaturan                               | Melihat semua pengajuan. Bertindak hanya di tahap miliknya (disposisi, persetujuan): lanjut atau tolak                      |   |   |
| Administrator        | Semua, ditambah Alur proses, Editor form, Studio Memo, dan Panel admin | Mengatur pengguna, alur, form, memo, tanda tangan, tampilan, dan batas CR/DR. Boleh bertindak di semua tahap untuk masa uji |   |   |

6.3 Alur kerja harian

Support: buka Impor dan sinkron (atau tunggu sinkron otomatis), lalu cek pengajuan di Beranda bagian Menunggu tindakan Anda. Buka pengajuan, periksa data, isi catatan bila perlu, klik Lolos verifikasi atau Kembalikan ke pemohon (catatan wajib).
Ketua (disposisi): buka pengajuan dari daftar Menunggu tindakan Anda, klik Lanjutkan ke analisa atau Tidak dilanjutkan (catatan wajib).
AO: perbaiki atau lengkapi data lewat tombol Ubah data, tinjau kartu Analisa CR dan DR, isi form pada kartu Form (MRBH04, 05b, 08), lalu klik Selesai penilaian. Tombol itu baru berhasil bila semua form wajib di tahap itu sudah lengkap. Setelah penilaian selesai, data terkunci.
Manajer, Komite, Ketua: buka pengajuan, baca data, analisa, dan riwayat, buka Memo usulan bila perlu, klik Setujui atau Tolak (catatan wajib untuk tolak dan kembalikan).
Semua peran: di halaman detail yang belum menjadi giliran Anda tampil keterangan Saat ini menunggu .... Itu normal dan hanya untuk dilihat.

6.4 Mengisi form pada permohonan

Di halaman detail permohonan, kartu Form menampilkan form untuk jenis pembiayaan itu, statusnya (Belum diisi, Belum lengkap, Lengkap), dan tanda "wajib di tahap ini". Tombol Isi atau Ubah membuka form untuk mengisi jawaban permohonan itu. Ini berbeda dengan Editor form (bagian 8) yang mengubah isi form itu sendiri.
Hanya peran pengisi form (tertera di petunjuk form) dan Administrator yang bisa menyimpan jawaban. Peran lain hanya melihat.
Nilai skor tidak ditampilkan di samping pilihan jawaban agar pengisi tidak terpengaruh. Skor dihitung sistem setelah disimpan.
Pada MRBH05b butir Capacity (d), sistem memberi saran jawaban dari rasio RF. Saran bisa diubah AO.
Tombol Cetak membuka tampilan siap cetak atau simpan PDF.

6.5 Memo usulan

Tombol Memo usulan (cetak / PDF) di kartu Form membuka memo: data pemohon, fasilitas, analisa CR dan DR, hasil MRBH08 (ceklist syariah dan usulan AO), formulir pendukung, dan lampiran form yang sudah terisi. Gunakan Cetak di browser untuk menyimpannya sebagai PDF.
Studio Memo (khusus Admin, /pembiayaan/memo-studio/):
Konfigurasi baris data yang tampil di MUP (Nomor Permohonan, Tanggal, Nama Pemohon, dll.)
Konfigurasi kolom tanda tangan (DIAJUKAN OLEH, CHECKER, KOMITE, MENYETUJUI)
Unggah gambar tanda tangan per penanda tangan (PNG/JPG/WEBP/GIF, maks 2 MB)
Atur batas nominal untuk setiap kolom (mis. Komite hanya muncul jika pokok ≥ Rp100 juta)
Tombol "Buka pratinjau" membuka MUP di tab baru untuk dicetak/disimpan PDF

6.6 Formulir pendukung dari Google Form

Kartu Dokumen dari Google Form di halaman detail menampilkan formulir kafil (MRBH02A), agunan barang (MRBH02B), dan pemilik agunan (MRBH03) yang cocok dengan permohonan, beserta tautan PDF-nya. Bila belum muncul, jalankan sinkron di halaman Impor dan sinkron, dan pastikan tautan Sheet tiap sumber sudah diisi Admin (5.4).

6.7 Beranda, daftar, dan ekspor

Beranda: counter per tahap di atas, lalu dua kartu berdampingan: Pengajuan baru dan Menunggu tindakan Anda (maksimal 5 data, tombol Lihat lebih banyak).
Permohonan: klik judul kolom untuk mengurutkan (awal: tanggal terbaru). Di HP, pakai pilihan Urutkan di atas daftar. Tombol Lihat dan Ubah ada di setiap baris.
Ekspor: tombol Ekspor CSV dan Ekspor Excel mengikuti pencarian, filter, dan urutan yang sedang tampil. Urutan kolom sama dengan Google Sheet pengajuan, ditambah kolom Status dan Pokok Pembiayaan di ujung kanan.

6.8 Pengaturan akun

Di Pengaturan: nama, no HP, foto profil (PNG, JPG, WEBP, GIF, maksimal 2 MB), dan warna tema pribadi. Warna yang terlalu terang ditolak agar teks putih tetap terbaca. Administrator juga mengatur nama aplikasi, logo, dan warna bawaan untuk semua akun.
Batas CR/DR hanya diatur di Panel admin (tidak lagi di halaman Pengaturan): Panel admin → Batas analisa CR dan DR.


7. Alur persetujuan

Alur berupa daftar tahap yang dijalankan dari atas ke bawah. Tahap yang tidak berlaku untuk nominal pokok pembiayaan (harga dikurangi DP) dilewati. Setelah tahap terakhir diteruskan, status menjadi Disetujui.

| Urutan | Tahap                            | Peran   | Berlaku                | Tombol                                                            |
|--------|----------------------------------|---------|------------------------|-------------------------------------------------------------------|
| 10     | Verifikasi data                  | Support | Semua                  | Lolos verifikasi, Kembalikan                                      |
| 20     | Disposisi Ketua                  | Ketua   | Semua                  | Lanjutkan ke analisa, Tidak dilanjutkan                           |
| 30     | Penilaian AO                     | AO      | Semua                  | Selesai penilaian, Kembalikan. Form MRBH04, 05b, 08 wajib lengkap |
| 40     | Riviu Manajer                    | Manajer | ≥ Rp100 juta           | Riviu selesai, teruskan; Kembalikan                               |
| 45     | Keputusan Manajer                | Manajer | < Rp100 juta           | Setujui, Tolak, Kembalikan                                        |
| 46     | Keputusan Ketua (di bawah batas) | Ketua   | < Rp100 juta, nonaktif | Setujui, Tolak                                                    |
| 50     | Keputusan Komite                 | Komite  | ≥ Rp100 juta           | Setujui, Tolak                                                    |
| 60     | Persetujuan Ketua                | Ketua   | ≥ Rp100 juta           | Setujui, Tolak                                                    |                                       |

Status akhir: Disetujui, Ditolak, dan Dikembalikan ke pemohon (diajukan ulang oleh Support atau AO, lalu kembali ke tahap pertama).

7.1 Mengubah alur (khusus Admin)

Menu Alur proses menampilkan gambaran alur. Tombol Ubah alur membuka daftar tahap di Panel admin (Tahap alur):
Dikerjakan oleh: ganti peran (misalnya disposisi dari Ketua ke Manajer).
Urutan: geser tahap.
Berlaku jika pokok mulai / di bawah: atur syarat nominal.
Aktif: matikan untuk melewati tahap.
Form wajib: pilih form yang harus lengkap sebelum tahap itu bisa diteruskan.
Duplikasi: menyalin satu tahap, atau satu jenis pembiayaan lengkap dengan alur dan formnya.
Bila tahap yang sedang dipakai permohonan dinonaktifkan atau dihapus, permohonan itu perlu dipindahkan lewat tombol Atur ulang ke tahap awal (hanya Admin) di halaman detailnya. Jangan mengubah Kode tahap yang sudah dipakai.
Skenario tanpa Manajer: nonaktifkan Riviu Manajer dan Keputusan Manajer, aktifkan Keputusan Ketua (di bawah batas).


8. Form dan Editor form

8.1 Dua hal yang berbeda

| Mengisi form | Editor form                                                 |                                                          |   |   |
|--------------|-------------------------------------------------------------|----------------------------------------------------------|---|---|
| Untuk apa    | Memasukkan jawaban untuk satu permohonan                    | Mengubah isi form: pertanyaan, pilihan, skor, kesimpulan |   |   |
| Siapa        | AO atau peran pengisi form, dan Admin                       | Hanya Administrator                                      |   |   |
| Di mana      | Halaman detail permohonan, kartu Form, tombol Isi atau Ubah | Menu Editor form di laman depan                          |   |   |
|              |                                                             |                                                          |   |   |

Editor form adalah satu-satunya tempat mengubah form. Menu Form dan Bagian form di Panel admin sudah dihapus agar tidak ada dua editor untuk data yang sama.
8.2 Memakai Editor form

Buka menu Editor form. Daftar form dikelompokkan per jenis pembiayaan. Klik Edit, atau Duplikasi untuk menyalin (salinan nonaktif).
Pengaturan form: nama, kode, urutan, peran pengisi, aktif atau tidak, pakai skor atau tidak, petunjuk pengisian.
Bila memakai skor, atur Kesimpulan berdasarkan skor: baris "Skor ≥ angka → teks". Kesimpulan dipilih dari batas tertinggi yang tercapai. Centang opsi persen bila batas dalam persen dari skor maksimum.
Isi form dibagi menjadi bagian, tiap bagian berisi pertanyaan. Klik pertanyaan untuk membukanya. Jenis jawaban: Pilihan ganda (dengan skor), Jawaban singkat, Paragraf, Angka, Tanggal.
Pada pilihan ganda, isi teks tiap pilihan dan skornya (boleh kosong bila tanpa skor). Skor standar bagian boleh dikosongkan: otomatis dari skor tertinggi tiap pertanyaan.
Klik Simpan. Penanda di atas menunjukkan Tersimpan atau Ada perubahan belum disimpan. Keluar tanpa menyimpan akan diperingatkan.

8.3 Aturan penting

Kode MRBH04, MRBH05B, dan MRBH08 dikenali sistem (memo dan alur bawaan). Jangan diubah.
Perubahan pertanyaan tidak mengubah jawaban yang sudah tersimpan pada permohonan lama.
Form tidak bisa dihapus bila sudah terisi pada permohonan atau masih diwajibkan di tahap alur. Hilangkan centang Aktif untuk menonaktifkannya.
Menjadikan form wajib di suatu tahap dilakukan di Alur proses (Panel admin > Tahap alur > Form wajib).

8.4 Form bawaan

| Kode    | Nama                                             | Catatan                                                                                                                         |   |   |
|---------|--------------------------------------------------|---------------------------------------------------------------------------------------------------------------------------------|---|---|
| MRBH04  | Lembar Verifikasi Permohonan Fasilitas Murabahah | Ceklist dokumen dan syarat. Diisi AO. Wajib di Penilaian AO                                                                     |   |   |
| MRBH05B | Scoring atas Validasi dan Profiling Pemohon      | Skor 5C, standar total 96. Kesimpulan: ≥ 75 diterima, 60 sampai 74 diterima dengan catatan, ≤ 59 ditolak. Wajib di Penilaian AO |   |   |
| MRBH08  | Memo Usulan Pembiayaan                           | Ceklist syariah (bebas riba, zholim, gharar) dan usulan AO. Dipakai di memo cetak                                               |   |   |

9. Analisa CR, DR, dan RF

Kartu Analisa CR dan DR di halaman detail membantu AO menilai kemampuan bayar. Angsuran dihitung dengan margin flat: angsuran = (pokok + pokok x margin% x tenor/12) / tenor, dibulatkan ke atas ke rupiah.

| Rasio                 | Arti                                                                                                                | Batas                                                                     |   |   |
|-----------------------|---------------------------------------------------------------------------------------------------------------------|---------------------------------------------------------------------------|---|---|
| CR (Cash Ratio)       | Batas angsuran = CR% x pendapatan per bulan                                                                         | Angsuran di atas batas = tidak layak menurut CR                           |   |   |
| DR (Disposable Ratio) | Batas angsuran = DR% x (pendapatan dikurangi pengeluaran) per bulan. Pengeluaran sudah termasuk cicilan tempat lain | Angsuran di atas batas = tidak layak menurut DR                           |   |   |
| RF                    | Pokok pembiayaan dibagi pendapatan per tahun                                                                        | Dasar skor butir Capacity (d) di MRBH05b: skor 4 sampai 1 dari tiga batas |   |   |

Admin mengatur persentase CR, DR, batas RF, margin murabahah, dan kebijakan kelayakan di Panel admin → Batas analisa CR dan DR (tidak lagi di halaman Pengaturan). Pilihan kebijakan: CR dan DR keduanya harus layak (bawaan), cukup salah satu layak, hanya CR, hanya DR, atau hanya informasi tanpa kesimpulan. Hasil analisa adalah bahan pertimbangan, bukan keputusan.
Bila pendapatan 0, rasio tidak dapat dihitung dan kesimpulan tidak ditampilkan.
10. Administrasi

10.1 Membuat pengguna

Buka /admin/ → Pengguna → Tambah pengguna.
Isi nama pengguna dan kata sandi, simpan.
Pada bagian Profil dan peran, pilih peran dan isi no HP, lalu simpan.
Untuk Administrator, centang Status staf dan Status superuser. Staf non-Admin tidak perlu dicentang.

10.2 Hal yang disimpan sistem

Riwayat tahap di halaman detail: siapa, kapan, aksi, dan catatan.
Log audit di Panel admin: pembuatan dan perubahan data, aksi alur, pengisian dan perubahan form, sinkron, ekspor, perubahan pengaturan, lengkap dengan ID permintaan.
Log server di Terminal: setiap permintaan beserta ID pendek yang sama.

10.3 Aturan angka

Semua format berikut terbaca 2.000.000: 2.000.000, 2,000,000, 2000000, Rp 2.000.000,00, 2,000,000.00, Rp2.000.000,-. Pecahan dibuang. Bila ambigu, satu pemisah diikuti tepat 3 angka dianggap pemisah ribuan (2.000 menjadi 2.000), dan diikuti 1 atau 2 angka dianggap desimal (1,5 menjadi 1). Gunakan Cek dulu sebelum sinkron pertama untuk memastikan hasilnya.

10.4 Backup dan pemulihan

Data ada di db.sqlite3 dan folder media/. Cadangkan setiap hari:
mkdir -p ~/bmtm3_backup
sqlite3 ~/Documents/bmtm3/db.sqlite3 ".backup '$HOME/bmtm3_backup/db-$(date +%Y%m%d).sqlite3'"
cp -R ~/Documents/bmtm3/media ~/bmtm3_backup/media-$(date +%Y%m%d)

Salin folder cadangan ke tempat lain (flashdisk atau cloud). Pemulihan: matikan server, ganti db.sqlite3 dengan salinan cadangan, nyalakan lagi.


11. Pemecahan masalah

11.1 Menjalankan dan jaringan

| Gejala                                               | Penyebab                                                                                         | Solusi                                                                                                                                                                                                         |   |   |
|------------------------------------------------------|--------------------------------------------------------------------------------------------------|----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|---|---|
| command not found: python                            | venv belum aktif                                                                                 | cd ~/Documents/bmtm3 lalu source venv/bin/activate. Bila perlu pakai python3                                                                                                                                   |   |   |
| No module named djangoatau openpyxl                  | Paket belum terpasang atau venv tidak aktif                                                      | Aktifkan venv, lalu pip install -r requirements.txt                                                                                                                                                            |   |   |
| Error: That port is already in use                   | Server lama masih jalan                                                                          | lsof -i :8000, lalu kill NOMOR_PID. Atau pakai port lain: runserver 0.0.0.0:8001                                                                                                                               |   |   |
| HP "can't connect to server"                         | Server tidak memakai 0.0.0.0, beda jaringan, firewall, atau Mac tidur                            | Pakai ./jalankan.sh, pastikan satu WiFi, izinkan Python di firewall. Cek IP dengan ipconfig getifaddr en0                                                                                                      |   |   |
| Tidak bisa dibuka dari HP pembagi hotspot            | Batasan hotspot                                                                                  | Uji dari perangkat lain di hotspot yang sama, atau pakai WiFi kantor                                                                                                                                           |   |   |
| Bad Request (400)atau DisallowedHost                 | DJANGO_ALLOWED_HOSTStidak memuat alamat                                                          | Isi .env: DJANGO_ALLOWED_HOSTS=127.0.0.1,localhost,*, lalu restart server                                                                                                                                      |   |   |
| Alamat berganti terus                                | IP dinamis                                                                                       | Pasang DHCP reservation di router untuk laptop server                                                                                                                                                          |   |   |
| Halaman tanpa warna atau berantakan (tampilan polos) | CSS lama masih di cache browser, DJANGO_DEBUGbukan True, atau app.css belum tertimpa saat update | Tekan Cmd+Shift+R (muat ulang paksa). Pastikan .env: DJANGO_DEBUG=True, static/css/app.css ada dan terbaru, lalu restart. Mulai Patch 11, link CSS memuat penanda versi sehingga cache tidak lagi jadi masalah |   |   |
| Perubahan .env tidak berefek                         | .env hanya dibaca saat start                                                                     | Ctrl+C, nyalakan lagi                                                                                                                                                                                          |   |   |
| Forbidden (403) CSRF                                 | Cookie lama atau waktu perangkat salah                                                           | Hapus cookie situs, muat ulang, pastikan memakai alamat yang sama seperti saat membuka halaman login                                                                                                           |   |   |


11.2 Instalasi dan database

| Gejala                                                                                   | Penyebab                                              | Solusi                                                                                          |   |   |
|------------------------------------------------------------------------------------------|-------------------------------------------------------|-------------------------------------------------------------------------------------------------|---|---|
| TemplateDoesNotExist                                                                     | TEMPLATES[0]["DIRS"]kosong                            | Isi [BASE_DIR / "templates"]                                                                    |   |   |
| NoReverseMatch untuk dashboard, login, atau settings                                     | config/urls.pybelum memuat core.urls                  | Samakan dengan bagian 3.3                                                                       |   |   |
| no such table atau OperationalError                                                      | Migrasi belum dijalankan                              | python manage.py migrate (pada instalasi lama: makemigrations lalu migrate)                     |   |   |
| makemigrations bertanya nilai default                                                    | Ada kolom baru pada data lama                         | Pilih opsi 1, isi nilai yang sesuai (True, "", atau 0), Enter                                   |   |   |
| Conflicting migrations atau tabel sudah ada setelah menimpa paket lengkap ke folder lama | Berkas migrasi paket bentrok dengan database berjalan | Pulihkan dari cadangan. Pasang paket lengkap hanya di folder baru (3.2), atau pakai patch (3.4) |   |   |
| database is locked                                                                       | Dua proses menulis SQLite bersamaan                   | Coba ulang beberapa detik kemudian. Hindari menjalankan dua server pada database yang sama      |   |   |
| python manage.py test gagal                                                              | Perubahan belum cocok dengan kode                     | Salin seluruh teks galat dan kirim untuk diperbaiki                                             |   |   |


11.3 Pengguna dan peran

| Gejala                                                                             | Penyebab                                                         | Solusi                                                                                     |   |   |
|------------------------------------------------------------------------------------|------------------------------------------------------------------|--------------------------------------------------------------------------------------------|---|---|
| IntegrityError: UNIQUE constraint failed: core_profile.user_idsaat tambah pengguna | core/admin.py versi lama                                         | Pakai core/admin.py dari paket lengkap (sudah diperbaiki)                                  |   |   |
| Lupa kata sandi                                                                    | -                                                                | python manage.py changepassword NAMA_PENGGUNA                                              |   |   |
| Menu tidak sesuai peran                                                            | Peran di Profile salah                                           | Panel admin → Pengguna → bagian Profil dan peran                                           |   |   |
| Pengguna tidak bisa masuk Panel admin                                              | Bukan staf                                                       | Centang Status staf (dan superuser untuk Admin)                                            |   |   |
| Menu Editor form, Alur proses, atau Studio Memo tidak muncul                       | Bukan Administrator                                              | Menu itu khusus peran Administrator                                                        |   |   |
| Komite tidak melihat pengajuan                                                     | Pokok di bawah Rp100 juta (disengaja) atau tahap Komite nonaktif | Cek kolom syarat nominal di Alur proses                                                    |   |   |
| Ketua melihat pengajuan tetapi tanpa tombol                                        | Belum giliran tahapnya                                           | Lihat keterangan Saat ini menunggu ...                                                     |   |   |
| Tombol Ubah data tidak muncul                                                      | Bukan AO, atau tahap tidak mengizinkan                           | Hanya AO dan Admin, di tahap yang mencentang AO boleh mengubah data atau saat Dikembalikan |   |   |

11.4 Sinkron dan angka

| Gejala                                                           | Penyebab                                                                     | Solusi                                                                                                                                                                                           |   |   |
|------------------------------------------------------------------|------------------------------------------------------------------------------|--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------|---|---|
| "0 baru, N dilewati"                                             | Tautan salah (halaman HTML terbaca sebagai data), atau semua nomor sudah ada | Pakai tautan Sheet biasa di GOOGLE_SHEET_URL dan pastikan Sheet dibagikan. Gunakan Cek dulu                                                                                                      |   |   |
| "Kolom 'No Permohonan' tidak ditemukan"                          | Tab Sheet salah, atau judul kolom berubah                                    | Pastikan gid di tautan adalah tab jawaban Form. Sesuaikan HEADER_MAP di intake/sheet.py bila header berubah                                                                                      |   |   |
| "Google mengirim halaman login" atau kode 401/403                | Sheet belum dibagikan                                                        | Bagikan ke "Siapa saja yang memiliki link: Pelihat"                                                                                                                                              |   |   |
| "Tidak bisa terhubung ke Google"                                 | Tidak ada internet                                                           | Periksa koneksi. Gunakan Impor dari file CSV sebagai cadangan                                                                                                                                    |   |   |
| Sinkron otomatis tidak berjalan                                  | AUTOSYNC_MINUTES=0, server dijalankan tanpa runserver, atau tautan kosong    | Cek .env, restart, lihat status di halaman Impor dan sinkron. Tunggu sekitar 20 detik setelah server hidup                                                                                       |   |   |
| Formulir pendukung (MRBH02A, 02B, 03) tidak muncul di permohonan | Tautan Sheet sumber kosong, kolom pencocok tidak cocok, atau belum disinkron | Isi tautan di Panel admin → Sumber formulir pendukung, cek nama kolom pencocok dan kolom PDF, lalu jalankan sinkron. Tautan PDF yang baru dibuat Apps Script akan terisi pada sinkron berikutnya |   |   |
| Nominal salah                                                    | Format sel tidak biasa                                                       | Jalankan Cek dulu. Format yang didukung ada di bagian 10.3                                                                                                                                       |   |   |
| Tanggal pengajuan kosong                                         | Format waktu Sheet tidak dikenali                                            | Format yang dibaca: dd/mm/yyyy hh:mm:ss, mm/dd/yyyy hh:mm:ss, yyyy-mm-dd hh:mm:ss. Tanggal tetap terisi dari waktu masuk sistem                                                                  |   |   |

11.5 Alur, Form, Ekspor, dan Tampilan

| Gejala                                                                | Penyebab                                                                  | Solusi                                                                                     |   |   |
|-----------------------------------------------------------------------|---------------------------------------------------------------------------|--------------------------------------------------------------------------------------------|---|---|
| Status tampil "Belum ada alur" atau kode mentah (NEW, dan sebagainya) | Alur bawaan belum dibuat, atau data lama                                  | python manage.py seed_initial(juga memindahkan status lama)                                |   |   |
| Pengajuan "Menunggu Administrator"                                    | Tahap tempatnya dinonaktifkan atau dihapus                                | Admin klik Atur ulang ke tahap awal di halaman detail                                      |   |   |
| Pengajuan baru tidak punya tombol di tahap pertama                    | Peran tahap pertama bukan peran Anda                                      | Cek Dikerjakan oleh di Alur proses                                                         |   |   |
| Selesai penilaian ditolak: form wajib belum lengkap                   | MRBH04, MRBH05b, atau MRBH08 belum lengkap                                | Isi semua pertanyaan wajib pada kartu Form. Daftar form yang kurang disebut di pesan galat |   |   |
| Menu Form atau Bagian form hilang dari Panel admin                    | Disengaja sejak Patch 11                                                  | Gunakan menu Editor form di laman depan                                                    |   |   |
| Editor form: "Kode … sudah dipakai"                                   | Kode sama dengan form lain pada jenis pembiayaan itu                      | Pilih kode lain                                                                            |   |   |
| Editor form: tombol Hapus form tidak aktif                            | Form sudah terisi atau masih diwajibkan di tahap                          | Nonaktifkan form (hilangkan centang Aktif), atau lepaskan dari Form wajib di Alur proses   |   |   |
| Editor form: "Bagian … tidak dikenal. Muat ulang halaman"             | Halaman editor dibuka di dua tab, salah satunya sudah menyimpan perubahan | Muat ulang halaman lalu ulangi perubahan                                                   |   |   |
| Kesimpulan MRBH05b kosong                                             | Skor belum lengkap, atau tidak ada baris kesimpulan yang tercapai         | Lengkapi form. Cek baris kesimpulan di Editor form (harus ada batas 0)                     |   |   |
| Ekspor Excel: "butuh openpyxl"                                        | Paket belum terpasang                                                     | pip install openpyxl lalu restart                                                          |   |   |
| CSV terbuka dalam satu kolom di Excel                                 | Pemisah koma pada Excel versi Indonesia                                   | Pakai Ekspor Excel, atau buka lewat Data → From Text/CSV                                   |   |   |
| Angka nol di depan NIK hilang di Excel dari CSV                       | Excel mengubah teks menjadi angka                                         | Pakai Ekspor Excel                                                                         |   |   |
| Foto atau logo ditolak                                                | Format atau ukuran                                                        | PNG, JPG, WEBP, GIF; maksimal 2 MB                                                         |   |   |
| Warna ditolak                                                         | Terlalu terang                                                            | Pilih warna lebih gelap agar teks putih terbaca                                            |   |   |
| Logo tidak tampil                                                     | Berkas belum tersimpan                                                    | Unggah ulang di Pengaturan (Admin). Pastikan folder media/ dapat ditulis                   |   |   |
| Studio Memo pratinjau kosong                                          | Browser memblokir iframe                                                  | Pakai tombol "Buka pratinjau" (tab baru)                                                   |   |   |
| Tanda tangan tidak muncul di MUP                                      | Belum unggah gambar                                                       | Studio Memo → Kolom tanda tangan → Unggah TTD                                              |   |   |
| Invalid filter: 'intcomma'                                            | Template belum {% load humanize %}                                        | Pakai {% load rupiah %} (filter kustom proyek)                                             |   |   |


12. Keamanan dan praktik baik

Ganti DJANGO_SECRET_KEY dengan teks acak panjang, dan jangan membagikan isi .env.
Gunakan kata sandi kuat. Jangan membagikan kata sandi melalui pesan atau tangkapan layar galat.
Server ini hanya untuk jaringan kantor. Jangan membukanya ke internet tanpa HTTPS dan DJANGO_DEBUG=False.
Jangan menyebar tautan Google Sheet. Pertimbangkan akun layanan Google agar Sheet bisa privat.
Cadangkan database dan media/ setiap hari ke tempat lain.
Mulai tiap pembaruan dengan cadangan penuh folder proyek.
Akun Administrator boleh bertindak di semua tahap. Batasi pemakaiannya setelah masa uji.

13. Batasan dan rencana berikutnya

Formulir Google Form MRBH02A, 02B, dan 03 saat ini hanya ditautkan dan dibuka sebagai PDF, belum menjadi form di mesin form.
Akad, SPB, BAST, realisasi, jadwal angsuran, pemantauan cicilan, dan kolektibilitas Kol 1 sampai 4.
Unduh lampiran Drive ke penyimpanan sendiri.
Docker, server cloud dengan PostgreSQL, dan backup otomatis.
Pengaturan tahap alur masih lewat Panel admin. Bisa dipindahkan ke laman depan seperti Editor form.

Versi terakhir: Update 10 · Desember 2026
Repo: https://github.com/Starcrime/BMTM3


### Langkah Selanjutnya (Push ke Git)

Setelah file `DOKUMENTASI.md` tersimpan di folder `~/Downloads/bmtm3/`, buka Terminal dan jalankan:

```bash
cd ~/Downloads/bmtm3
source venv/bin/activate

# Pastikan tidak ada file sensitif yang ikut ter-push
cat .gitignore

# Commit dan push
git add DOKUMENTASI.md
git commit -m "Update 10: Dokumentasi lengkap (Studio Memo, Tanda Tangan, CR/DR hanya di admin)"
git push origin main