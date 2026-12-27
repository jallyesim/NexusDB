# NexusDB

NexusDB adalah aplikasi desktop untuk mengelola database SQLite melalui antarmuka grafis.

## Teknologi dan Persyaratan
- Python 3.12
- SQLite (`sqlite3`, pustaka standar)
- Tkinter (pustaka standar)
- `unittest` untuk pengujian

## Fitur Antarmuka
- Membuka database SQLite yang sudah ada atau membuat database baru melalui menu **File**.
- Validasi database saat dibuka (`PRAGMA quick_check`); koneksi lama ditutup dengan aman saat berganti database.
- Melihat daftar tabel di sidebar.
- Melihat struktur kolom dan isi tabel, termasuk tipe data, `NOT NULL`, `DEFAULT`, dan `PRIMARY KEY`.
- Menambah baris (**Tambah Baris**), mengubah baris (**Ubah Baris**), dan menghapus baris (**Hapus Baris**, dengan konfirmasi).
- Paginasi 100 baris per halaman (**Sebelumnya** / **Berikutnya**) dengan penyesuaian otomatis ketika jumlah baris berubah.
- Menampilkan pesan kesalahan tanpa menutup koneksi database.

## Pengelolaan Database dan SQL
Lapisan backend menyediakan:
- Koneksi SQLite dengan `PRAGMA foreign_keys = ON`.
- Transaksi dengan commit otomatis dan rollback ketika terjadi kesalahan.
- Eksekusi query SQL (`SELECT` maupun DML) melalui `SQLService` / `AppController.execute_query`.
- Operasi CRUD baris dengan parameter terikat (`DataService`), sehingga nilai teks khusus disimpan sebagai data.

Catatan: menjalankan query SQL bebas **belum tersedia sebagai fitur UI**; saat ini tersedia melalui lapisan layanan/controller.

## Batasan Edit dan Hapus
Tombol **Ubah Baris** dan **Hapus Baris** hanya aktif untuk tabel yang memiliki **tepat satu `INTEGER PRIMARY KEY`**. Untuk tabel tanpa primary key, dengan composite primary key, atau dengan primary key bertipe selain `INTEGER`, tombol keduanya dinonaktifkan. Kolom `INTEGER PRIMARY KEY` otomatis disembunyikan pada formulir tambah baris dan tidak dapat diubah pada formulir ubah baris.

## Menjalankan Aplikasi
Dari direktori utama proyek:
```powershell
python -m src.main
```

## Menjalankan Pengujian
Jalankan dari direktori utama:
```powershell
python -m unittest discover -s tests -v
```

## Status Pengembangan
Masih dalam tahap pengembangan. Editor data dan antarmuka desktop untuk pengelolaan tabel serta CRUD baris sudah tersedia; editor query SQL di UI, backup, dan restore belum tersedia.
