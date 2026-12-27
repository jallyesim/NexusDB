# NexusDB

A clean and lightweight desktop database manager for SQLite, built with Python.

NexusDB is a desktop application that provides a graphical interface for browsing and managing SQLite databases.

![NexusDB Screenshot](docs/images/nexusdb-main.png)

## Features

- Create new SQLite databases or open existing ones.
- Validate databases using `PRAGMA quick_check`.
- Browse database tables and inspect their column structures.
- View table records with pagination (100 rows per page).
- Insert, update, and delete table records.
- Display column metadata, including data types, `NOT NULL`, `DEFAULT`, and `PRIMARY KEY`.
- Handle database errors without unexpectedly closing the connection.

## Technology Stack

- **Python 3.12**
- **SQLite** (`sqlite3`)
- **Tkinter**
- **unittest**

All dependencies use the Python standard library.

## Running the Application

Run from the project root:

    python -m src.main

## Running Tests

Run the test suite from the project root:

    python -m unittest discover -s tests -v

## Database Operations

The backend provides:

- SQLite connections with `PRAGMA foreign_keys = ON`.
- Transactions with automatic commit and rollback on errors.
- Parameterized CRUD operations through `DataService`.
- SQL query execution through `SQLService` and `AppController.execute_query`.

**Note:** A SQL query editor is not yet available in the graphical interface. SQL execution is currently accessible through the service/controller layer.

## Editing and Deletion Limitations

The **Update Row** and **Delete Row** actions are available only for tables with exactly one `INTEGER PRIMARY KEY`.

Tables without a primary key, with composite primary keys, or with primary keys of other types cannot use these actions.

The `INTEGER PRIMARY KEY` column is automatically hidden in the insert form and cannot be modified through the update form.

## Development Status

NexusDB is still under development.

The desktop interface currently supports database browsing and row-level CRUD operations. A graphical SQL editor, backup, and restore functionality are not yet available.
