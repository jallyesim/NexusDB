class TableService:
    def __init__(self, database):
        self.database = database

    def list_tables(self):
        rows = self.database.execute(
            """
            SELECT name
            FROM sqlite_master
            WHERE type = 'table'
              AND name NOT LIKE 'sqlite_%'
            ORDER BY name
            """
        ).fetchall()

        return [row["name"] for row in rows]

    def get_columns(self, table_name):
        if table_name not in self.list_tables():
            raise ValueError(f"Tabel tidak ditemukan: {table_name}")

        safe_name = table_name.replace('"', '""')

        rows = self.database.execute(
            f'PRAGMA table_info("{safe_name}")'
        ).fetchall()

        return [
            {
                "name": row["name"],
                "type": row["type"],
                "notnull": bool(row["notnull"]),
                "default": row["dflt_value"],
                "primary_key": row["pk"] > 0,
            }
            for row in rows
        ]
