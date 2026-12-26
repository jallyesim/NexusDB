import sqlite3
import tempfile
import unittest
from pathlib import Path

from src.core.database import Database
from src.ui.app import NexusDBApp
from src.ui.views.table_sidebar import TableSidebar


def sidebar_names(sidebar):
    return tuple(
        sidebar.tree.item(iid, "text")
        for iid in sidebar.tree.get_children()
    )


class TestTableSidebarWidget(unittest.TestCase):
    def setUp(self):
        self.app = NexusDBApp()
        self.app.withdraw()
        self.app.update()

    def tearDown(self):
        if not self.app._closed:
            self.app.on_close()

    def test_set_tables(self):
        sidebar = TableSidebar(self.app)

        sidebar.set_tables(["orders", "users"])

        self.assertEqual(sidebar.tree.get_children(), ("table_0", "table_1"))
        self.assertEqual(sidebar_names(sidebar), ("orders", "users"))
        self.assertEqual(sidebar.selected_table(), None)
        self.assertEqual(sidebar.get_table_name("table_0"), "orders")
        self.assertEqual(sidebar.get_table_name("table_1"), "users")
        self.assertFalse(sidebar.message_label.winfo_ismapped())

    def test_set_tables_with_special_characters(self):
        sidebar = TableSidebar(self.app)
        name = "weird 'table'; name"

        sidebar.set_tables([name])

        self.assertEqual(sidebar.tree.get_children(), ("table_0",))
        self.assertEqual(sidebar_names(sidebar), (name,))
        self.assertEqual(sidebar.get_table_name("table_0"), name)

    def test_selected_table_and_callback(self):
        selected = []
        sidebar = TableSidebar(self.app, on_select=selected.append)
        sidebar.set_tables(["orders", "users"])

        sidebar.tree.selection_set("table_1")
        self.app.update()

        self.assertEqual(sidebar.selected_table(), "users")
        self.assertEqual(selected, ["users"])

    def test_set_tables_does_not_trigger_callback(self):
        selected = []
        sidebar = TableSidebar(self.app, on_select=selected.append)

        sidebar.set_tables(["orders", "users"])
        self.app.update()

        self.assertEqual(selected, [])

    def test_set_tables_empty(self):
        sidebar = TableSidebar(self.app)
        sidebar.set_tables(["users"])

        sidebar.set_tables([])

        self.assertEqual(sidebar.tree.get_children(), ())
        self.assertEqual(sidebar_names(sidebar), ())
        self.assertEqual(sidebar.message_var.get(), "Tidak ada tabel")

    def test_show_empty(self):
        sidebar = TableSidebar(self.app)
        sidebar.set_tables(["users"])

        sidebar.show_empty()

        self.assertEqual(sidebar.tree.get_children(), ())
        self.assertEqual(sidebar_names(sidebar), ())
        self.assertEqual(sidebar.get_table_name("table_0"), None)
        self.assertEqual(sidebar.message_var.get(), "Belum ada database")

    def test_show_error(self):
        sidebar = TableSidebar(self.app)
        sidebar.set_tables(["users"])

        sidebar.show_error("Gagal membaca daftar tabel")

        self.assertEqual(sidebar_names(sidebar), ("users",))
        self.assertEqual(sidebar.message_var.get(), "Gagal membaca daftar tabel")


class TestAppTableSidebar(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)

        self.app = NexusDBApp()
        self.app.withdraw()
        self.app.update()

        self.first_path = self.root / "first.sqlite3"
        db = Database(self.first_path, create_if_missing=True)
        db.execute("CREATE TABLE users (id INTEGER PRIMARY KEY)")
        db.execute("CREATE TABLE orders (id INTEGER PRIMARY KEY)")
        db.connect().commit()
        db.close()

    def tearDown(self):
        if not self.app._closed:
            self.app.on_close()
        self.temp_dir.cleanup()

    def test_startup_without_database(self):
        self.assertIsNone(self.app.controller)
        self.assertEqual(self.app.status_var.get(), "Belum ada database")
        self.assertEqual(self.app.sidebar.tree.get_children(), ())
        self.assertEqual(self.app.sidebar.message_var.get(), "Belum ada database")

    def test_open_database_with_tables(self):
        self.app.open_database(self.first_path)

        self.assertEqual(sidebar_names(self.app.sidebar), ("orders", "users"))
        self.assertEqual(self.app.sidebar.tree.item("table_1", "text"), "users")
        self.assertEqual(self.app.selected_table, None)

    def test_create_database_without_tables(self):
        path = self.root / "kosong.sqlite3"
        self.app.create_database(path)

        self.assertEqual(self.app.sidebar.tree.get_children(), ())
        self.assertEqual(self.app.sidebar.message_var.get(), "Tidak ada tabel")
        self.assertEqual(self.app.status_var.get(), f"Database: {path}")

    def test_switch_database_refreshes_sidebar(self):
        self.app.open_database(self.first_path)

        second_path = self.root / "second.sqlite3"
        db = Database(second_path, create_if_missing=True)
        db.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY)")
        db.connect().commit()
        db.close()

        self.app.open_database(second_path)

        self.assertEqual(sidebar_names(self.app.sidebar), ("notes",))
        self.assertEqual(
            self.app.status_var.get(),
            f"Database: {second_path}",
        )

    def test_failed_open_keeps_previous_sidebar(self):
        controller = self.app.open_database(self.first_path)
        fake_path = self.root / "fake.db"
        fake_path.write_text("bukan sqlite", encoding="utf-8")

        with self.assertRaises(sqlite3.DatabaseError):
            self.app.open_database(fake_path)

        self.assertIs(self.app.controller, controller)
        self.assertEqual(sidebar_names(self.app.sidebar), ("orders", "users"))
        self.assertEqual(
            self.app.status_var.get(),
            f"Database: {self.first_path}",
        )

    def test_list_tables_failure_preserves_state(self):
        controller = self.app.open_database(self.first_path)
        controller.list_tables = lambda: (_ for _ in ()).throw(
            sqlite3.OperationalError("gagal membaca sqlite_master")
        )

        self.app.refresh_tables()

        self.assertEqual(sidebar_names(self.app.sidebar), ("orders", "users"))
        self.assertEqual(
            self.app.sidebar.message_var.get(),
            "gagal membaca sqlite_master",
        )
        self.assertIs(self.app.controller, controller)
        self.assertEqual(
            self.app.status_var.get(),
            f"Database: {self.first_path}",
        )
        self.assertEqual(
            controller.database.execute("SELECT 1").fetchone()[0],
            1,
        )

    def test_manual_refresh_after_new_table(self):
        controller = self.app.open_database(self.first_path)
        controller.execute_query("CREATE TABLE logs (id INTEGER PRIMARY KEY)")

        self.assertEqual(sidebar_names(self.app.sidebar), ("orders", "users"))

        self.app.refresh_tables()

        self.assertEqual(
            sidebar_names(self.app.sidebar),
            ("logs", "orders", "users"),
        )


if __name__ == "__main__":
    unittest.main()
