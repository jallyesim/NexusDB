import sqlite3
import tempfile
import unittest
from pathlib import Path
from tkinter import messagebox

from src.core.database import Database
from src.ui import app as app_module
from src.ui.app import NexusDBApp
from src.ui.views.data_viewer import DataViewer
from src.ui.views.insert_dialog import InsertDialog


class TestEditDataViewer(unittest.TestCase):
    def setUp(self):
        self.app = NexusDBApp()
        self.app.withdraw()
        self.app.update()

    def tearDown(self):
        if not self.app._closed:
            self.app.on_close()

    def test_selected_row_uses_raw_values_including_none(self):
        viewer = DataViewer(self.app)
        viewer.display(
            {
                "columns": ["id", "name", "note"],
                "rows": [(1, "Rijal", None)],
                "total_rows": 1,
            }
        )

        self.assertEqual(viewer.tree.item("row_0", "values"), ("1", "Rijal", ""))
        viewer.tree.selection_set("row_0")
        self.assertEqual(
            viewer.selected_row(),
            {"id": 1, "name": "Rijal", "note": None},
        )

    def test_selected_row_none_when_no_selection(self):
        viewer = DataViewer(self.app)
        viewer.display(
            {
                "columns": ["id"],
                "rows": [(1,)],
                "total_rows": 1,
            }
        )

        self.assertIsNone(viewer.selected_row())

    def test_edit_button_states(self):
        viewer = DataViewer(self.app)
        self.assertEqual(str(viewer.edit_button["state"]), "disabled")

        viewer.display(
            {
                "columns": ["id", "name"],
                "rows": [(1, "Rijal")],
                "total_rows": 1,
            }
        )
        self.assertEqual(str(viewer.edit_button["state"]), "disabled")

        viewer.set_edit_enabled(True)
        self.assertEqual(str(viewer.edit_button["state"]), "disabled")

        viewer.tree.selection_set("row_0")
        self.app.update()
        self.assertEqual(str(viewer.edit_button["state"]), "normal")

        viewer.show_error("kesalahan sementara")
        self.assertEqual(str(viewer.edit_button["state"]), "normal")

        viewer.clear()
        self.assertEqual(str(viewer.edit_button["state"]), "disabled")

    def test_display_restores_selection(self):
        viewer = DataViewer(self.app)
        result = {
            "columns": ["id", "name"],
            "rows": [(1, "Rijal"), (2, "Andi")],
            "total_rows": 2,
        }
        viewer.display(result)
        viewer.tree.selection_set("row_1")

        viewer.display(result, selected_iid="row_1")

        self.assertEqual(viewer.tree.selection(), ("row_1",))
        self.assertEqual(viewer.selected_row(), {"id": 2, "name": "Andi"})

        viewer.display(result, selected_iid="row_9")
        self.assertEqual(viewer.tree.selection(), ())


class TestEditDialog(unittest.TestCase):
    def setUp(self):
        self.app = NexusDBApp()
        self.app.withdraw()
        self.app.update()

        self.columns = [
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
                "name": "note",
                "type": "TEXT",
                "notnull": False,
                "default": None,
                "primary_key": False,
            },
        ]

    def tearDown(self):
        if not self.app._closed:
            self.app.on_close()

    def test_prefill_and_hidden_primary_key(self):
        dialog = InsertDialog(
            self.app,
            "users",
            self.columns,
            initial_values={"id": 2, "name": "Andi", "note": None},
        )

        self.assertTrue(dialog.is_edit)
        self.assertEqual(list(dialog.entries), ["name", "note"])
        self.assertEqual(dialog.entries["name"][1].get(), "Andi")
        self.assertEqual(dialog.entries["note"][1].get(), "")
        self.assertEqual(dialog.result, None)
        dialog.destroy()

    def test_changed_values_only_returns_modified_fields(self):
        dialog = InsertDialog(
            self.app,
            "users",
            self.columns,
            initial_values={"id": 2, "name": "Andi", "note": None},
        )

        self.assertEqual(dialog.changed_values(), {})

        dialog.entries["name"][1].set("Rina")
        self.assertEqual(dialog.changed_values(), {"name": "Rina"})

        dialog.entries["note"][1].set("Catatan")
        self.assertEqual(
            dialog.changed_values(),
            {"name": "Rina", "note": "Catatan"},
        )
        dialog.destroy()

    def test_unchanged_null_is_not_sent_and_clearing_sets_none(self):
        dialog = InsertDialog(
            self.app,
            "users",
            self.columns,
            initial_values={"id": 2, "name": "Andi", "note": None},
        )
        dialog.entries["name"][1].set("Rina")

        self.assertEqual(dialog.changed_values(), {"name": "Rina"})

        dialog.entries["name"][1].set("Andi")
        dialog.entries["note"][1].set("")
        self.assertEqual(dialog.changed_values(), {})
        dialog.destroy()

    def test_save_without_changes_gives_empty_dict(self):
        dialog = InsertDialog(
            self.app,
            "users",
            self.columns,
            initial_values={"id": 2, "name": "Andi", "note": None},
        )

        dialog._on_save()

        self.assertEqual(dialog.result, {})

    def test_not_null_validation_still_applies(self):
        dialog = InsertDialog(
            self.app,
            "users",
            self.columns,
            initial_values={"id": 2, "name": "Andi", "note": None},
        )
        dialog.entries["name"][1].set("")

        self.assertFalse(dialog.validate())
        self.assertIn("name", dialog.error_var.get())
        dialog.destroy()

    def test_non_integer_primary_key_hidden_in_edit_mode(self):
        columns = [
            {
                "name": "code",
                "type": "TEXT",
                "notnull": False,
                "default": None,
                "primary_key": True,
            },
            {
                "name": "label",
                "type": "TEXT",
                "notnull": False,
                "default": None,
                "primary_key": False,
            },
        ]
        dialog = InsertDialog(
            self.app,
            "items",
            columns,
            initial_values={"code": "A01", "label": "Alpha"},
        )

        self.assertEqual(list(dialog.entries), ["label"])
        dialog.destroy()


class TestAppEdit(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)

        self.app = NexusDBApp()
        self.app.withdraw()
        self.app.update()

        self.db_path = self.root / "test.sqlite3"
        db = Database(self.db_path, create_if_missing=True)
        db.execute(
            """
            CREATE TABLE users (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                note TEXT
            )
            """
        )
        placeholders = ", ".join("(?, ?)" for _ in range(250))
        db.execute(
            f"INSERT INTO users (name, note) VALUES {placeholders}",
            ("Orang", None) * 250,
        )
        db.connect().commit()
        db.close()

    def tearDown(self):
        if not self.app._closed:
            self.app.on_close()
        self.temp_dir.cleanup()

    def _select_users(self):
        controller = self.app.open_database(self.db_path)
        for iid in self.app.sidebar.tree.get_children():
            if self.app.sidebar.tree.item(iid, "text") == "users":
                self.app.sidebar.tree.selection_set(iid)
                self.app.update()
                return controller
        raise AssertionError("Tabel users tidak ditemukan")

    def _patch_dialog(self, values):
        created = []

        class StubDialog:
            def __init__(self, master, table_name, columns, initial_values=None):
                created.append((table_name, columns, initial_values))
                self.values = values

            def show(self):
                return self.values

        original = app_module.InsertDialog
        app_module.InsertDialog = StubDialog
        return created, original

    def _restore_dialog(self, original):
        app_module.InsertDialog = original

    def test_edit_success_preserves_page_and_selection(self):
        controller = self._select_users()
        self.app.data_viewer._handle_next()
        self.app.data_viewer.tree.selection_set("row_0")
        self.app.update()
        self.assertEqual(self.app.offset, 100)
        self.app.data_viewer.tree.selection_set("row_2")
        self.app.update()

        created, original = self._patch_dialog({"name": "Rina"})
        try:
            self.app.data_viewer._handle_edit()
        finally:
            self._restore_dialog(original)

        self.assertEqual(created[0][0], "users")
        self.assertEqual(created[0][2], {"id": 103, "name": "Orang", "note": None})
        self.assertEqual(self.app.offset, 100)
        self.assertEqual(
            self.app.data_viewer.page_var.get(),
            "Baris 101–200 dari 250",
        )
        self.assertEqual(self.app.data_viewer.tree.selection(), ("row_2",))
        self.assertEqual(
            self.app.data_viewer.selected_row(),
            {"id": 103, "name": "Rina", "note": None},
        )
        self.assertEqual(
            self.app.status_var.get(),
            f"Database: {self.db_path}",
        )
        row = controller.database.execute(
            "SELECT name, note FROM users WHERE id = ?",
            (103,),
        ).fetchone()
        self.assertEqual((row["name"], row["note"]), ("Rina", None))

    def test_special_sql_characters_stored_as_data(self):
        controller = self._select_users()
        self.app.data_viewer.tree.selection_set("row_0")
        self.app.update()
        payload = "'; DROP TABLE users; --"

        created, original = self._patch_dialog({"name": payload})
        try:
            self.app.data_viewer._handle_edit()
        finally:
            self._restore_dialog(original)

        row = controller.database.execute(
            "SELECT name FROM users WHERE id = 1"
        ).fetchone()
        self.assertEqual(row["name"], payload)
        self.assertEqual(controller.list_tables(), ["users"])

    def test_edit_failure_preserves_last_page(self):
        controller = self._select_users()
        self.app.data_viewer._handle_next()
        self.app.data_viewer.tree.selection_set("row_0")
        self.app.update()
        self.assertEqual(self.app.offset, 100)

        original_update = controller.update_row
        controller.update_row = lambda *args: (_ for _ in ()).throw(
            sqlite3.IntegrityError("gagal memperbarui")
        )
        created, original_dialog = self._patch_dialog({"name": "Rina"})
        reported = []
        original_showerror = messagebox.showerror
        messagebox.showerror = lambda *a, **k: reported.append(a)

        try:
            self.app.data_viewer._handle_edit()
        finally:
            controller.update_row = original_update
            self._restore_dialog(original_dialog)
            messagebox.showerror = original_showerror

        self.assertEqual(len(created), 1)
        self.assertEqual(len(reported), 1)
        self.assertEqual(self.app.offset, 100)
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
        self.app.data_viewer.tree.selection_set("row_0")
        self.app.update()

        controller.get_columns = lambda *args: (_ for _ in ()).throw(
            sqlite3.OperationalError("gagal metadata")
        )
        reported = []
        original_showerror = messagebox.showerror
        messagebox.showerror = lambda *a, **k: reported.append(a)

        try:
            self.app.data_viewer._handle_edit()
        finally:
            messagebox.showerror = original_showerror

        self.assertEqual(len(reported), 1)
        self.assertEqual(
            self.app.data_viewer.page_var.get(),
            "Baris 1–100 dari 250",
        )
        self.assertEqual(
            self.app.data_viewer.selected_row()["id"],
            1,
        )

    def test_affected_zero_reports_missing_row_and_reloads(self):
        controller = self._select_users()
        self.app.data_viewer.tree.selection_set("row_0")
        self.app.update()

        controller.update_row = lambda *args: 0
        created, original_dialog = self._patch_dialog({"name": "Rina"})
        reported = []
        original_showerror = messagebox.showerror
        messagebox.showerror = lambda *a, **k: reported.append(a)

        try:
            self.app.data_viewer._handle_edit()
        finally:
            self._restore_dialog(original_dialog)
            messagebox.showerror = original_showerror

        self.assertEqual(len(reported), 1)
        self.assertIn("tidak ditemukan", str(reported[0][1]))
        self.assertEqual(self.app.data_viewer.tree.selection(), ())
        self.assertEqual(
            self.app.data_viewer.page_var.get(),
            "Baris 1–100 dari 250",
        )

    def test_unsupported_table_types_disable_edit_button(self):
        cases = (
            ("no_pk", "CREATE TABLE no_pk (name TEXT)"),
            (
                "composite",
                "CREATE TABLE composite ("
                "a INTEGER NOT NULL, b INTEGER NOT NULL, "
                "note TEXT, PRIMARY KEY (a, b))",
            ),
            (
                "text_pk",
                "CREATE TABLE text_pk (code TEXT PRIMARY KEY, label TEXT)",
            ),
            (
                "int_pk",
                "CREATE TABLE int_pk (id INT PRIMARY KEY, label TEXT)",
            ),
        )
        for name, ddl in cases:
            with self.subTest(table=name):
                path = self.root / f"{name}.sqlite3"
                db = Database(path, create_if_missing=True)
                db.execute(ddl)
                db.connect().commit()
                db.close()

                self.app.open_database(path)
                self.assertEqual(
                    str(self.app.data_viewer.edit_button["state"]),
                    "disabled",
                )
                self.assertFalse(
                    self.app._is_editable(
                        self.app.controller.get_columns(name)
                    )
                )

    def test_no_changes_does_not_call_update_row(self):
        controller = self._select_users()
        self.app.data_viewer.tree.selection_set("row_0")
        self.app.update()

        calls = []
        controller.update_row = lambda *args: (
            calls.append(args),
            1,
        )[1]
        created, original = self._patch_dialog({})
        try:
            self.app.data_viewer._handle_edit()
        finally:
            self._restore_dialog(original)

        self.assertEqual(len(created), 1)
        self.assertEqual(calls, [])
        self.assertEqual(self.app.total_rows, 250)

    def test_cancel_does_not_call_update_row(self):
        controller = self._select_users()
        self.app.data_viewer.tree.selection_set("row_0")
        self.app.update()

        calls = []
        controller.update_row = lambda *args: (
            calls.append(args),
            1,
        )[1]
        created, original = self._patch_dialog(None)
        try:
            self.app.data_viewer._handle_edit()
        finally:
            self._restore_dialog(original)

        self.assertEqual(len(created), 1)
        self.assertEqual(calls, [])
        self.assertEqual(self.app.total_rows, 250)


if __name__ == "__main__":
    unittest.main()
