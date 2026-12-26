import sqlite3
import tempfile
import unittest
from pathlib import Path

from src.core.database import Database
from src.ui.controller import AppController


class TestAppController(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        db_path = Path(self.temp_dir.name) / "test.sqlite3"

        self.db = Database(db_path, create_if_missing=True)
        self.controller = AppController(self.db)

        self.controller.execute_query(
            """
            CREATE TABLE users (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL
            )
            """
        )
        self.controller.execute_query(
            "INSERT INTO users (name) VALUES (?), (?), (?)",
            ("Rijal", "Andi", "Budi"),
        )

    def tearDown(self):
        self.controller.close()
        self.temp_dir.cleanup()

    def test_initializes_services_with_same_database(self):
        self.assertIs(self.controller.database, self.db)
        self.assertIs(self.controller.table_service.database, self.db)
        self.assertIs(self.controller.data_service.database, self.db)
        self.assertIs(self.controller.data_service.table_service,
                      self.controller.table_service)
        self.assertIs(self.controller.sql_service.database, self.db)

    def test_list_tables(self):
        self.assertEqual(self.controller.list_tables(), ["users"])

    def test_get_columns(self):
        self.assertEqual(
            self.controller.get_columns("users"),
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
            ],
        )

    def test_get_rows(self):
        result = self.controller.get_rows("users")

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

    def test_get_rows_forwards_limit_and_offset(self):
        result = self.controller.get_rows("users", limit=2, offset=1)

        self.assertEqual(result["rows"], [(2, "Andi"), (3, "Budi")])
        self.assertEqual(result["total_rows"], 3)

    def test_insert_row(self):
        lastrowid = self.controller.insert_row("users", {"name": "Citra"})

        self.assertEqual(lastrowid, 4)
        self.assertEqual(self.controller.get_rows("users")["total_rows"], 4)

    def test_update_row(self):
        affected = self.controller.update_row("users", 2, {"name": "Rina"})

        self.assertEqual(affected, 1)
        self.assertIn((2, "Rina"), self.controller.get_rows("users")["rows"])

    def test_delete_row(self):
        affected = self.controller.delete_row("users", 1)

        self.assertEqual(affected, 1)
        self.assertEqual(
            self.controller.get_rows("users")["rows"],
            [(2, "Andi"), (3, "Budi")],
        )

    def test_execute_query_select(self):
        result = self.controller.execute_query(
            "SELECT name FROM users WHERE id = ?",
            (2,),
        )

        self.assertEqual(
            result,
            {
                "columns": ["name"],
                "rows": [("Andi",)],
                "affected_rows": 0,
            },
        )

    def test_execute_query_dml(self):
        result = self.controller.execute_query(
            "UPDATE users SET name = ? WHERE id = ?",
            ("Rizal", 1),
        )

        self.assertEqual(
            result,
            {
                "columns": [],
                "rows": [],
                "affected_rows": 1,
            },
        )

    def test_value_errors_are_propagated(self):
        cases = (
            lambda: self.controller.table_service.get_columns("unknown_table"),
            lambda: self.controller.get_columns("unknown_table"),
            lambda: self.controller.get_rows("unknown_table"),
            lambda: self.controller.get_rows("users", limit=0),
            lambda: self.controller.insert_row("users", {}),
            lambda: self.controller.update_row("users", 0, {"name": "Rina"}),
            lambda: self.controller.update_row("users", 1, {"id": 99}),
            lambda: self.controller.delete_row("users", "1"),
            lambda: self.controller.execute_query("   "),
        )

        for action in cases:
            with self.subTest(action=action):
                with self.assertRaises(ValueError):
                    action()

    def test_sqlite_errors_are_propagated(self):
        with self.assertRaises(sqlite3.OperationalError):
            self.controller.execute_query("SELECT * FROM unknown_table")

    def test_close_closes_database_connection(self):
        connection = self.db.connect()

        self.controller.close()

        self.assertIsNone(self.db.connection)
        with self.assertRaises(sqlite3.ProgrammingError):
            connection.execute("SELECT 1")

    def test_methods_forward_arguments_and_results_to_services(self):
        sentinel = object()
        calls = []

        class StubTableService:
            def __init__(self, database):
                self.database = database

            def list_tables(self):
                calls.append(("list_tables",))
                return sentinel

            def get_columns(self, table_name):
                calls.append(("get_columns", table_name))
                return sentinel

        class StubDataService:
            def __init__(self, database, table_service):
                self.database = database
                self.table_service = table_service

            def get_rows(self, table_name, limit, offset):
                calls.append(("get_rows", table_name, limit, offset))
                return sentinel

            def insert_row(self, table_name, values):
                calls.append(("insert_row", table_name, values))
                return sentinel

            def update_row(self, table_name, row_id, values):
                calls.append(("update_row", table_name, row_id, values))
                return sentinel

            def delete_row(self, table_name, row_id):
                calls.append(("delete_row", table_name, row_id))
                return sentinel

        class StubSQLService:
            def __init__(self, database):
                self.database = database

            def execute_query(self, query, parameters):
                calls.append(("execute_query", query, parameters))
                return sentinel

        class StubDatabase:
            def __init__(self):
                self.closed = False

            def close(self):
                self.closed = True

        stub_db = StubDatabase()
        stub_controller = AppController(stub_db)
        stub_controller.table_service = StubTableService(stub_db)
        stub_controller.data_service = StubDataService(
            stub_db, stub_controller.table_service
        )
        stub_controller.sql_service = StubSQLService(stub_db)

        self.assertIs(stub_controller.list_tables(), sentinel)
        self.assertIs(stub_controller.get_columns("users"), sentinel)
        self.assertIs(stub_controller.get_rows("users", 5, 2), sentinel)
        self.assertIs(stub_controller.get_rows("users"), sentinel)
        self.assertIs(stub_controller.insert_row("users", {"name": "X"}), sentinel)
        self.assertIs(stub_controller.update_row("users", 3, {"name": "Y"}), sentinel)
        self.assertIs(stub_controller.delete_row("users", 3), sentinel)
        self.assertIs(stub_controller.execute_query("SELECT 1", (1,)), sentinel)
        self.assertIs(stub_controller.execute_query("SELECT 1"), sentinel)
        stub_controller.close()

        self.assertEqual(
            calls,
            [
                ("list_tables",),
                ("get_columns", "users"),
                ("get_rows", "users", 5, 2),
                ("get_rows", "users", 100, 0),
                ("insert_row", "users", {"name": "X"}),
                ("update_row", "users", 3, {"name": "Y"}),
                ("delete_row", "users", 3),
                ("execute_query", "SELECT 1", (1,)),
                ("execute_query", "SELECT 1", ()),
            ],
        )
        self.assertTrue(stub_db.closed)


if __name__ == "__main__":
    unittest.main()
