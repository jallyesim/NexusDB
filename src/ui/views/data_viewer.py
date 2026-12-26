import tkinter as tk
from tkinter import ttk


class DataViewer(ttk.Frame):
    def __init__(self, master, on_prev=None, on_next=None, on_insert=None):
        super().__init__(master)

        self.on_prev = on_prev
        self.on_next = on_next
        self.on_insert = on_insert
        self.message_var = tk.StringVar(value="Pilih tabel untuk melihat data")
        self.page_var = tk.StringVar(value="")

        self.tree = ttk.Treeview(
            self,
            show="headings",
            columns=(),
            selectmode="browse",
        )
        vertical_scrollbar = ttk.Scrollbar(
            self,
            orient=tk.VERTICAL,
            command=self.tree.yview,
        )
        horizontal_scrollbar = ttk.Scrollbar(
            self,
            orient=tk.HORIZONTAL,
            command=self.tree.xview,
        )
        self.tree.configure(
            yscrollcommand=vertical_scrollbar.set,
            xscrollcommand=horizontal_scrollbar.set,
        )

        self.tree.grid(row=0, column=0, sticky=tk.NSEW)
        vertical_scrollbar.grid(row=0, column=1, sticky=tk.NS)
        horizontal_scrollbar.grid(row=1, column=0, sticky=tk.EW)

        self.columnconfigure(0, weight=1)
        self.rowconfigure(0, weight=1)

        self.message_label = ttk.Label(
            self,
            textvariable=self.message_var,
            anchor=tk.W,
        )
        self.message_label.grid(row=2, column=0, columnspan=2, sticky=tk.EW)

        controls = ttk.Frame(self)
        controls.grid(row=3, column=0, columnspan=2, sticky=tk.EW, pady=(6, 0))

        self.prev_button = ttk.Button(
            controls,
            text="Sebelumnya",
            command=self._handle_prev,
            state=tk.DISABLED,
        )
        self.prev_button.pack(side=tk.LEFT)

        self.insert_button = ttk.Button(
            controls,
            text="Tambah Baris",
            command=self._handle_insert,
            state=tk.DISABLED,
        )
        self.insert_button.pack(side=tk.LEFT, padx=(6, 0))

        self.page_label = ttk.Label(controls, textvariable=self.page_var)
        self.page_label.pack(side=tk.LEFT, expand=True)

        self.next_button = ttk.Button(
            controls,
            text="Berikutnya",
            command=self._handle_next,
            state=tk.DISABLED,
        )
        self.next_button.pack(side=tk.RIGHT)

    def _handle_prev(self):
        if self.on_prev is not None:
            self.on_prev()

    def _handle_next(self):
        if self.on_next is not None:
            self.on_next()

    def _handle_insert(self):
        if self.on_insert is not None:
            self.on_insert()

    def _clear_columns(self):
        for column in self.tree["columns"]:
            self.tree.heading(column, text="")
        self.tree.configure(columns=())

    def clear(self):
        self._clear_columns()
        self.tree.delete(*self.tree.get_children())
        self.message_var.set("Pilih tabel untuk melihat data")
        self.page_var.set("")
        self.prev_button.configure(state=tk.DISABLED)
        self.next_button.configure(state=tk.DISABLED)
        self.insert_button.configure(state=tk.DISABLED)
        self.message_label.grid()

    def show_empty(self):
        self.message_var.set("Pilih tabel untuk melihat data")
        self.page_var.set("")
        self.clear()

    def show_error(self, message):
        self.message_var.set(message)
        self.message_label.grid()

    def display(self, result, offset=0, limit=100):
        columns = result["columns"]
        rows = result["rows"]
        total_rows = result["total_rows"]

        self._clear_columns()
        self.tree.configure(columns=tuple(columns))
        for column in columns:
            self.tree.heading(column, text=column)
            self.tree.column(column, width=140, anchor=tk.W, stretch=True)

        self.tree.delete(*self.tree.get_children())
        for index, row in enumerate(rows):
            values = tuple("" if value is None else str(value) for value in row)
            self.tree.insert(
                "",
                tk.END,
                iid=f"row_{index}",
                values=values,
            )

        self._update_page_info(total_rows, offset, len(rows))
        self.insert_button.configure(
            state=tk.NORMAL if columns else tk.DISABLED
        )

        if rows:
            self.message_label.grid_remove()
        elif columns:
            self.message_var.set("Tidak ada data pada tabel ini")
            self.message_label.grid()
        else:
            self.message_var.set("Tidak ada kolom untuk ditampilkan")
            self.message_label.grid()

    def _update_page_info(self, total_rows, offset, displayed):
        if total_rows == 0:
            self.page_var.set("0 baris")
        else:
            start = offset + 1
            end = offset + displayed
            self.page_var.set(f"Baris {start}–{end} dari {total_rows}")

        self.prev_button.configure(
            state=tk.NORMAL if offset > 0 else tk.DISABLED
        )
        self.next_button.configure(
            state=tk.NORMAL if offset + displayed < total_rows else tk.DISABLED
        )
