from src.services.data_service import DataService
from src.services.sql_service import SQLService
from src.services.table_service import TableService


class AppController:
    def __init__(self, database):
        self.database = database
        self.table_service = TableService(database)
        self.data_service = DataService(database, self.table_service)
        self.sql_service = SQLService(database)

    def list_tables(self):
        return self.table_service.list_tables()

    def get_columns(self, table_name):
        return self.table_service.get_columns(table_name)

    def get_rows(self, table_name, limit=100, offset=0):
        return self.data_service.get_rows(table_name, limit, offset)

    def insert_row(self, table_name, values):
        return self.data_service.insert_row(table_name, values)

    def update_row(self, table_name, row_id, values):
        return self.data_service.update_row(table_name, row_id, values)

    def delete_row(self, table_name, row_id):
        return self.data_service.delete_row(table_name, row_id)

    def execute_query(self, query, parameters=()):
        return self.sql_service.execute_query(query, parameters)

    def close(self):
        self.database.close()
