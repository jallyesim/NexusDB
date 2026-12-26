import sqlite3
import tempfile
import unittest
from pathlib import Path
from tkinter import messagebox

from src.core.database import Database
from src.ui import app as app_module
from src.ui.app import NexusDBApp
from src.ui.views.insert_dialog import InsertDialog


class TestInsertDialog(unittest.TestCase):
    def setUp(self):
        self.app = NexusDBApp()
        self.app.withdraw()
        self.app.update()

    def tearDown(self):
        if not self.app._closed:
            self.app.on_close()

    def _columns(self, *specs):
        return [
            {
                "name": name,
                "type": column_type,
                "notnull": notnull,
                "default": default,
                "primary_key": primary_key,
            }
            for name, column_type, notnull, default, primary_key in specs
        ]

    def test_auto_integer_primary_key_is_hidden(self):
        columns = self._columns(
            ("id", "INTEGER", False, None, True),
            ("name", "TEXT", True, None, False),
        )
        dialog = InsertDialog(self.app, "users", columns)

        self.assertEqual(dialog.auto_primary_key, "id")
        self.assertEqual(list(dialog.entries), ["name"])
        self.assertEqual(dialog.required, {"name"})
        dialog.destroy()

    def test_text_primary_key_is_required_and_visible(self):
        columns = self._columns(
            ("code", "TEXT", False, None, True),
            ("label", "TEXT", False, None, False),
        )
        dialog = InsertDialog(self.app, "items", columns)

        self.assertIsNone(dialog.auto_primary_key)
        self.assertEqual(list(dialog.entries), ["code", "label"])
        self.assertEqual(dialog.required, {"code"})

        self.assertFalse(dialog.validate())
        self.assertIn("code", dialog.error_var.get())

        dialog.entries["code"][1].set("A01")
        self.assertTrue(dialog.validate())
        self.assertEqual(dialog.collect_values(), {"code": "A01"})
        dialog.destroy()

    def test_composite_primary_key_columns_are_visible_and_required(self):
        columns = self._columns(
            ("group_id", "INTEGER", True, None, True),
            ("user_id", "INTEGER", True, None, True),
            ("role", "TEXT", False, None, False),
        )
        dialog = InsertDialog(self.app, "memberships", columns)

        self.assertIsNone(dialog.auto_primary_key)
        self.assertEqual(list(dialog.entries), ["group_id", "user_id", "role"])
        self.assertEqual(dialog.required, {"group_id", "user_id"})
        dialog.destroy()

    def test_int_type_primary_key_is_not_auto_hidden(self):
        columns = self._columns(
            ("id", "INT", False, None, True),
            ("name", "TEXT", False, None, False),
        )
        dialog = InsertDialog(self.app, "items", columns)

        self.assertIsNone(dialog.auto_primary_key)
        self.assertIn("id", dialog.entries)
        self.assertEqual(dialog.required, {"id"})
        dialog.destroy()

    def test_not_null_without_default_is_required(self):
        columns = self._columns(
            ("id", "INTEGER", False, None, True),
            ("name", "TEXT", True, None, False),
            ("note", "TEXT", False, None, False),
        )
        dialog = InsertDialog(self.app, "users", columns)

        self.assertFalse(dialog.validate())
        self.assertIn("name", dialog.error_var.get())

        dialog.entries["name"][1].set("Rijal")
        self.assertTrue(dialog.validate())
        self.assertEqual(dialog.collect_values(), {"name": "Rijal"})
        dialog.destroy()

    def test_nullable_and_default_columns_may_be_empty(self):
        columns = self._columns(
            ("id", "INTEGER", False, None, True),
            ("code", "TEXT", False, None, False),
            ("status", "TEXT", True, "'aktif'", False),
            ("note", "TEXT", False, None, False),
        )
        dialog = InsertDialog(self.app, "items", columns)

        self.assertEqual(dialog.required, set())
        dialog.entries["code"][1].set("A01")
        self.assertTrue(dialog.validate())
        self.assertEqual(dialog.collect_values(), {"code": "A01"})
        dialog.destroy()

    def test_all_fields_empty_is_rejected(self):
        columns = self._columns(
            ("id", "INTEGER", False, None, True),
            ("note", "TEXT", False, None, False),
        )
        dialog = InsertDialog(self.app, "items", columns)

        self.assertFalse(dialog.validate())
        self.assertEqual(dialog.error_var.get(), "Isi minimal satu kolom.")
        self.assertEqual(dialog.collect_values(), {})
        dialog.destroy()

    def test_save_and_cancel(self):
        columns = self._columns(
            ("id", "INTEGER", False, None, True),
            ("name", "TEXT", True, None, False),
        )

        saved = InsertDialog(self.app, "users", columns)
        saved.entries["name"][1].set("Citra")
        saved._on_save()
        self.assertEqual(saved.result, {"name": "Citra"})

        cancelled = InsertDialog(self.app, "users", columns)
        cancelled.entries["name"][1].set("Citra")
        cancelled._on_cancel()
        self.assertIsNone(cancelled.result)

    def test_modal_lifecycle_grab_only_during_show(self):
        visible_root = NexusDBApp()
        visible_root.update()

        columns = self._columns(
            ("id", "INTEGER", False, None, True),
            ("name", "TEXT", True, None, False),
        )
        dialog = InsertDialog(visible_root, "users", columns)
        try:
            self.assertEqual(dialog.grab_current(), None)
            visible_root.after(20, dialog._on_cancel)
            result = dialog.show()
            self.assertIsNone(result)
            self.assertFalse(dialog.winfo_exists())
        finally:
            if not visible_root._closed:
                visible_root.on_close()


class TestAppInsert(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)

        self.app = NexusDBApp()
        self.app.withdraw()
        self.app.update()

        self.db_path = self.root / "test.sqlite3"
        db = Database(self.db_path, create_if_missing=True)
        db.execute(
            "CREATE TABLE users ("
            "id INTEGER PRIMARY KEY, "
            "name TEXT NOT NULL, "
            "status TEXT DEFAULT 'aktif', "
            "note TEXT)"
        )
        db.execute(
            "INSERT INTO users (name) VALUES " + ", ".join(["(?)"] * 250),
            ("Orang",) * 250,
        )
        db.connect().commit()
        db.close()

    def tearDown(self):
        if not self.app._closed:
            self.app.on_close()
        self.temp_dir.cleanup()

    def _select_users(self):
        self.app.open_database(self.db_path)
        for iid in self.app.sidebar.tree.get_children():
            if self.app.sidebar.tree.item(iid, "text") == "users":
                self.app.sidebar.tree.selection_set(iid)
                self.app.update()
                return self.app.controller
        raise AssertionError("Tabel users tidak ditemukan")

    def _patch_dialog(self, values):
        created = []

        class StubDialog:
            def __init__(self, master, table_name, columns):
                created.append((table_name, columns))
                self.values = values

            def show(self):
                return self.values

        original = app_module.InsertDialog
        app_module.InsertDialog = StubDialog
        return created, original

    def _restore_dialog(self, original):
        app_module.InsertDialog = original

    def test_insert_button_states(self):
        self.assertEqual(
            str(self.app.data_viewer.insert_button["state"]),
            "disabled",
        )

        self._select_users()
        self.assertEqual(
            str(self.app.data_viewer.insert_button["state"]),
            "normal",
        )

        self.app.data_viewer.show_error("kesalahan sementara")
        self.assertEqual(
            str(self.app.data_viewer.insert_button["state"]),
            "normal",
        )
        self.assertEqual(
            self.app.data_viewer.page_var.get(),
            "Baris 1–100 dari 250",
        )

        self.app.data_viewer.clear()
        self.assertEqual(
            str(self.app.data_viewer.insert_button["state"]),
            "disabled",
        )

    def test_insert_button_enabled_for_empty_table_with_columns(self):
        path = self.root / "kosong.sqlite3"
        db = Database(path, create_if_missing=True)
        db.execute("CREATE TABLE logs (id INTEGER PRIMARY KEY, msg TEXT)")
        db.connect().commit()
        db.close()

        self.app.open_database(path)
        self.app.load_rows("logs", offset=0, switch_table=True)

        self.assertEqual(
            tuple(self.app.data_viewer.tree["columns"]),
            ("id", "msg"),
        )
        self.assertEqual(
            str(self.app.data_viewer.insert_button["state"]),
            "normal",
        )

    def test_insert_success_updates_view_and_pagination(self):
        self._select_users()
        self.app.data_viewer._handle_next()
        self.app.data_viewer._handle_next()
        self.assertEqual(self.app.offset, 200)

        created, original = self._patch_dialog({"name": "Citra"})
        try:
            self.app.data_viewer._handle_insert()
        finally:
            self._restore_dialog(original)

        self.assertEqual(created[0][0], "users")
        self.assertEqual(created[0][1][0]["name"], "id")
        self.assertEqual(self.app.total_rows, 251)
        self.assertEqual(
            self.app.data_viewer.page_var.get(),
            "Baris 201–251 dari 251",
        )
        self.assertEqual(
            self.app.status_var.get(),
            f"Database: {self.db_path}",
        )

        rows = self.app.controller.database.execute(
            "SELECT id, name, status, note FROM users WHERE name = ?",
            ("Citra",),
        ).fetchall()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["name"], "Citra")
        self.assertEqual(rows[0]["status"], "aktif")
        self.assertIsNone(rows[0]["note"])

    def test_insert_failure_preserves_last_page(self):
        controller = self._select_users()
        self.app.data_viewer._handle_next()
        self.assertEqual(self.app.offset, 100)
        self.assertEqual(
            self.app.data_viewer.page_var.get(),
            "Baris 101–200 dari 250",
        )

        original_insert = controller.insert_row
        controller.insert_row = lambda *args: (_ for _ in ()).throw(
            sqlite3.IntegrityError("NOT NULL constraint failed")
        )
        created, original_dialog = self._patch_dialog({"name": "Citra"})
        reported = []
        original_showerror = messagebox.showerror
        messagebox.showerror = lambda *a, **k: reported.append(a)

        try:
            self.app.data_viewer._handle_insert()
        finally:
            controller.insert_row = original_insert
            self._restore_dialog(original_dialog)
            messagebox.showerror = original_showerror

        self.assertEqual(len(reported), 1)
        self.assertEqual(self.app.offset, 100)
        self.assertEqual(self.app.total_rows, 250)
        self.assertEqual(
            self.app.data_viewer.page_var.get(),
            "Baris 101–200 dari 250",
        )
        self.assertEqual(len(self.app.data_viewer.tree.get_children()), 100)
        self.assertEqual(
            self.app.status_var.get(),
            f"Database: {self.db_path}",
        )

    def test_get_columns_failure_preserves_view(self):
        controller = self._select_users()
        controller.get_columns = lambda *args: (_ for _ in ()).throw(
            sqlite3.OperationalError("gagal membaca metadata")
        )
        reported = []
        original_showerror = messagebox.showerror
        messagebox.showerror = lambda *a, **k: reported.append(a)

        try:
            self.app.data_viewer._handle_insert()
        finally:
            messagebox.showerror = original_showerror

        self.assertEqual(len(reported), 1)
        self.assertEqual(self.app.selected_table, "users")
        self.assertEqual(
            self.app.data_viewer.page_var.get(),
            "Baris 1–100 dari 250",
        )
        self.assertEqual(len(self.app.data_viewer.tree.get_children()), 100)

    def test_cancel_does_not_call_insert_row(self):
        controller = self._select_users()
        calls = []
        controller.insert_row = lambda *args: (
            calls.append(args),
            {"name": "Citra"},
        )[1]

        created, original = self._patch_dialog(None)
        try:
            self.app.data_viewer._handle_insert()
        finally:
            self._restore_dialog(original)

        self.assertEqual(len(created), 1)
        self.assertEqual(calls, [])
        self.assertEqual(self.app.total_rows, 250)
        self.assertEqual(
            self.app.data_viewer.page_var.get(),
            "Baris 1–100 dari 250",
        )

    def test_unexpected_insert_exception_is_handled_without_reload(self):
        controller = self._select_users()
        get_rows_calls = []
        original_get_rows = controller.get_rows
        controller.get_rows = lambda *args: (
            get_rows_calls.append(args),
            original_get_rows(*args),
        )[1]

        controller.insert_row = lambda *args: (_ for _ in ()).throw(
            RuntimeError("kesalahan tak terduga")
        )
        created, original_dialog = self._patch_dialog({"name": "Citra"})
        reported = []
        original_showerror = messagebox.showerror
        messagebox.showerror = lambda *a, **k: reported.append(a)

        try:
            self.app.data_viewer._handle_insert()
        finally:
            self._restore_dialog(original_dialog)
            messagebox.showerror = original_showerror

        self.assertEqual(len(created), 1)
        self.assertEqual(len(reported), 1)
        self.assertIn("kesalahan tak terduga", str(reported[0][1]))
        self.assertEqual(get_rows_calls, [])
        self.assertEqual(self.app.total_rows, 250)
        self.assertEqual(
            self.app.data_viewer.page_var.get(),
            "Baris 1–100 dari 250",
        )
        self.assertEqual(len(self.app.data_viewer.tree.get_children()), 100)

    def test_special_sql_characters_stored_as_data(self):
        self._select_users()
        payload = "'; DROP TABLE users; --"

        created, original = self._patch_dialog({"name": payload})
        try:
            self.app.data_viewer._handle_insert()
        finally:
            self._restore_dialog(original)

        rows = self.app.controller.database.execute(
            "SELECT name FROM users WHERE name = ?",
            (payload,),
        ).fetchall()
        self.assertEqual([row["name"] for row in rows], [payload])
        self.assertEqual(self.app.controller.list_tables(), ["users"])


if __name__ == "__main__":
    unittest.main()
