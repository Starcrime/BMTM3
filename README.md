# BMT M3: Sistem Pembiayaan (paket lengkap)

Satu paket untuk pasang dari awal. Sudah memuat semua pembaruan sampai Patch 12 (editor form tunggal, skor tersembunyi saat isi form).
Hanya untuk instalasi baru. Jangan ditimpakan ke folder lama yang sudah berisi data: pakai patch terpisah untuk itu.

## Pasang (macOS)
```
cd ~/Documents
unzip ~/Downloads/bmtm3_lengkap.zip          # menghasilkan folder bmtm3
cd bmtm3
/opt/homebrew/bin/python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                         # lalu isi DJANGO_SECRET_KEY (teks acak panjang) dan GOOGLE_SHEET_URL
python manage.py migrate
python manage.py seed_initial                # jenis Murabahah, alur, form MRBH04, MRBH05B, MRBH08, batas CR/DR
python manage.py createsuperuser             # akun Administrator
python manage.py test tests                  # harus berakhir OK
```

## Jalankan setiap hari
```
./jalankan.sh
```
Skrip ini menampilkan alamat untuk staf (http://192.168.x.x:8000) dan menjaga Mac tetap menyala.
Berhenti: Ctrl+C. Setelah mengubah .env, matikan dan nyalakan lagi.

## Langkah pertama setelah masuk
1. Buka http://127.0.0.1:8000/ dan masuk sebagai Administrator.
2. Panel admin > Pengguna: buat akun staf, pilih peran di bagian Profil dan peran.
3. Pengaturan: nama aplikasi, logo, warna, batas CR dan DR, margin.
4. Editor form: ubah pertanyaan dan skor form. Alur proses: lihat urutan tahap.

## Cadangan
Data ada di db.sqlite3 dan folder media/. Salin keduanya setiap hari ke tempat lain.

## Peta kode
core (pengguna, peran, tampilan, audit) | members (anggota) | financing (permohonan, alur, form, ekspor) |
intake (Google Sheet dan CSV) | templates, static | tests | docs/ALUR.md
