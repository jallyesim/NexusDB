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
        service = TableService(self.db)

        self.db.execute("CREATE TABLE users (id INTEGER PRIMARY KEY)")
        self.db.execute("CREATE TABLE orders (id INTEGER PRIMARY KEY)")
        self.db.execute("CREATE TABLE logs (id INTEGER PRIMARY KEY)")
        self.db.execute(
            "CREATE TABLE auto_items ("
            "id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT)"
        )
        self.db.connect().commit()

        internal_tables = self.db.execute(
            "SELECT name FROM sqlite_master "
            "WHERE type = 'table' AND name LIKE 'sqlite_%'"
        ).fetchall()
        self.assertTrue(internal_tables)

        self.assertEqual(
            service.list_tables(),
            ["auto_items", "logs", "orders", "users"],
        )
        self.assertNotIn("sqlite_sequence", service.list_tables())

    def test_get_columns(self):
        service = TableService(self.db)

        self.db.execute(
            """
            CREATE TABLE users (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                status TEXT DEFAULT 'aktif',
                note TEXT
            )
            """
        )
        self.db.connect().commit()

        self.assertEqual(
            service.get_columns("users"),
            [
                {
                    "name": "id",
                    "type": "INTEGER",
                    "notnull": False,
                    "default": None,
                    "primary_key": True,
                },
                {
                    "name": "name",
                    "type": "TEXT",
                    "notnull": True,
                    "default": None,
                    "primary_key": False,
                },
                {
                    "name": "status",
                    "type": "TEXT",
                    "notnull": False,
                    "default": "'aktif'",
                    "primary_key": False,
                },
                {
                    "name": "note",
                    "type": "TEXT",
                    "notnull": False,
                    "default": None,
                    "primary_key": False,
                },
            ],
        )

    def test_get_columns_missing_table(self):
        service = TableService(self.db)

        with self.assertRaises(ValueError):
            service.get_columns("unknown_table")


if __name__ == "__main__":
    unittest.main()
