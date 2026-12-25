import sqlite3
from contextlib import contextmanager
from pathlib import Path


class Database:
    def __init__(self, db_path, create_if_missing=False, timeout=5.0):
        self.db_path = Path(db_path)
        self.create_if_missing = create_if_missing
        self.timeout = timeout
        self.connection = None

    def connect(self):
        if self.connection is not None:
            return self.connection

        if not self.db_path.exists():
            if not self.create_if_missing:
                raise FileNotFoundError(
                    f"Database tidak ditemukan: {self.db_path}"
                )

            self.db_path.parent.mkdir(parents=True, exist_ok=True)

        if not self.db_path.is_file() and self.db_path.exists():
            raise IsADirectoryError(
                f"Path bukan file database: {self.db_path}"
            )

        connection = None

        try:
            connection = sqlite3.connect(
                self.db_path,
                timeout=self.timeout,
            )
            connection.row_factory = sqlite3.Row
            connection.execute("PRAGMA foreign_keys = ON")

            self.connection = connection
            return connection

        except Exception:
            if connection is not None:
                connection.close()
            raise

    def execute(self, query, parameters=()):
        return self.connect().execute(query, parameters)

    @contextmanager
    def transaction(self):
        connection = self.connect()

        try:
            yield connection
            connection.commit()
        except BaseException:
            connection.rollback()
            raise

    def close(self):
        if self.connection is not None:
            try:
                self.connection.close()
            finally:
                self.connection = None
