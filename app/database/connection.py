"""SQLite database connection, foreign-key enforcement, and transaction manager."""

from __future__ import annotations

import logging
import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

from app.core.config import DB_PATH, ensure_runtime_directories

logger = logging.getLogger("isms.database")


class DatabaseManager:
    """Manages local SQLite connections with foreign keys and safe transactions."""

    def __init__(self, db_path: Path | None = None) -> None:
        self.db_path = Path(db_path) if db_path is not None else DB_PATH

    def connect(self) -> sqlite3.Connection:
        """Open a SQLite connection with row factory and foreign-key enforcement."""
        if self.db_path == DB_PATH:
            ensure_runtime_directories()
        self.db_path.parent.mkdir(parents=True, exist_ok=True)

        conn = sqlite3.connect(str(self.db_path), timeout=15.0)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA busy_timeout = 5000;")
        return conn

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        """Context manager yielding a connection and closing it cleanly."""
        conn = self.connect()
        try:
            yield conn
        finally:
            conn.close()

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        """Context manager wrapping operations in an atomic SQLite transaction."""
        conn = self.connect()
        try:
            conn.execute("BEGIN IMMEDIATE;")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def backup_to(self, destination_path: Path) -> Path:
        """Create a consistent SQLite backup file using SQLite's backup API."""
        destination_path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as source_conn:
            dest_conn = sqlite3.connect(str(destination_path))
            try:
                source_conn.backup(dest_conn)
            finally:
                dest_conn.close()
        logger.info("Created SQLite backup at %s", destination_path)
        return destination_path
