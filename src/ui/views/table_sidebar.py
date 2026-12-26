import tkinter as tk
from tkinter import ttk


class TableSidebar(ttk.Frame):
    def __init__(self, master, on_select=None):
        super().__init__(master, width=220)
        self.pack_propagate(False)

        self.on_select = on_select
        self._table_names = {}
        self._suppress_select = False
        self.message_var = tk.StringVar(value="Belum ada database")

        header = ttk.Label(self, text="Tabel", anchor=tk.W)
        header.pack(fill=tk.X, padx=(4, 0), pady=(0, 4))

        self.tree = ttk.Treeview(
            self,
            show="tree",
            selectmode="browse",
        )
        scrollbar = ttk.Scrollbar(
            self,
            orient=tk.VERTICAL,
            command=self.tree.yview,
        )
        self.tree.configure(yscrollcommand=scrollbar.set)

        self.tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self.message_label = ttk.Label(
            self,
            textvariable=self.message_var,
            anchor=tk.W,
            wraplength=200,
        )

        self.tree.bind("<<TreeviewSelect>>", self._handle_select)

    def _handle_select(self, _event):
        if self._suppress_select or self.on_select is None:
            return

        selected = self.selected_table()
        if selected is not None:
            self.on_select(selected)

    def selected_table(self):
        selection = self.tree.selection()
        if not selection:
            return None
        return self._table_names.get(selection[0])

    def get_table_name(self, iid):
        return self._table_names.get(iid)

    def set_tables(self, tables):
        self._suppress_select = True
        try:
            self.tree.delete(*self.tree.get_children())
            self._table_names = {}

            for index, name in enumerate(tables):
                iid = f"table_{index}"
                self._table_names[iid] = name
                self.tree.insert("", tk.END, iid=iid, text=name)

            if tables:
                self.message_label.pack_forget()
            else:
                self.message_var.set("Tidak ada tabel")
                self.message_label.pack(fill=tk.X, padx=(4, 0), pady=(4, 0))
        finally:
            self._suppress_select = False

    def show_empty(self):
        self._suppress_select = True
        try:
            self.tree.delete(*self.tree.get_children())
            self._table_names = {}
            self.message_var.set("Belum ada database")
            self.message_label.pack(fill=tk.X, padx=(4, 0), pady=(4, 0))
        finally:
            self._suppress_select = False

    def show_error(self, message):
        self.message_var.set(message)
        self.message_label.pack(fill=tk.X, padx=(4, 0), pady=(4, 0))
