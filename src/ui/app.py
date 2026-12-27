import sqlite3
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

from src.core.database import Database
from src.ui.controller import AppController
from src.ui.views.data_viewer import DataViewer
from src.ui.views.insert_dialog import InsertDialog
from src.ui.views.table_sidebar import TableSidebar


def validate_database(database):
    try:
        row = database.execute("PRAGMA quick_check").fetchone()
        if row is None or row[0] != "ok":
            raise sqlite3.DatabaseError("Database SQLite tidak valid atau rusak.")
        return database
    except BaseException:
        database.close()
        raise


class NexusDBApp(tk.Tk):
    def __init__(self, controller: AppController | None = None):
        super().__init__()
        self.controller = controller
        self._closed = False
        self.page_size = 100
        self.selected_table = None
        self.offset = 0
        self.total_rows = 0

        self.title("NexusDB")
        self.geometry("1100x700")

        self._build_menu()
        self._build_layout()
        self.refresh_tables()

        self.protocol("WM_DELETE_WINDOW", self.on_close)

    def _build_menu(self):
        menu_bar = tk.Menu(self)
        file_menu = tk.Menu(menu_bar, tearoff=0)
        file_menu.add_command(
            label="Buka Database",
            command=self._on_open_database,
        )
        file_menu.add_command(
            label="Buat Database Baru",
            command=self._on_create_database,
        )
        file_menu.add_separator()
        file_menu.add_command(label="Keluar", command=self.on_close)
        menu_bar.add_cascade(label="File", menu=file_menu)
        self.config(menu=menu_bar)

    def _build_layout(self):
        container = ttk.Frame(self, padding=12)
        container.pack(fill=tk.BOTH, expand=True)

        self.status_var = tk.StringVar(value=self._status_text())
        status_label = ttk.Label(
            container,
            textvariable=self.status_var,
            anchor=tk.W,
        )
        status_label.pack(fill=tk.X, pady=(0, 8))

        body = ttk.Frame(container)
        body.pack(fill=tk.BOTH, expand=True)

        self.sidebar = TableSidebar(body, on_select=self._on_table_selected)
        self.sidebar.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 8))

        self.data_viewer = DataViewer(
            body,
            on_prev=self._on_prev_page,
            on_next=self._on_next_page,
            on_insert=self._on_insert,
            on_edit=self._on_edit,
            on_delete=self._on_delete,
        )
        self.data_viewer.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)

    def refresh_tables(self):
        if self.controller is None:
            self.sidebar.show_empty()
            return

        try:
            tables = self.controller.list_tables()
        except Exception as error:
            self.sidebar.show_error(str(error))
            return

        self.sidebar.set_tables(tables)

    def _on_table_selected(self, table_name):
        if self.controller is None:
            return
        self.load_rows(table_name, offset=0, switch_table=True)

    @staticmethod
    def _is_editable(columns):
        primary_keys = [
            column for column in columns if column["primary_key"]
        ]
        return (
            len(primary_keys) == 1
            and primary_keys[0]["type"].strip().upper() == "INTEGER"
        )

    def load_rows(
        self,
        table_name,
        offset=0,
        switch_table=False,
        selected_iid=None,
    ):
        if self.controller is None:
            return

        if switch_table and table_name != self.selected_table:
            self.selected_table = table_name
            self.offset = 0
            self.total_rows = 0
            self.data_viewer.clear()

        current_offset = offset
        result = None
        total_rows = 0

        for attempt in range(3):
            try:
                result = self.controller.get_rows(
                    table_name,
                    self.page_size,
                    current_offset,
                )
            except Exception as error:
                self.data_viewer.show_error(str(error))
                return

            total_rows = result["total_rows"]
            if current_offset == 0 or current_offset < total_rows:
                break

            if attempt == 2:
                self.data_viewer.show_error(
                    "Data berubah saat memuat halaman. Muat ulang tabel."
                )
                return

            current_offset = max(
                0,
                ((max(total_rows, 1) - 1) // self.page_size) * self.page_size,
            )

        self.selected_table = table_name
        self.offset = current_offset
        self.total_rows = total_rows
        self.data_viewer.display(
            result,
            offset=current_offset,
            limit=self.page_size,
            selected_iid=selected_iid,
        )
        try:
            metadata = self.controller.get_columns(table_name)
        except Exception:
            metadata = []
        editable = self._is_editable(metadata)
        self.data_viewer.set_edit_enabled(editable)
        self.data_viewer.set_delete_enabled(editable)

    def _on_prev_page(self):
        if self.selected_table is None or self.offset <= 0:
            return
        self.load_rows(
            self.selected_table,
            max(0, self.offset - self.page_size),
        )

    def _on_next_page(self):
        if self.selected_table is None:
            return
        next_offset = self.offset + self.page_size
        if next_offset >= self.total_rows:
            return
        self.load_rows(self.selected_table, next_offset)

    def _on_insert(self):
        if self.controller is None or self.selected_table is None:
            return

        try:
            columns = self.controller.get_columns(self.selected_table)
        except Exception as error:
            self._show_error(error)
            return

        dialog = InsertDialog(self, self.selected_table, columns)
        values = dialog.show()
        if values is None:
            return

        try:
            self.controller.insert_row(self.selected_table, values)
        except Exception as error:
            self._show_error(error)
            return

        self.load_rows(self.selected_table, offset=self.offset)

    def _on_edit(self):
        if self.controller is None or self.selected_table is None:
            return

        row = self.data_viewer.selected_row()
        if row is None:
            return

        try:
            columns = self.controller.get_columns(self.selected_table)
        except Exception as error:
            self._show_error(error)
            return

        if not self._is_editable(columns):
            self._show_error(
                ValueError("Tabel tidak mendukung pengubahan baris.")
            )
            return

        primary_key = next(
            column["name"] for column in columns if column["primary_key"]
        )
        row_id = row[primary_key]
        selected_iid = self.data_viewer.tree.selection()
        selected_iid = selected_iid[0] if selected_iid else None

        dialog = InsertDialog(
            self,
            self.selected_table,
            columns,
            initial_values=row,
        )
        values = dialog.show()
        if not values:
            return

        try:
            affected = self.controller.update_row(
                self.selected_table,
                row_id,
                values,
            )
        except Exception as error:
            self._show_error(error)
            return

        if affected == 0:
            self._show_error(ValueError("Baris tidak ditemukan."))
            self.load_rows(self.selected_table, offset=self.offset)
            return

        self.load_rows(
            self.selected_table,
            offset=self.offset,
            selected_iid=selected_iid,
        )

    def _on_delete(self):
        if self.controller is None or self.selected_table is None:
            return

        row = self.data_viewer.selected_row()
        if row is None:
            return

        try:
            columns = self.controller.get_columns(self.selected_table)
        except Exception as error:
            self._show_error(error)
            return

        if not self._is_editable(columns):
            self._show_error(
                ValueError("Tabel tidak mendukung penghapusan baris.")
            )
            return

        primary_key = next(
            column["name"] for column in columns if column["primary_key"]
        )
        row_id = row[primary_key]

        confirmed = messagebox.askyesno(
            "Hapus Baris",
            f"Yakin ingin menghapus baris dengan "
            f"{primary_key} = {row_id} dari tabel "
            f"'{self.selected_table}'?\n\n"
            "Tindakan ini tidak dapat dibatalkan.",
            parent=self,
        )
        if not confirmed:
            return

        try:
            affected = self.controller.delete_row(
                self.selected_table,
                row_id,
            )
        except Exception as error:
            self._show_error(error)
            return

        if affected == 0:
            self._show_error(ValueError("Baris tidak ditemukan."))
            self.load_rows(self.selected_table, offset=self.offset)
            return

        self.load_rows(self.selected_table, offset=self.offset)

    def _status_text(self):
        if self.controller is None:
            return "Belum ada database"
        return f"Database: {self.controller.database.db_path}"

    def open_database(self, path):
        database = Database(path, create_if_missing=False)
        return self.activate_database(database)

    def create_database(self, path):
        target = Path(path)
        if target.exists():
            raise FileExistsError(f"File sudah ada: {target}")

        database = Database(target, create_if_missing=True)
        return self.activate_database(database)

    def activate_database(self, database):
        validate_database(database)
        new_controller = AppController(database)

        old_controller = self.controller
        if old_controller is not None:
            try:
                old_controller.close()
            except BaseException:
                try:
                    new_controller.close()
                except BaseException:
                    pass
                raise

        self.controller = new_controller
        self.status_var.set(self._status_text())
        self.selected_table = None
        self.offset = 0
        self.total_rows = 0
        self.data_viewer.clear()
        self.refresh_tables()
        return new_controller

    def _show_error(self, error):
        messagebox.showerror("NexusDB", str(error), parent=self)

    def _on_open_database(self):
        path = filedialog.askopenfilename(
            title="Buka Database SQLite",
            parent=self,
        )
        if not path:
            return

        try:
            self.open_database(path)
        except (sqlite3.Error, OSError, ValueError) as error:
            self._show_error(error)

    def _on_create_database(self):
        path = filedialog.asksaveasfilename(
            title="Buat Database Baru",
            defaultextension=".sqlite3",
            parent=self,
        )
        if not path:
            return

        try:
            self.create_database(path)
        except (sqlite3.Error, OSError, ValueError) as error:
            self._show_error(error)

    def on_close(self):
        if self._closed:
            return

        self._closed = True
        try:
            if self.controller is not None:
                self.controller.close()
        finally:
            self.destroy()
