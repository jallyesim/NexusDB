import sqlite3
import tempfile
import unittest
from pathlib import Path
from tkinter import messagebox

from src.core.database import Database
from src.ui import app as app_module
from src.ui.app import NexusDBApp, validate_database
from src.ui.controller import AppController


class TestDatabaseValidation(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_validate_database_accepts_valid_sqlite(self):
        path = self.root / "valid.sqlite3"
        db = Database(path, create_if_missing=True)
        db.execute("CREATE TABLE users (id INTEGER PRIMARY KEY)")
        db.connect().commit()
        db.close()

        database = Database(path)
        self.assertIs(validate_database(database), database)
        database.close()

    def test_validate_database_rejects_fake_db_file(self):
        path = self.root / "fake.db"
        path.write_text("ini bukan database sqlite", encoding="utf-8")

        database = Database(path)
        with self.assertRaises(sqlite3.DatabaseError):
            validate_database(database)

        self.assertIsNone(database.connection)


class TestAppDatabase(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.root = Path(self.temp_dir.name)

        self.app = NexusDBApp()
        self.app.withdraw()
        self.app.update()

        self.valid_path = self.root / "existing.sqlite3"
        db = Database(self.valid_path, create_if_missing=True)
        db.execute("CREATE TABLE users (id INTEGER PRIMARY KEY)")
        db.connect().commit()
        db.close()

    def tearDown(self):
        if not self.app._closed:
            self.app.on_close()
        self.temp_dir.cleanup()

    def test_initial_state_without_controller(self):
        self.assertIsNone(self.app.controller)
        self.assertEqual(self.app.status_var.get(), "Belum ada database")

    def test_open_valid_database(self):
        controller = self.app.open_database(self.valid_path)

        self.assertIsInstance(controller, AppController)
        self.assertIs(self.app.controller, controller)
        self.assertIs(controller.database, self.app.controller.database)
        self.assertIs(controller.table_service.database, controller.database)
        self.assertIs(controller.data_service.database, controller.database)
        self.assertIs(controller.sql_service.database, controller.database)
        self.assertEqual(controller.list_tables(), ["users"])
        self.assertEqual(
            self.app.status_var.get(),
            f"Database: {self.valid_path}",
        )

    def test_open_rejects_fake_db_file(self):
        fake_path = self.root / "fake.db"
        fake_path.write_text("bukan sqlite", encoding="utf-8")

        with self.assertRaises(sqlite3.DatabaseError):
            self.app.open_database(fake_path)

        self.assertIsNone(self.app.controller)
        self.assertEqual(self.app.status_var.get(), "Belum ada database")

    def test_open_accepts_valid_database_without_sqlite_extension(self):
        path = self.root / "data_valid.txt"
        db = Database(path, create_if_missing=True)
        db.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY)")
        db.connect().commit()
        db.close()

        controller = self.app.open_database(path)

        self.assertEqual(controller.list_tables(), ["notes"])
        self.assertEqual(self.app.status_var.get(), f"Database: {path}")

    def test_open_missing_file_raises(self):
        missing = self.root / "missing.sqlite3"

        with self.assertRaises(FileNotFoundError):
            self.app.open_database(missing)

        self.assertIsNone(self.app.controller)

    def test_create_database(self):
        path = self.root / "baru.sqlite3"
        self.assertFalse(path.exists())

        controller = self.app.create_database(path)

        self.assertTrue(path.is_file())
        self.assertEqual(controller.list_tables(), [])
        self.assertEqual(self.app.status_var.get(), f"Database: {path}")

    def test_create_database_does_not_overwrite_existing_file(self):
        original = b"data penting yang tidak boleh hilang"
        self.valid_path.write_bytes(original)

        with self.assertRaises(FileExistsError):
            self.app.create_database(self.valid_path)

        self.assertEqual(self.valid_path.read_bytes(), original)

    def test_failed_switch_keeps_previous_connection(self):
        first = self.app.open_database(self.valid_path)
        first_connection = first.database.connect()

        fake_path = self.root / "fake.db"
        fake_path.write_text("rusak", encoding="utf-8")

        with self.assertRaises(sqlite3.DatabaseError):
            self.app.open_database(fake_path)

        self.assertIs(self.app.controller, first)
        self.assertIs(first.database.connection, first_connection)
        self.assertEqual(first_connection.execute("SELECT 1").fetchone()[0], 1)
        self.assertEqual(first.list_tables(), ["users"])
        self.assertEqual(
            self.app.status_var.get(),
            f"Database: {self.valid_path}",
        )

    def test_missing_file_switch_keeps_previous_connection(self):
        first = self.app.open_database(self.valid_path)

        with self.assertRaises(FileNotFoundError):
            self.app.open_database(self.root / "tidak_ada.sqlite3")

        self.assertIs(self.app.controller, first)
        self.assertIsNotNone(first.database.connection)

    def test_successful_switch_closes_old_connection(self):
        first = self.app.open_database(self.valid_path)
        old_connection = first.database.connect()

        second_path = self.root / "kedua.sqlite3"
        second = self.app.create_database(second_path)

        self.assertIsNone(first.database.connection)
        with self.assertRaises(sqlite3.ProgrammingError):
            old_connection.execute("SELECT 1")
        self.assertIs(self.app.controller, second)
        self.assertIsNotNone(second.database.connection)
        self.assertEqual(self.app.status_var.get(), f"Database: {second_path}")

    def test_failed_old_close_does_not_activate_new_controller(self):
        first = self.app.open_database(self.valid_path)
        original_first_close = first.close
        first.close = lambda: (_ for _ in ()).throw(RuntimeError("gagal tutup"))
        status_before = self.app.status_var.get()

        second_path = self.root / "kedua.sqlite3"
        second_db = Database(second_path, create_if_missing=True)
        second_db.execute("CREATE TABLE notes (id INTEGER PRIMARY KEY)")
        second_db.connect().commit()

        try:
            with self.assertRaisesRegex(RuntimeError, "gagal tutup"):
                self.app.activate_database(second_db)

            self.assertIs(self.app.controller, first)
            self.assertEqual(self.app.status_var.get(), status_before)
            self.assertIsNotNone(first.database.connection)
            self.assertEqual(first.list_tables(), ["users"])
            self.assertIsNone(second_db.connection)
        finally:
            first.close = original_first_close

    def test_failed_old_close_closes_new_controller_without_leaking(self):
        first = self.app.open_database(self.valid_path)
        original_first_close = first.close
        first.close = lambda: (_ for _ in ()).throw(RuntimeError("gagal tutup"))

        second_path = self.root / "ketiga.sqlite3"
        second_db = Database(second_path, create_if_missing=True)
        second_connection = second_db.connect()

        try:
            with self.assertRaises(RuntimeError):
                self.app.activate_database(second_db)

            self.assertIsNone(second_db.connection)
            with self.assertRaises(sqlite3.ProgrammingError):
                second_connection.execute("SELECT 1")
        finally:
            first.close = original_first_close

    def test_second_close_failure_does_not_mask_original_error(self):
        first = self.app.open_database(self.valid_path)
        original_first_close = first.close
        first.close = lambda: (_ for _ in ()).throw(
            RuntimeError("gagal tutup lama")
        )
        status_before = self.app.status_var.get()

        second_path = self.root / "kedua.sqlite3"
        second_db = Database(second_path, create_if_missing=True)
        second_connection = second_db.connect()

        original_controller_class = app_module.AppController
        cleanup_attempts = []

        class FailingCloseController(original_controller_class):
            def close(self):
                cleanup_attempts.append("new_close")
                second_connection.close()
                raise sqlite3.ProgrammingError("gagal tutup baru")

        app_module.AppController = FailingCloseController
        try:
            with self.assertRaisesRegex(RuntimeError, "gagal tutup lama") as ctx:
                self.app.activate_database(second_db)

            self.assertIsNone(ctx.exception.__cause__)
            self.assertIsNone(ctx.exception.__context__)
            self.assertEqual(cleanup_attempts, ["new_close"])
            self.assertIs(self.app.controller, first)
            self.assertEqual(self.app.status_var.get(), status_before)
            self.assertIsNotNone(first.database.connection)
            with self.assertRaises(sqlite3.ProgrammingError):
                second_connection.execute("SELECT 1")
        finally:
            app_module.AppController = original_controller_class
            first.close = original_first_close

    def test_successful_switch_after_failed_old_close(self):
        first = self.app.open_database(self.valid_path)
        original_first_close = first.close
        first.close = lambda: (_ for _ in ()).throw(RuntimeError("gagal tutup"))

        second_path = self.root / "kedua.sqlite3"
        second_db = Database(second_path, create_if_missing=True)

        with self.assertRaises(RuntimeError):
            self.app.activate_database(second_db)

        first.close = original_first_close
        third_path = self.root / "keempat.sqlite3"
        third = self.app.create_database(third_path)

        self.assertIs(self.app.controller, third)
        self.assertIsNone(first.database.connection)
        self.assertIsNone(second_db.connection)
        self.assertEqual(self.app.status_var.get(), f"Database: {third_path}")

    def test_on_close_closes_only_active_controller_once(self):
        first = self.app.open_database(self.valid_path)
        second_path = self.root / "kedua.sqlite3"
        second = self.app.create_database(second_path)

        closed = []
        first_close = first.close
        second_close = second.close
        first.close = lambda: (closed.append("first"), first_close())
        second.close = lambda: (closed.append("second"), second_close())

        self.app.on_close()
        self.app.on_close()

        self.assertEqual(closed, ["second"])
        self.assertIsNone(second.database.connection)
        self.assertIsNone(first.database.connection)

    def test_on_close_without_controller_does_not_error(self):
        self.app.on_close()
        self.app.on_close()

        self.assertTrue(self.app._closed)

    def test_dialog_handlers_report_errors_without_losing_connection(self):
        first = self.app.open_database(self.valid_path)
        fake_path = self.root / "fake.db"
        fake_path.write_text("bukan sqlite", encoding="utf-8")

        reported = []
        original_showerror = messagebox.showerror
        messagebox.showerror = lambda *args, **kwargs: reported.append(args)
        original_askopen = app_module.filedialog.askopenfilename
        app_module.filedialog.askopenfilename = lambda *args, **kwargs: str(fake_path)
        original_asksave = app_module.filedialog.asksaveasfilename
        app_module.filedialog.asksaveasfilename = lambda *args, **kwargs: str(
            self.valid_path
        )

        try:
            self.app._on_open_database()
            self.app._on_create_database()
        finally:
            messagebox.showerror = original_showerror
            app_module.filedialog.askopenfilename = original_askopen
            app_module.filedialog.asksaveasfilename = original_asksave

        self.assertEqual(len(reported), 2)
        self.assertIs(self.app.controller, first)
        self.assertEqual(first.list_tables(), ["users"])


if __name__ == "__main__":
    unittest.main()
