class DataService:
    def __init__(self, database, table_service):
        self.database = database
        self.table_service = table_service

    def get_rows(self, table_name, limit=100, offset=0):
        if table_name not in self.table_service.list_tables():
            raise ValueError(f"Tabel tidak ditemukan: {table_name}")

        if not isinstance(limit, int) or isinstance(limit, bool) or limit <= 0:
            raise ValueError("Limit harus berupa bilangan bulat positif.")

        if not isinstance(offset, int) or isinstance(offset, bool) or offset < 0:
            raise ValueError("Offset harus berupa bilangan bulat non-negatif.")

        columns = self.table_service.get_columns(table_name)

        if not columns:
            return {
                "columns": [],
                "rows": [],
                "total_rows": 0,
            }

        safe_name = table_name.replace('"', '""')

        total_rows = self.database.execute(
            f'SELECT COUNT(*) FROM "{safe_name}"'
        ).fetchone()[0]

        rows = self.database.execute(
            f'SELECT * FROM "{safe_name}" LIMIT ? OFFSET ?',
            (limit, offset),
        ).fetchall()

        return {
            "columns": [column["name"] for column in columns],
            "rows": [tuple(row) for row in rows],
            "total_rows": total_rows,
        }

    def insert_row(self, table_name, values):
        if table_name not in self.table_service.list_tables():
            raise ValueError(f"Tabel tidak ditemukan: {table_name}")

        if not isinstance(values, dict) or not values:
            raise ValueError("Values harus berupa dictionary yang tidak kosong.")

        columns = self.table_service.get_columns(table_name)
        valid_columns = {column["name"] for column in columns}

        for column_name in values:
            if not isinstance(column_name, str) or column_name not in valid_columns:
                raise ValueError(f"Kolom tidak ditemukan: {column_name}")

        safe_name = table_name.replace('"', '""')
        safe_columns = [
            column_name.replace('"', '""')
            for column_name in values
        ]
        placeholders = ", ".join("?" for _ in values)
        column_list = ", ".join(f'"{column}"' for column in safe_columns)

        query = f'INSERT INTO "{safe_name}" ({column_list}) VALUES ({placeholders})'

        with self.database.transaction() as connection:
            cursor = connection.execute(query, tuple(values.values()))
            return cursor.lastrowid
