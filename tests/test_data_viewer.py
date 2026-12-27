import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from src.core.database import Database
from src.ui.app import NexusDBApp
from src.ui.views.data_viewer import DataViewer


def sidebar_names(sidebar):
    return tuple(
        sidebar.tree.item(iid, "text")
        for iid in sidebar.tree.get_children()
    )


class TestDataViewerWidget(unittest.TestCase):
    def setUp(self):
        self.app = NexusDBApp()
        self.app.withdraw()
        self.app.update()

    def tearDown(self):
        if not self.app._closed:
            self.app.on_close()

    def test_display_columns_and_rows(self):
        viewer = DataViewer(self.app)
        viewer.display(
            {
                "columns": ["id", "name"],
                "rows": [(1, "Rijal"), (2, None)],
                "total_rows": 2,
            }
        )

        self.assertEqual(tuple(viewer.tree["columns"]), ("id", "name"))
        self.assertEqual(
            viewer.tree.heading("id", "text"),
            "id",
        )
        self.assertEqual(viewer.tree.get_children(), ("row_0", "row_1"))
        self.assertEqual(viewer.tree.item("row_0", "values"), ("1", "Rijal"))
        self.assertEqual(viewer.tree.item("row_1", "values"), ("2", ""))
        self.assertEqual(viewer.page_var.get(), "Baris 1–2 dari 2")
        self.assertEqual(str(viewer.prev_button["state"]), "disabled")
        self.assertEqual(str(viewer.next_button["state"]), "disabled")

    def test_display_empty_table_keeps_headings(self):
        viewer = DataViewer(self.app)
        viewer.display(
            {
                "columns": ["id", "name"],
                "rows": [],
                "total_rows": 0,
            }
        )

        self.assertEqual(tuple(viewer.tree["columns"]), ("id", "name"))
        self.assertEqual(viewer.tree.get_children(), ())
        self.assertEqual(
            viewer.message_var.get(),
            "Tidak ada data pada tabel ini",
        )
        self.assertEqual(viewer.page_var.get(), "0 baris")
        self.assertEqual(str(viewer.prev_button["state"]), "disabled")
        self.assertEqual(str(viewer.next_button["state"]), "disabled")

    def test_display_does_not_accumulate_columns(self):
        viewer = DataViewer(self.app)
        viewer.display(
            {
                "columns": ["id", "name"],
                "rows": [(1, "Rijal")],
                "total_rows": 1,
            }
        )
        viewer.display(
            {
                "columns": ["kode", "deskripsi", "aktif"],
                "rows": [("A", "Alpha", 1)],
                "total_rows": 1,
            }
        )

        self.assertEqual(
            tuple(viewer.tree["columns"]),
            ("kode", "deskripsi", "aktif"),
        )
        self.assertEqual(
            viewer.tree.item("row_0", "values"),
            ("A", "Alpha", "1"),
        )

    def test_clear_and_show_error(self):
        viewer = DataViewer(self.app)
        viewer.display(
            {
                "columns": ["id"],
                "rows": [(1,)],
                "total_rows": 1,
            }
        )
        viewer.show_error("gagal memuat")

        self.assertEqual(viewer.tree.get_children(), ("row_0",))
        self.assertEqual(viewer.message_var.get(), "gagal memuat")

        viewer.clear()

        self.assertIn(viewer.tree["columns"], ("", ()))
        self.assertEqual(viewer.tree.get_children(), ())
        self.assertEqual(viewer.page_var.get(), "")

    def test_delete_button_tracks_permission_and_selection(self):
        viewer = DataViewer(self.app, on_delete=lambda: None)
        viewer.display(
            {"columns": ["id"], "rows": [(1,)], "total_rows": 1}
        )

        self.assertEqual(str(viewer.delete_button["state"]), "disabled")

        viewer.set_delete_enabled(True)
        viewer.tree.selection_set("row_0")
        self.app.update()
        self.assertEqual(str(viewer.delete_button["state"]), "normal")

        viewer.tree.selection_remove("row_0")
        self.app.update()
        self.assertEqual(str(viewer.delete_button["state"]), "disabled")

    def test_delete_button_is_disabled_after_clear_and_empty_display(self):
        viewer = DataViewer(self.app)
        viewer.display(
            {"columns": ["id"], "rows": [(1,)], "total_rows": 1}
        )
        viewer.set_delete_enabled(True)
        viewer.tree.selection_set("row_0")
        self.app.update()
        self.assertEqual(str(viewer.delete_button["state"]), "normal")

        viewer.clear()
        self.assertEqual(str(viewer.delete_button["state"]), "disabled")

        viewer.display(
            {"columns": ["id"], "rows": [(1,)], "total_rows": 1}
        )
        viewer.set_delete_enabled(True)
        viewer.tree.selection_set("row_0")
        self.app.update()
        viewer.display({"columns": ["id"], "rows": [], "total_rows": 0})
        self.app.update()
        self.assertEqual(str(viewer.delete_button["state"]), "disabled")

    def test_display_refresh_disables_delete_button_without_selection(self):
        viewer = DataViewer(self.app)
        viewer.display(
            {"columns": ["id"], "rows": [(1,)], "total_rows": 1}
        )
        viewer.set_delete_enabled(True)
        viewer.tree.selection_set("row_0")
        self.app.update()
        self.assertEqual(str(viewer.delete_button["state"]), "normal")

        viewer.display(
            {"columns": ["id"], "rows": [(2,)], "total_rows": 1}
        )

        self.assertEqual(str(viewer.delete_button["state"]), "disabled")

    def test_delete_callback_requires_selected_row(self):
        calls = []
        viewer = DataViewer(self.app, on_delete=lambda: calls.append(True))
        viewer.display(
            {"columns": ["id"], "rows": [(1,)], "total_rows": 1}
        )

        viewer._handle_delete()
        self.assertEqual(calls, [])

        viewer.tree.selection_set("row_0")
        viewer._handle_delete()
        self.assertEqual(calls, [True])


class TestAppDataViewer(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)

        self.app = NexusDBApp()
        self.app.withdraw()
        self.app.update()

        self.first_path = self.root / "first.sqlite3"
        db = Database(self.first_path, create_if_missing=True)
        db.execute(
            "CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT)"
        )
        db.execute(
            "CREATE TABLE logs (kode TEXT, deskripsi TEXT, aktif INTEGER)"
        )
        placeholders = ", ".join("(?)" for _ in range(250))
        db.execute(
            f"INSERT INTO users (name) VALUES {placeholders}",
            ("Orang",) * 250,
        )
        db.connect().commit()
        db.close()

    def tearDown(self):
        if not self.app._closed:
            self.app.on_close()
        self.temp_dir.cleanup()

    def _select_table_by_name(self, name):
        for iid in self.app.sidebar.tree.get_children():
            if self.app.sidebar.tree.item(iid, "text") == name:
                self.app.sidebar.tree.selection_set(iid)
                self.app.update()
                return iid
        raise AssertionError(f"Tabel tidak ditemukan di sidebar: {name}")

    def _select_row(self, index=0):
        iid = f"row_{index}"
        self.app.data_viewer.tree.selection_set(iid)
        self.app.update()
        return iid

    def test_delete_cancel_leaves_database_unchanged(self):
        controller = self.app.open_database(self.first_path)
        self._select_table_by_name("users")
        self._select_row()

        with patch("src.ui.app.messagebox.askyesno", return_value=False) as confirm:
            with patch.object(controller, "delete_row", wraps=controller.delete_row) as delete:
                self.app._on_delete()

        confirm.assert_called_once()
        delete.assert_not_called()
        self.assertEqual(controller.get_rows("users", 100, 0)["total_rows"], 250)

    def test_delete_confirmation_uses_selected_primary_key(self):
        controller = self.app.open_database(self.first_path)
        self._select_table_by_name("users")
        self._select_row(1)

        with patch("src.ui.app.messagebox.askyesno", return_value=True):
            self.app._on_delete()

        self.assertEqual(controller.get_rows("users", 100, 0)["total_rows"], 249)
        self.assertEqual(controller.get_rows("users", 100, 0)["rows"][1][0], 3)
        self.assertEqual(str(self.app.data_viewer.delete_button["state"]), "disabled")

    def test_delete_exception_shows_error_and_keeps_row(self):
        controller = self.app.open_database(self.first_path)
        self._select_table_by_name("users")
        self._select_row()
        controller.delete_row = lambda *_args: (_ for _ in ()).throw(
            sqlite3.OperationalError("delete gagal")
        )

        with patch("src.ui.app.messagebox.askyesno", return_value=True):
            with patch.object(self.app, "_show_error") as show_error:
                self.app._on_delete()

        show_error.assert_called_once()
        self.assertIn("delete gagal", str(show_error.call_args.args[0]))
        self.assertEqual(controller.data_service.get_rows("users")["total_rows"], 250)

    def test_delete_zero_affected_shows_error_and_refreshes(self):
        controller = self.app.open_database(self.first_path)
        self._select_table_by_name("users")
        self._select_row()
        controller.delete_row = lambda *_args: 0

        with patch("src.ui.app.messagebox.askyesno", return_value=True):
            with patch.object(self.app, "_show_error") as show_error:
                self.app._on_delete()

        show_error.assert_called_once()
        self.assertEqual(str(show_error.call_args.args[0]), "Baris tidak ditemukan.")
        self.assertEqual(self.app.data_viewer.tree.get_children()[0], "row_0")
        self.assertEqual(controller.data_service.get_rows("users")["total_rows"], 250)

    def test_delete_last_row_on_page_moves_to_previous_valid_page(self):
        controller = self.app.open_database(self.first_path)
        controller.execute_query("DELETE FROM users WHERE id > 201")
        self._select_table_by_name("users")

        self.app.data_viewer._handle_next()
        self.app.data_viewer._handle_next()
        self.assertEqual(self.app.offset, 200)
        self.assertEqual(self.app.data_viewer.tree.get_children(), ("row_0",))
        self._select_row()

        with patch("src.ui.app.messagebox.askyesno", return_value=True):
            self.app._on_delete()

        self.assertEqual(self.app.offset, 100)
        self.assertEqual(self.app.total_rows, 200)
        self.assertEqual(self.app.data_viewer.page_var.get(), "Baris 101–200 dari 200")
        self.assertEqual(str(self.app.data_viewer.prev_button["state"]), "normal")
        self.assertEqual(str(self.app.data_viewer.next_button["state"]), "disabled")

    def test_startup_state_without_database(self):
        self.assertIn(self.app.data_viewer.tree["columns"], ("", ()))
        self.assertEqual(self.app.data_viewer.tree.get_children(), ())
        self.assertEqual(
            self.app.data_viewer.message_var.get(),
            "Pilih tabel untuk melihat data",
        )
        self.assertEqual(
            str(self.app.data_viewer.prev_button["state"]),
            "disabled",
        )
        self.assertEqual(
            str(self.app.data_viewer.next_button["state"]),
            "disabled",
        )

    def test_select_table_loads_rows(self):
        self.app.open_database(self.first_path)
        db = Database(self.first_path)
        db.execute("INSERT INTO users (name) VALUES (?)", ("Rijal",))
        db.connect().commit()
        db.close()

        self._select_table_by_name("users")

        self.assertEqual(self.app.selected_table, "users")
        self.assertEqual(self.app.offset, 0)
        self.assertEqual(
            tuple(self.app.data_viewer.tree["columns"]),
            ("id", "name"),
        )
        self.assertEqual(len(self.app.data_viewer.tree.get_children()), 100)
        self.assertEqual(
            self.app.data_viewer.page_var.get(),
            "Baris 1–100 dari 251",
        )
        self.assertEqual(
            str(self.app.data_viewer.prev_button["state"]),
            "disabled",
        )
        self.assertEqual(
            str(self.app.data_viewer.next_button["state"]),
            "normal",
        )

    def test_select_table_with_special_name(self):
        path = self.root / "special.sqlite3"
        name = "weird 'table'; name"
        db = Database(path, create_if_missing=True)
        db.execute(f'CREATE TABLE "{name.replace(chr(34), chr(34) * 2)}" '
                   "(id INTEGER PRIMARY KEY, note TEXT)")
        db.execute(
            f'INSERT INTO "{name.replace(chr(34), chr(34) * 2)}" (note) VALUES (?)',
            ("aman",),
        )
        db.connect().commit()
        db.close()

        self.app.open_database(path)
        self._select_table_by_name(name)

        self.assertEqual(self.app.selected_table, name)
        self.assertEqual(self.app.data_viewer.tree.get_children(), ("row_0",))
        self.assertEqual(
            self.app.data_viewer.tree.item("row_0", "values"),
            ("1", "aman"),
        )

    def test_switch_table_clears_previous_columns(self):
        self.app.open_database(self.first_path)
        self._select_table_by_name("users")

        self._select_table_by_name("logs")

        self.assertEqual(
            tuple(self.app.data_viewer.tree["columns"]),
            ("kode", "deskripsi", "aktif"),
        )
        self.assertEqual(self.app.data_viewer.tree.get_children(), ())
        self.assertEqual(self.app.offset, 0)
        self.assertEqual(
            self.app.data_viewer.message_var.get(),
            "Tidak ada data pada tabel ini",
        )

    def test_pagination_next_and_prev(self):
        self.app.open_database(self.first_path)
        self._select_table_by_name("users")

        self.app.data_viewer._handle_next()
        self.assertEqual(self.app.offset, 100)
        self.assertEqual(
            self.app.data_viewer.page_var.get(),
            "Baris 101–200 dari 250",
        )
        self.assertEqual(
            str(self.app.data_viewer.prev_button["state"]),
            "normal",
        )

        self.app.data_viewer._handle_next()
        self.assertEqual(self.app.offset, 200)
        self.assertEqual(
            self.app.data_viewer.page_var.get(),
            "Baris 201–250 dari 250",
        )
        self.assertEqual(
            str(self.app.data_viewer.next_button["state"]),
            "disabled",
        )

        self.app.data_viewer._handle_prev()
        self.assertEqual(self.app.offset, 100)
        self.assertEqual(
            self.app.data_viewer.page_var.get(),
            "Baris 101–200 dari 250",
        )

    def test_switch_database_clears_viewer_and_old_tables(self):
        self.app.open_database(self.first_path)
        self._select_table_by_name("users")

        second_path = self.root / "second.sqlite3"
        db = Database(second_path, create_if_missing=True)
        db.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY, body TEXT)")
        db.execute("INSERT INTO notes (body) VALUES (?)", ("Halo",))
        db.connect().commit()
        db.close()

        self.app.open_database(second_path)

        self.assertIsNone(self.app.selected_table)
        self.assertEqual(self.app.offset, 0)
        self.assertIn(self.app.data_viewer.tree["columns"], ("", ()))
        self.assertEqual(self.app.data_viewer.tree.get_children(), ())
        self.assertEqual(sidebar_names(self.app.sidebar), ("notes",))
        self.assertEqual(
            self.app.status_var.get(),
            f"Database: {second_path}",
        )

    def test_failed_next_page_keeps_last_successful_page(self):
        controller = self.app.open_database(self.first_path)
        self._select_table_by_name("users")

        def fail_on_second_page(table_name, limit, offset):
            if offset > 0:
                raise sqlite3.OperationalError("gagal memuat halaman")
            return controller.data_service.get_rows(table_name, limit, offset)

        controller.get_rows = fail_on_second_page

        self.app.data_viewer._handle_next()

        self.assertEqual(self.app.offset, 0)
        self.assertEqual(
            self.app.data_viewer.page_var.get(),
            "Baris 1–100 dari 250",
        )
        self.assertEqual(len(self.app.data_viewer.tree.get_children()), 100)
        self.assertEqual(
            self.app.data_viewer.message_var.get(),
            "gagal memuat halaman",
        )
        self.assertEqual(
            self.app.status_var.get(),
            f"Database: {self.first_path}",
        )

    def test_failed_new_table_does_not_show_previous_data(self):
        controller = self.app.open_database(self.first_path)
        self._select_table_by_name("users")

        controller.get_rows = lambda *args: (_ for _ in ()).throw(
            sqlite3.OperationalError("gagal memuat tabel baru")
        )

        self.app.load_rows("logs", offset=0, switch_table=True)

        self.assertIn(self.app.data_viewer.tree["columns"], ("", ()))
        self.assertEqual(self.app.data_viewer.tree.get_children(), ())
        self.assertEqual(
            self.app.data_viewer.message_var.get(),
            "gagal memuat tabel baru",
        )
        self.assertEqual(
            self.app.status_var.get(),
            f"Database: {self.first_path}",
        )

    def test_failed_new_table_updates_state_and_pagination_cannot_revive_old_table(self):
        controller = self.app.open_database(self.first_path)
        self._select_table_by_name("users")

        controller.get_rows = lambda *args: (_ for _ in ()).throw(
            sqlite3.OperationalError("gagal memuat tabel baru")
        )

        self.app.load_rows("logs", offset=0, switch_table=True)

        self.assertEqual(self.app.selected_table, "logs")
        self.assertEqual(self.app.offset, 0)
        self.assertEqual(self.app.total_rows, 0)
        self.assertEqual(
            self.app.data_viewer.message_var.get(),
            "gagal memuat tabel baru",
        )

        calls = []
        controller.get_rows = lambda *args: (
            calls.append(args),
            controller.data_service.get_rows(*args),
        )[1]

        self.app.data_viewer._handle_next()
        self.app.data_viewer._handle_prev()

        self.assertEqual(calls, [])
        self.assertIn(self.app.data_viewer.tree["columns"], ("", ()))
        self.assertEqual(self.app.data_viewer.tree.get_children(), ())

    def test_shrinking_total_rows_restores_last_valid_page(self):
        controller = self.app.open_database(self.first_path)
        self._select_table_by_name("users")
        self.app.data_viewer._handle_next()
        self.app.data_viewer._handle_next()
        self.assertEqual(self.app.offset, 200)

        controller.execute_query("DELETE FROM users WHERE id > 50")

        self.app.load_rows("users", offset=200)

        self.assertEqual(self.app.offset, 0)
        self.assertEqual(self.app.total_rows, 50)
        self.assertEqual(
            self.app.data_viewer.page_var.get(),
            "Baris 1–50 dari 50",
        )
        self.assertEqual(len(self.app.data_viewer.tree.get_children()), 50)
        self.assertEqual(
            str(self.app.data_viewer.next_button["state"]),
            "disabled",
        )

    def test_double_shrink_during_recovery_renders_valid_range(self):
        controller = self.app.open_database(self.first_path)
        self._select_table_by_name("users")
        self.app.data_viewer._handle_next()
        self.app.data_viewer._handle_next()
        self.assertEqual(self.app.offset, 200)

        calls = []
        real_get_rows = controller.data_service.get_rows

        def shrinking_get_rows(table_name, limit, offset):
            calls.append(offset)
            if offset == 200:
                return {
                    "columns": ["id", "name"],
                    "rows": [],
                    "total_rows": 150,
                }
            if offset == 100:
                return {
                    "columns": ["id", "name"],
                    "rows": [],
                    "total_rows": 50,
                }
            if offset == 0:
                return {
                    "columns": ["id", "name"],
                    "rows": [(index, "A") for index in range(1, 51)],
                    "total_rows": 50,
                }
            return real_get_rows(table_name, limit, offset)

        controller.get_rows = shrinking_get_rows

        self.app.load_rows("users", offset=200)

        self.assertEqual(calls, [200, 100, 0])
        self.assertEqual(self.app.offset, 0)
        self.assertEqual(self.app.total_rows, 50)
        self.assertEqual(
            self.app.data_viewer.page_var.get(),
            "Baris 1–50 dari 50",
        )
        self.assertNotIn(
            "Baris 101–100",
            self.app.data_viewer.page_var.get(),
        )

    def test_second_recovery_exception_keeps_last_successful_page(self):
        controller = self.app.open_database(self.first_path)
        self._select_table_by_name("users")
        self.app.data_viewer._handle_next()
        self.app.data_viewer._handle_next()
        self.assertEqual(self.app.offset, 200)

        real_get_rows = controller.data_service.get_rows

        def failing_recovery(table_name, limit, offset):
            if offset == 200:
                return {
                    "columns": ["id", "name"],
                    "rows": [],
                    "total_rows": 150,
                }
            if offset == 100:
                raise sqlite3.OperationalError("recovery kedua gagal")
            return real_get_rows(table_name, limit, offset)

        controller.get_rows = failing_recovery

        self.app.load_rows("users", offset=200)

        self.assertEqual(self.app.offset, 200)
        self.assertEqual(self.app.total_rows, 250)
        self.assertEqual(
            self.app.data_viewer.page_var.get(),
            "Baris 201–250 dari 250",
        )
        self.assertEqual(len(self.app.data_viewer.tree.get_children()), 50)
        self.assertEqual(
            self.app.data_viewer.message_var.get(),
            "recovery kedua gagal",
        )
        self.assertEqual(
            self.app.status_var.get(),
            f"Database: {self.first_path}",
        )

    def test_next_does_not_call_controller_at_boundary(self):
        controller = self.app.open_database(self.first_path)
        self._select_table_by_name("users")
        self.app.data_viewer._handle_next()
        self.app.data_viewer._handle_next()
        self.assertEqual(self.app.offset, 200)
        self.assertEqual(
            str(self.app.data_viewer.next_button["state"]),
            "disabled",
        )

        calls = []
        controller.get_rows = lambda *args: (
            calls.append(args),
            controller.data_service.get_rows(*args),
        )[1]

        self.app.data_viewer._handle_next()

        self.assertEqual(calls, [])
        self.assertEqual(self.app.offset, 200)
        self.assertEqual(
            self.app.data_viewer.page_var.get(),
            "Baris 201–250 dari 250",
        )

    def test_failed_page_keeps_last_successful_page_and_buttons(self):
        controller = self.app.open_database(self.first_path)
        self._select_table_by_name("users")

        controller.get_rows = lambda *args: (_ for _ in ()).throw(
            sqlite3.OperationalError("gagal memuat halaman")
        )

        self.app.data_viewer._handle_next()

        self.assertEqual(self.app.offset, 0)
        self.assertEqual(self.app.total_rows, 250)
        self.assertEqual(
            self.app.data_viewer.page_var.get(),
            "Baris 1–100 dari 250",
        )
        self.assertEqual(len(self.app.data_viewer.tree.get_children()), 100)
        self.assertEqual(
            self.app.data_viewer.message_var.get(),
            "gagal memuat halaman",
        )
        self.assertEqual(
            str(self.app.data_viewer.next_button["state"]),
            "normal",
        )

    def test_refresh_tables_does_not_trigger_selection(self):
        controller = self.app.open_database(self.first_path)
        self._select_table_by_name("users")

        controller.execute_query("CREATE TABLE extra (id INTEGER PRIMARY KEY)")
        self.app.refresh_tables()

        self.assertEqual(self.app.selected_table, "users")
        self.assertEqual(self.app.offset, 0)
        self.assertEqual(
            tuple(self.app.data_viewer.tree["columns"]),
            ("id", "name"),
        )


if __name__ == "__main__":
    unittest.main()
