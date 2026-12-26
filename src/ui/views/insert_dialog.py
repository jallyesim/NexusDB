import tkinter as tk
from tkinter import messagebox, ttk


class InsertDialog(tk.Toplevel):
    def __init__(self, master, table_name, columns, initial_values=None):
        super().__init__(master)
        self.is_edit = initial_values is not None
        self.initial_values = (
            dict(initial_values) if initial_values is not None else None
        )
        self.title(
            f"{'Ubah Baris' if self.is_edit else 'Tambah Baris'} — {table_name}"
        )
        self.transient(master)
        self.resizable(False, False)

        self.table_name = table_name
        self.columns = list(columns)
        self.result = None
        self.entries = {}
        self.required = set()
        self.error_var = tk.StringVar(value="")

        self.auto_primary_key = self._find_auto_primary_key()

        self._build_form()
        self.protocol("WM_DELETE_WINDOW", self._on_cancel)

    def _find_auto_primary_key(self):
        primary_keys = [
            column for column in self.columns if column["primary_key"]
        ]
        if len(primary_keys) != 1:
            return None
        candidate = primary_keys[0]
        if candidate["type"].strip().upper() != "INTEGER":
            return None
        return candidate["name"]

    def _build_form(self):
        container = ttk.Frame(self, padding=12)
        container.pack(fill=tk.BOTH, expand=True)

        for column in self.columns:
            name = column["name"]
            if name == self.auto_primary_key:
                continue
            if self.is_edit and column["primary_key"]:
                continue

            is_required = (
                column["primary_key"]
                or (column["notnull"] and column["default"] is None)
            )
            if is_required:
                self.required.add(name)

            info = [column["type"] or "TEXT"]
            if column["notnull"]:
                info.append("NOT NULL")
            if column["default"] is not None:
                info.append(f"DEFAULT {column['default']}")
            if column["primary_key"]:
                info.append("PRIMARY KEY")

            label = ttk.Label(
                container,
                text=f"{name} ({', '.join(info)})",
                anchor=tk.W,
            )
            initial = ""
            if self.is_edit:
                value = self.initial_values.get(name)
                if value is not None:
                    initial = str(value)
            variable = tk.StringVar(value=initial)
            entry = ttk.Entry(container, textvariable=variable)
            self.entries[name] = (entry, variable)

            label.pack(fill=tk.X, pady=(6, 0))
            entry.pack(fill=tk.X)

        error_label = ttk.Label(
            container,
            textvariable=self.error_var,
            foreground="#b00020",
            anchor=tk.W,
            wraplength=360,
        )
        error_label.pack(fill=tk.X, pady=(8, 0))

        buttons = ttk.Frame(container)
        buttons.pack(fill=tk.X, pady=(12, 0))

        ttk.Button(buttons, text="Batal", command=self._on_cancel).pack(
            side=tk.RIGHT
        )
        ttk.Button(
            buttons,
            text="Simpan Perubahan" if self.is_edit else "Simpan",
            command=self._on_save,
        ).pack(side=tk.RIGHT, padx=(0, 6))

        if self.entries:
            first_entry = next(iter(self.entries.values()))[0]
            first_entry.focus_set()

    def validate(self):
        if not self.entries:
            self.error_var.set("Tidak ada kolom yang dapat diisi.")
            return False

        values = {}
        for name, (_entry, variable) in self.entries.items():
            text = variable.get()
            if text != "":
                values[name] = text

        missing = [name for name in self.required if name not in values]
        if missing:
            self.error_var.set(f"Wajib diisi: {', '.join(missing)}")
            return False

        if not self.is_edit and not values:
            self.error_var.set("Isi minimal satu kolom.")
            return False

        self.error_var.set("")
        return True

    def collect_values(self):
        return {
            name: variable.get()
            for name, (_entry, variable) in self.entries.items()
            if variable.get() != ""
        }

    def changed_values(self):
        changes = {}
        for name, (_entry, variable) in self.entries.items():
            current = variable.get()
            initial_value = self.initial_values.get(name)
            baseline = "" if initial_value is None else str(initial_value)
            if current == baseline:
                continue
            changes[name] = None if current == "" else current
        return changes

    def _on_save(self):
        if not self.validate():
            return
        self.result = (
            self.changed_values() if self.is_edit else self.collect_values()
        )
        self.destroy()

    def _on_cancel(self):
        self.result = None
        self.destroy()

    def show(self):
        self.update_idletasks()
        self.lift()
        self.focus_force()
        try:
            self.grab_set()
        except tk.TclError:
            pass

        try:
            self.master.wait_window(self)
        finally:
            try:
                if self.winfo_exists():
                    self.grab_release()
            except tk.TclError:
                pass

        return self.result
