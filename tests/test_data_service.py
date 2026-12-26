import tempfile
import unittest
from pathlib import Path

from src.core.database import Database
from src.services.data_service import DataService
from src.services.table_service import TableService


class TestDataService(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        db_path = Path(self.temp_dir.name) / "test.sqlite3"

        self.db = Database(db_path, create_if_missing=True)
        self.table_service = TableService(self.db)
        self.service = DataService(self.db, self.table_service)

        self.db.execute(
            """
            CREATE TABLE users (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL
            )
            """
        )

        self.db.execute(
            """
            INSERT INTO users (name)
            VALUES (?), (?), (?)
            """,
            ("Rijal", "Andi", "Budi"),
        )

        self.db.connect().commit()

    def tearDown(self):
        self.db.close()
        self.temp_dir.cleanup()

    def test_get_all_rows(self):
        result = self.service.get_rows("users")

        self.assertEqual(result["columns"], ["id", "name"])
        self.assertEqual(
            result["rows"],
            [
                (1, "Rijal"),
                (2, "Andi"),
                (3, "Budi"),
            ],
        )
        self.assertEqual(result["total_rows"], 3)

    def test_get_rows_with_pagination(self):
        result = self.service.get_rows(
            "users",
            limit=2,
            offset=1,
        )

        self.assertEqual(
            result["rows"],
            [
                (2, "Andi"),
                (3, "Budi"),
            ],
        )
        self.assertEqual(result["total_rows"], 3)

    def test_get_rows_from_empty_table(self):
        self.db.execute(
            "CREATE TABLE empty_table (id INTEGER PRIMARY KEY)"
        )

        result = self.service.get_rows("empty_table")

        self.assertEqual(result["columns"], ["id"])
        self.assertEqual(result["rows"], [])
        self.assertEqual(result["total_rows"], 0)

    def test_missing_table(self):
        with self.assertRaises(ValueError):
            self.service.get_rows("unknown_table")

    def test_invalid_limit(self):
        for limit in (0, -1, 1.5, "10", True):
            with self.subTest(limit=limit):
                with self.assertRaises(ValueError):
                    self.service.get_rows("users", limit=limit)

    def test_invalid_offset(self):
        for offset in (-1, 1.5, "10", True):
            with self.subTest(offset=offset):
                with self.assertRaises(ValueError):
                    self.service.get_rows("users", offset=offset)

    def test_insert_row(self):
        lastrowid = self.service.insert_row("users", {"name": "Citra"})

        self.assertEqual(lastrowid, 4)

        result = self.service.get_rows("users")
        self.assertEqual(
            result["rows"],
            [
                (1, "Rijal"),
                (2, "Andi"),
                (3, "Budi"),
                (4, "Citra"),
            ],
        )
        self.assertEqual(result["total_rows"], 4)

    def test_insert_row_persists_after_transaction(self):
        self.service.insert_row("users", {"name": "Dewi"})

        rows = self.db.execute(
            "SELECT id, name FROM users ORDER BY id"
        ).fetchall()

        self.assertEqual(
            [tuple(row) for row in rows],
            [
                (1, "Rijal"),
                (2, "Andi"),
                (3, "Budi"),
                (4, "Dewi"),
            ],
        )

    def test_insert_row_missing_table(self):
        with self.assertRaises(ValueError):
            self.service.insert_row("unknown_table", {"name": "Citra"})

    def test_insert_row_values_not_dict(self):
        for values in ("Citra", ["Citra"], ("Citra",), None, 42):
            with self.subTest(values=values):
                with self.assertRaises(ValueError):
                    self.service.insert_row("users", values)

    def test_insert_row_empty_values(self):
        with self.assertRaises(ValueError):
            self.service.insert_row("users", {})

    def test_insert_row_invalid_column_name(self):
        with self.assertRaises(ValueError):
            self.service.insert_row("users", {"unknown_column": "Citra"})

    def test_insert_row_column_name_not_string(self):
        for column_name in (1, None, True, ("name",)):
            with self.subTest(column_name=column_name):
                with self.assertRaises(ValueError):
                    self.service.insert_row("users", {column_name: "Citra"})

    def test_insert_row_treats_sql_special_characters_as_data(self):
        payload = "'; DROP TABLE users; --"
        lastrowid = self.service.insert_row("users", {"name": payload})

        self.assertEqual(lastrowid, 4)

        result = self.service.get_rows("users")
        self.assertEqual(
            result["rows"],
            [
                (1, "Rijal"),
                (2, "Andi"),
                (3, "Budi"),
                (4, payload),
            ],
        )
        self.assertEqual(result["total_rows"], 4)

    def test_update_row(self):
        affected = self.service.update_row("users", 2, {"name": "Rina"})

        self.assertEqual(affected, 1)

        result = self.service.get_rows("users")
        self.assertEqual(
            result["rows"],
            [
                (1, "Rijal"),
                (2, "Rina"),
                (3, "Budi"),
            ],
        )
        self.assertEqual(result["total_rows"], 3)

    def test_update_row_persists_after_transaction(self):
        self.service.update_row("users", 1, {"name": "Sari"})

        rows = self.db.execute(
            "SELECT id, name FROM users ORDER BY id"
        ).fetchall()

        self.assertEqual(
            [tuple(row) for row in rows],
            [
                (1, "Sari"),
                (2, "Andi"),
                (3, "Budi"),
            ],
        )

    def test_update_row_missing_id_returns_zero(self):
        affected = self.service.update_row("users", 999, {"name": "Rina"})

        self.assertEqual(affected, 0)

        result = self.service.get_rows("users")
        self.assertEqual(
            result["rows"],
            [
                (1, "Rijal"),
                (2, "Andi"),
                (3, "Budi"),
            ],
        )

    def test_update_row_missing_table(self):
        with self.assertRaises(ValueError):
            self.service.update_row("unknown_table", 1, {"name": "Rina"})

    def test_update_row_invalid_row_id(self):
        for row_id in (0, -1, "1", 1.5, True, False, None):
            with self.subTest(row_id=row_id):
                with self.assertRaises(ValueError):
                    self.service.update_row("users", row_id, {"name": "Rina"})

    def test_update_row_values_not_dict(self):
        for values in ("Rina", ["Rina"], ("Rina",), None, 42):
            with self.subTest(values=values):
                with self.assertRaises(ValueError):
                    self.service.update_row("users", 1, values)

    def test_update_row_empty_values(self):
        with self.assertRaises(ValueError):
            self.service.update_row("users", 1, {})

    def test_update_row_invalid_column_name(self):
        with self.assertRaises(ValueError):
            self.service.update_row("users", 1, {"unknown_column": "Rina"})

    def test_update_row_column_name_not_string(self):
        for column_name in (1, None, True, ("name",)):
            with self.subTest(column_name=column_name):
                with self.assertRaises(ValueError):
                    self.service.update_row("users", 1, {column_name: "Rina"})

    def test_update_row_rejects_primary_key(self):
        with self.assertRaises(ValueError):
            self.service.update_row("users", 1, {"id": 99})

        result = self.service.get_rows("users")
        self.assertEqual(
            result["rows"],
            [
                (1, "Rijal"),
                (2, "Andi"),
                (3, "Budi"),
            ],
        )

    def test_update_row_treats_sql_special_characters_as_data(self):
        payload = "'; DROP TABLE users; --"
        affected = self.service.update_row("users", 2, {"name": payload})

        self.assertEqual(affected, 1)

        result = self.service.get_rows("users")
        self.assertEqual(
            result["rows"],
            [
                (1, "Rijal"),
                (2, payload),
                (3, "Budi"),
            ],
        )
        self.assertEqual(result["total_rows"], 3)

    def test_update_row_uses_primary_key_from_metadata(self):
        self.db.execute(
            """
            CREATE TABLE members (
                user_id INTEGER PRIMARY KEY,
                name TEXT NOT NULL
            )
            """
        )
        self.db.execute(
            "INSERT INTO members (user_id, name) VALUES (?, ?)",
            (7, "Rijal"),
        )
        self.db.connect().commit()

        affected = self.service.update_row("members", 7, {"name": "Rina"})

        self.assertEqual(affected, 1)

        rows = self.db.execute(
            "SELECT user_id, name FROM members"
        ).fetchall()
        self.assertEqual([tuple(row) for row in rows], [(7, "Rina")])

    def test_update_row_rejects_table_without_primary_key(self):
        self.db.execute(
            "CREATE TABLE logs (message TEXT NOT NULL)"
        )
        self.db.connect().commit()

        with self.assertRaisesRegex(ValueError, "primary key"):
            self.service.update_row("logs", 1, {"message": "baru"})

    def test_update_row_rejects_composite_primary_key(self):
        self.db.execute(
            """
            CREATE TABLE memberships (
                group_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                role TEXT NOT NULL,
                PRIMARY KEY (group_id, user_id)
            )
            """
        )
        self.db.connect().commit()

        with self.assertRaisesRegex(ValueError, "primary key"):
            self.service.update_row("memberships", 1, {"role": "admin"})

    def test_update_row_rejects_custom_primary_key_change(self):
        self.db.execute(
            """
            CREATE TABLE members (
                user_id INTEGER PRIMARY KEY,
                name TEXT NOT NULL
            )
            """
        )
        self.db.execute(
            "INSERT INTO members (user_id, name) VALUES (?, ?)",
            (7, "Rijal"),
        )
        self.db.connect().commit()

        with self.assertRaisesRegex(ValueError, "Primary key"):
            self.service.update_row("members", 7, {"user_id": 99})

        rows = self.db.execute(
            "SELECT user_id, name FROM members"
        ).fetchall()
        self.assertEqual([tuple(row) for row in rows], [(7, "Rijal")])

    def test_delete_row(self):
        affected = self.service.delete_row("users", 2)

        self.assertEqual(affected, 1)

        result = self.service.get_rows("users")
        self.assertEqual(
            result["rows"],
            [
                (1, "Rijal"),
                (3, "Budi"),
            ],
        )
        self.assertEqual(result["total_rows"], 2)

    def test_delete_row_removes_row_from_database(self):
        self.service.delete_row("users", 1)

        rows = self.db.execute(
            "SELECT id, name FROM users ORDER BY id"
        ).fetchall()

        self.assertEqual(
            [tuple(row) for row in rows],
            [
                (2, "Andi"),
                (3, "Budi"),
            ],
        )

    def test_delete_row_missing_id_returns_zero(self):
        affected = self.service.delete_row("users", 999)

        self.assertEqual(affected, 0)

        result = self.service.get_rows("users")
        self.assertEqual(
            result["rows"],
            [
                (1, "Rijal"),
                (2, "Andi"),
                (3, "Budi"),
            ],
        )
        self.assertEqual(result["total_rows"], 3)

    def test_delete_row_missing_table(self):
        with self.assertRaises(ValueError):
            self.service.delete_row("unknown_table", 1)

    def test_delete_row_invalid_row_id(self):
        for row_id in (0, -1, "1", 1.5, True, False, None):
            with self.subTest(row_id=row_id):
                with self.assertRaises(ValueError):
                    self.service.delete_row("users", row_id)

    def test_delete_row_rejects_table_without_primary_key(self):
        self.db.execute(
            "CREATE TABLE logs (message TEXT NOT NULL)"
        )
        self.db.connect().commit()

        with self.assertRaisesRegex(ValueError, "primary key"):
            self.service.delete_row("logs", 1)

    def test_delete_row_rejects_composite_primary_key(self):
        self.db.execute(
            """
            CREATE TABLE memberships (
                group_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                role TEXT NOT NULL,
                PRIMARY KEY (group_id, user_id)
            )
            """
        )
        self.db.connect().commit()

        with self.assertRaisesRegex(ValueError, "primary key"):
            self.service.delete_row("memberships", 1)

    def test_delete_row_uses_primary_key_from_metadata(self):
        self.db.execute(
            """
            CREATE TABLE members (
                user_id INTEGER PRIMARY KEY,
                name TEXT NOT NULL
            )
            """
        )
        self.db.execute(
            "INSERT INTO members (user_id, name) VALUES (?, ?), (?, ?)",
            (7, "Rijal", 8, "Andi"),
        )
        self.db.connect().commit()

        affected = self.service.delete_row("members", 7)

        self.assertEqual(affected, 1)

        rows = self.db.execute(
            "SELECT user_id, name FROM members"
        ).fetchall()
        self.assertEqual([tuple(row) for row in rows], [(8, "Andi")])

    def test_delete_row_cannot_inject_sql_via_row_id(self):
        payload = "1 OR 1=1; DROP TABLE users; --"

        with self.assertRaises(ValueError):
            self.service.delete_row("users", payload)

        result = self.service.get_rows("users")
        self.assertEqual(result["total_rows"], 3)
        self.assertEqual(
            result["rows"],
            [
                (1, "Rijal"),
                (2, "Andi"),
                (3, "Budi"),
            ],
        )


if __name__ == "__main__":
    unittest.main()
