import sqlite3
import tempfile
import unittest
from pathlib import Path

from src.core.database import Database
from src.services.sql_service import SQLService


class TestSQLService(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        db_path = Path(self.temp_dir.name) / "test.sqlite3"

        self.db = Database(db_path, create_if_missing=True)
        self.service = SQLService(self.db)

    def tearDown(self):
        self.db.close()
        self.temp_dir.cleanup()

    def test_select_query(self):
        self.service.execute_query(
            "CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT)"
        )
        self.service.execute_query(
            "INSERT INTO users (name) VALUES (?)",
            ("Rijal",),
        )

        result = self.service.execute_query(
            "SELECT id, name FROM users"
        )

        self.assertEqual(result["columns"], ["id", "name"])
        self.assertEqual(result["rows"], [(1, "Rijal")])
        self.assertEqual(result["affected_rows"], 0)

    def test_insert_query(self):
        self.service.execute_query(
            "CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT)"
        )

        result = self.service.execute_query(
            "INSERT INTO users (name) VALUES (?)",
            ("Rijal",),
        )

        self.assertEqual(result["affected_rows"], 1)

    def test_update_query(self):
        self.service.execute_query(
            "CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT)"
        )
        self.service.execute_query(
            "INSERT INTO users (name) VALUES (?)",
            ("Rijal",),
        )

        result = self.service.execute_query(
            "UPDATE users SET name = ? WHERE id = ?",
            ("Rizal", 1),
        )

        self.assertEqual(result["affected_rows"], 1)

    def test_delete_query(self):
        self.service.execute_query(
            "CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT)"
        )
        self.service.execute_query(
            "INSERT INTO users (name) VALUES (?)",
            ("Rijal",),
        )

        result = self.service.execute_query(
            "DELETE FROM users WHERE id = ?",
            (1,),
        )

        self.assertEqual(result["affected_rows"], 1)

    def test_invalid_query(self):
        with self.assertRaises(sqlite3.OperationalError):
            self.service.execute_query(
                "SELECT * FROM unknown_table"
            )

    def test_empty_query(self):
        with self.assertRaises(ValueError):
            self.service.execute_query("   ")

    def test_changes_are_committed(self):
        self.service.execute_query(
            "CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT)"
        )
        self.service.execute_query(
            "INSERT INTO users (name) VALUES (?)",
            ("Rijal",),
        )

        self.db.close()
        self.db.connect()

        result = self.service.execute_query(
            "SELECT name FROM users"
        )

        self.assertEqual(result["rows"], [("Rijal",)])


if __name__ == "__main__":
    unittest.main()
