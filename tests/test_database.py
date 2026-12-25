import sqlite3
import tempfile
import unittest
from pathlib import Path
from src.services.table_service import TableService

from src.core.database import Database


class TestDatabase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.db_path = Path(self.temp_dir.name) / "test.sqlite3"
        self.db = Database(self.db_path, create_if_missing=True)

    def tearDown(self):
        self.db.close()
        self.temp_dir.cleanup()

    def test_connection(self):
        result = self.db.execute(
            "SELECT sqlite_version()"
        ).fetchone()

        self.assertIsNotNone(result[0])

    def test_foreign_keys_enabled(self):
        result = self.db.execute(
            "PRAGMA foreign_keys"
        ).fetchone()

        self.assertEqual(result[0], 1)

    def test_transaction_commits(self):
        with self.db.transaction() as connection:
            connection.execute(
                "CREATE TABLE users (id INTEGER PRIMARY KEY)"
            )
            connection.execute(
                "INSERT INTO users DEFAULT VALUES"
            )

        result = self.db.execute(
            "SELECT COUNT(*) FROM users"
        ).fetchone()

        self.assertEqual(result[0], 1)

    def test_transaction_rolls_back(self):
        self.db.execute(
            "CREATE TABLE users (id INTEGER PRIMARY KEY)"
        )

        with self.assertRaises(ValueError):
            with self.db.transaction() as connection:
                connection.execute(
                    "INSERT INTO users DEFAULT VALUES"
                )
                raise ValueError("Simulasi kegagalan")

        result = self.db.execute(
            "SELECT COUNT(*) FROM users"
        ).fetchone()

        self.assertEqual(result[0], 0)

    def test_create_new_database(self):
        self.db.connect()
        self.assertTrue(self.db_path.is_file())

    def test_open_existing_database(self):
        self.db.connect()
        self.db.close()

        existing_db = Database(self.db_path)
        try:
            result = existing_db.execute(
                "SELECT sqlite_version()"
            ).fetchone()
            self.assertIsNotNone(result[0])
        finally:
            existing_db.close()

    def test_missing_database_is_not_created_automatically(self):
        missing_path = Path(self.temp_dir.name) / "missing.sqlite3"
        db = Database(missing_path)

        with self.assertRaises(FileNotFoundError):
            db.connect()

        self.assertFalse(missing_path.exists())


    def test_list_tables(self):
        # Isi pengujian list tables
        ...

    def test_get_columns(self):
        # Isi pengujian get columns
        ...

    def test_get_columns_missing_table(self):
        # Isi pengujian tabel tidak ditemukan
        ...


if __name__ == "__main__":
    unittest.main()
