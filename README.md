# NexusDB

NexusDB adalah aplikasi desktop untuk mengelola database SQLite melalui antarmuka grafis.

## Teknologi
- Python 3.12
- SQLite (sqlite3)
- Tkinter
- unittest

## Fitur Saat Ini
- Koneksi database SQLite.
- Melihat daftar tabel.
- Melihat struktur kolom tabel.
- Menjalankan query SQL.
- Transaksi dan rollback ketika terjadi kesalahan.

## Menjalankan Pengujian
Jalankan dari direktori utama:
```powershell
python -m unittest discover -s tests -v
```

## Status Pengembangan
Masih dalam tahap pengembangan. Editor data, antarmuka desktop, serta backup dan restore belum selesai.
