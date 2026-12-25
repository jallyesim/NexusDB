class SQLService:
    def __init__(self, database):
        self.database = database

    def execute_query(self, query, parameters=()):
        if not query or not query.strip():
            raise ValueError("Query SQL tidak boleh kosong.")

        with self.database.transaction() as connection:
            cursor = connection.execute(query, parameters)

            if cursor.description is not None:
                columns = [
                    column[0]
                    for column in cursor.description
                ]

                rows = [
                    tuple(row)
                    for row in cursor.fetchall()
                ]

                return {
                    "columns": columns,
                    "rows": rows,
                    "affected_rows": 0,
                }

            affected_rows = max(cursor.rowcount, 0)

            return {
                "columns": [],
                "rows": [],
                "affected_rows": affected_rows,
            }
