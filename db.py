"""SQLite helpers: connection, one-time setup and a small migration step."""
import os
import shutil
import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

DATABASE_DIR = Path(__file__).resolve().parent.parent / "database"
DEFAULT_DB = DATABASE_DIR / "health.db"
DB_PATH = Path(os.environ.get("MEDITRACK_DB") or DEFAULT_DB)  # env var makes testing easy
SCHEMA_PATH = DATABASE_DIR / "schema.sql"

# Names used by older copies of the project. Copied (never moved) on first run.
_LEGACY_DB = DATABASE_DIR / "Health (4).db"
_LEGACY_SCHEMA = DATABASE_DIR / "schema (8) (1).sql"


def friendly_error(error):
    """Turn a raw sqlite3 error into a message that is safe to show to the user."""
    if "UNIQUE" in str(error):
        return "That item already exists."
    return "Some of the data is not valid. Please check your entries."


def _adopt_legacy_files():
    if not SCHEMA_PATH.is_file() and _LEGACY_SCHEMA.is_file():
        shutil.copy2(_LEGACY_SCHEMA, SCHEMA_PATH)
    if DB_PATH == DEFAULT_DB and not DB_PATH.exists() and _LEGACY_DB.is_file():
        shutil.copy2(_LEGACY_DB, DB_PATH)


def _migrate(connection):
    """Bring databases created by older versions up to date."""
    columns = {row[1] for row in connection.execute("PRAGMA table_info(MEDICATION_SCHEDULE)")}
    for column in ("Created_At", "Stopped_At"):
        if column not in columns:
            connection.execute(f"ALTER TABLE MEDICATION_SCHEDULE ADD COLUMN {column} DATETIME")
    connection.commit()


def initialize_database():
    _adopt_legacy_files()
    if not SCHEMA_PATH.is_file():
        raise FileNotFoundError(f"Database schema not found: {SCHEMA_PATH}")
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    with closing(sqlite3.connect(DB_PATH)) as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        _migrate(connection)


def get_connection():
    if not DB_PATH.is_file():
        raise FileNotFoundError(f"Database file not found: {DB_PATH}")
    connection = sqlite3.connect(DB_PATH, timeout=10)
    connection.execute("PRAGMA foreign_keys = ON")
    connection.row_factory = sqlite3.Row
    return connection


@contextmanager
def session():
    """Commit on success, roll back on error, and ALWAYS close the connection."""
    connection = get_connection()
    try:
        with connection:
            yield connection
    finally:
        connection.close()


if __name__ == "__main__":
    try:
        with session() as conn:
            print("Database connection successful")
            for table in conn.execute("SELECT name FROM sqlite_master WHERE type='table'"):
                print(table["name"])
    except (sqlite3.Error, FileNotFoundError) as error:
        print("Error connecting to database:", error)
