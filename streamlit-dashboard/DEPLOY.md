# Langkah Deploy Dashboard KarirKu

Deploy memakai dua layanan:

- Neon untuk PostgreSQL online.
- Streamlit Community Cloud untuk aplikasi dashboard.

Database Docker di laptop tidak dapat diakses oleh Streamlit Community
Cloud. Karena itu warehouse harus dipindahkan ke Neon terlebih dahulu.

## 1. Buat database di Neon

1. Buka Neon dan masuk memakai akun yang akan dipakai.
2. Buat project baru dengan nama `karirku`.
3. Pilih region yang tersedia dan versi PostgreSQL 16 bila pilihan itu
   tersedia.
4. Setelah project selesai dibuat, klik **Connect**.
5. Matikan **Connection pooling** untuk proses restore database.
6. Salin connection string yang tampil. Bentuknya kurang lebih:

```text
postgresql://USER:PASSWORD@HOST/DBNAME?sslmode=require
```

Simpan connection string itu sendiri. Jangan kirim password atau URL
lengkapnya ke chat dan jangan commit URL tersebut ke GitHub.

## 2. Dump warehouse dari laptop

Buka PowerShell pada folder kerja yang akan dipakai menyimpan file dump,
lalu jalankan:

```powershell
docker start karirku-db
docker exec karirku-db pg_dump -U postgres -d dw_lowongan -n dw_lowongan -Fc -f /tmp/karirku.dump
docker cp karirku-db:/tmp/karirku.dump .\karirku.dump
```

Perintah tersebut membuat file `karirku.dump` yang berisi schema
`dw_lowongan`, termasuk tabel fakta, tabel dimensi, dan tabel eksternal
yang dipakai dashboard.

Jangan menjalankan `docker compose down -v`, karena perintah itu dapat
menghapus volume database lokal.

## 3. Restore warehouse ke Neon

Masih dari folder yang berisi `karirku.dump`, jalankan:

```powershell
docker run --rm -v "${PWD}:/backup" postgres:16 pg_restore --no-owner --no-privileges -d "URL_NEON_KAMU" /backup/karirku.dump
```

Ganti `URL_NEON_KAMU` dengan connection string Neon dari langkah pertama.
Tanda kutipnya jangan dihapus karena URL Neon biasanya mengandung karakter
`&`.

Tunggu sampai proses selesai. Pesan peringatan mengenai owner atau
privilege seharusnya tidak muncul karena perintah memakai `--no-owner`
dan `--no-privileges`.

## 4. Siapkan folder aplikasi di repository GitHub

Salin seluruh isi paket deploy ke folder `streamlit-dashboard` di
repository `KarirKu-DataWarehouse`. Struktur akhirnya harus seperti ini:

```text
streamlit-dashboard/
├── app.py
├── requirements.txt
├── README.md
├── DEPLOY.md
├── .gitignore
├── assets/
│   ├── logo.png
│   └── logo.svg
└── .streamlit/
    ├── config.toml
    └── secrets.toml.example
```

Jangan ikutkan file berikut ke GitHub:

- `karirku.dump`
- `.env`
- `.streamlit/secrets.toml`
- password database
- file backup `app-pre-*.py`

Setelah file disalin, jalankan dari folder repository:

```powershell
git status
git add streamlit-dashboard
git commit -m "Add Streamlit dashboard"
git push
```

Periksa hasil `git status` sebelum commit. Pastikan tidak ada file dump,
file secrets asli, atau password yang ikut masuk.

## 5. Deploy di Streamlit Community Cloud

1. Buka Streamlit Community Cloud.
2. Masuk memakai akun GitHub yang memiliki repository
   `KarirKu-DataWarehouse`.
3. Klik **Create app**.
4. Pilih repository `daka69/KarirKu-DataWarehouse`.
5. Pilih branch `main`.
6. Isi main file path dengan:

```text
streamlit-dashboard/app.py
```

7. Klik **Advanced settings**.
8. Pilih Python `3.12`.
9. Pada bagian **Secrets**, masukkan:

```toml
DATABASE_URL = "postgresql+psycopg2://USER:PASSWORD@HOST/DBNAME?sslmode=require"
```

Gunakan connection string Neon kamu. Ubah awalannya dari
`postgresql://` menjadi `postgresql+psycopg2://`, karena aplikasi memakai
SQLAlchemy dan psycopg2.

10. Klik **Deploy**.
11. Tunggu proses instalasi dependensi dan pembukaan aplikasi selesai.

## 6. Periksa hasil deploy

Setelah aplikasi terbuka, periksa angka berikut pada filter awal:

- Beranda: 123.849 lowongan dan 24.473 perusahaan.
- Gaji: keterbukaan gaji 43,0% dan 17,1%.
- Skill & AI: 73,9% lowongan terdeteksi skill-nya.
- Rekrutmen: California 11.484 lowongan.
- Perusahaan: Liberty Healthcare and Rehabilitation Services 1.108
  lowongan.
- Benefit: 28.735 lowongan atau 23,2% mencantumkan benefit.

Periksa juga logo di navigasi dan favicon pada tab browser.

## Jika terjadi error

### DATABASE_URL belum diatur

Secrets belum tersimpan atau namanya salah. Nama yang harus dipakai adalah
`DATABASE_URL`, persis seperti contoh pada langkah kelima.

### Dashboard tidak dapat terhubung ke PostgreSQL

Periksa hal berikut:

1. Connection string Neon sudah benar.
2. Awal URL pada secrets adalah `postgresql+psycopg2://`.
3. Schema `dw_lowongan` sudah berhasil direstore ke Neon.
4. Password pada URL tidak berubah.
5. URL tidak terpotong saat disalin.

### ModuleNotFoundError

Pastikan `requirements.txt` berada di folder yang sama dengan `app.py`,
yaitu di dalam `streamlit-dashboard`.

### Favicon masih ikon lama

Tutup tab aplikasi, buka lagi alamat deploy, lalu tekan `Ctrl+F5` untuk
membersihkan cache browser.
