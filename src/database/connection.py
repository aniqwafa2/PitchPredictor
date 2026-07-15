import sqlite3

from src.config import config

_conn: sqlite3.Connection | None = None


def get_connection() -> sqlite3.Connection:
    global _conn
    if _conn is None:
        config.ensure_db_dir()
        _conn = sqlite3.connect(str(config.DATABASE_PATH))
        _conn.row_factory = sqlite3.Row
        _conn.execute("PRAGMA journal_mode=WAL")
        _conn.execute("PRAGMA foreign_keys=ON")
    return _conn


def close() -> None:
    global _conn
    if _conn:
        _conn.close()
        _conn = None
