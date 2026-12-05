# Dashboard BI KarirKu

Aplikasi Streamlit untuk analisis pasar lowongan kerja KarirKu. Aplikasi
memuat Beranda dan dashboard Gaji, Skill & AI, Rekrutmen, Perusahaan, serta
Benefit dengan 21 indikator utama.

Seluruh angka dihitung melalui query SQL pada PostgreSQL schema
`dw_lowongan`. Data lowongan berasal dari Amerika Serikat pada periode
24 Maret sampai 20 April 2024.

## Struktur paket

- `app.py` berisi seluruh aplikasi.
- `requirements.txt` berisi versi dependensi Python.
- `DEPLOY.md` berisi langkah deploy ke Neon dan Streamlit Community Cloud.
- `assets/logo.svg` dan `assets/logo.png` adalah logo KarirKu. Logo PNG dipakai sebagai favicon tab browser.
- `.streamlit/config.toml` berisi tema aplikasi.
- `.streamlit/secrets.toml.example` adalah contoh konfigurasi koneksi
  database. File ini bukan file secrets aktif.

## Menjalankan di laptop

Pastikan PostgreSQL warehouse sudah berjalan dan schema `dw_lowongan`
sudah terisi. Dari folder paket ini, jalankan:

```powershell
pip install -r requirements.txt
$env:DATABASE_URL = "postgresql+psycopg2://postgres:PASSWORD@localhost:5432/dw_lowongan"
streamlit run app.py
```

Ganti `PASSWORD` dengan password PostgreSQL yang dipakai pada warehouse.
Pengaturan `$env:DATABASE_URL` hanya berlaku pada jendela PowerShell yang
sama.

## Deploy publik

Deploy publik membutuhkan PostgreSQL yang dapat diakses dari internet.
Database Docker di laptop tidak dapat dipakai oleh layanan deploy publik.

1. Pulihkan warehouse ke PostgreSQL online, termasuk schema `dw_lowongan`
   dan tabel eksternal yang dipakai dashboard.
2. Gunakan akun database khusus dengan hak baca saja.
3. Masukkan `DATABASE_URL` ke secrets layanan deploy. Contoh formatnya ada
   di `.streamlit/secrets.toml.example`.
4. Deploy `app.py` dari folder paket ini.
5. Periksa angka Beranda dan kelima dashboard sesudah aplikasi terbuka.

Jangan commit password asli, file `.env`, atau
`.streamlit/secrets.toml` ke repository.

## Pemeriksaan angka

Pada filter awal, angka utama yang harus tampil adalah:

- Beranda: 123.849 lowongan dan 24.473 perusahaan.
- Gaji: keterbukaan gaji 43,0% dan 17,1%.
- Skill & AI: 73,9% lowongan terdeteksi skill-nya dan 32.391 lowongan
  berada pada jabatan dengan keterpaparan AI di atas rata-rata.
- Rekrutmen: California 11.484 lowongan dan Texas 10.624 lowongan.
- Perusahaan: Liberty Healthcare and Rehabilitation Services 1.108
  lowongan.
- Benefit: 28.735 lowongan atau 23,2% mencantumkan benefit.

Cache query dapat dibersihkan dengan membuka aplikasi sekali memakai
`?clear_cache=1` di akhir alamat.
