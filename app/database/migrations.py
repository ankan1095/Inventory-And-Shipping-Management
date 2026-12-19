"""Schema versioning and migration runner for SQLite."""

from __future__ import annotations

import logging
import sqlite3
from dataclasses import dataclass
from typing import Callable

from app.core.security import utc_now_iso
from app.database.connection import DatabaseManager
from app.database.schema import (
    INITIAL_SCHEMA_STATEMENTS,
    SCHEMA_MIGRATIONS_TABLE_SQL,
)

logger = logging.getLogger("isms.migrations")


@dataclass(frozen=True)
class Migration:
    version: int
    name: str
    handler: Callable[[sqlite3.Connection], None]


def _migration_001_initial_schema(conn: sqlite3.Connection) -> None:
    for stmt in INITIAL_SCHEMA_STATEMENTS:
        conn.execute(stmt)


def _migration_002_product_pricing(conn: sqlite3.Connection) -> None:
    cols = {
        str(row["name"])
        for row in conn.execute("PRAGMA table_info(products)").fetchall()
    }
    if "purchase_price" not in cols:
        conn.execute(
            "ALTER TABLE products ADD COLUMN purchase_price REAL NOT NULL DEFAULT 0 CHECK (purchase_price >= 0)"
        )
    if "selling_price" not in cols:
        conn.execute(
            "ALTER TABLE products ADD COLUMN selling_price REAL NOT NULL DEFAULT 0 CHECK (selling_price >= 0)"
        )
    conn.execute(
        "UPDATE products SET selling_price = unit_price WHERE selling_price = 0 AND unit_price > 0"
    )


def _migration_003_cart_and_order_delivery(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS cart_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL CHECK (quantity > 0),
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL,
            UNIQUE (customer_id, product_id),
            FOREIGN KEY (customer_id) REFERENCES customers(id) ON DELETE CASCADE,
            FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE RESTRICT
        );
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_cart_items_customer_id ON cart_items(customer_id);"
    )

    order_cols = {
        str(row["name"])
        for row in conn.execute("PRAGMA table_info(orders)").fetchall()
    }
    if "recipient_name" not in order_cols:
        conn.execute(
            "ALTER TABLE orders ADD COLUMN recipient_name TEXT NOT NULL DEFAULT ''"
        )
    if "delivery_address" not in order_cols:
        conn.execute(
            "ALTER TABLE orders ADD COLUMN delivery_address TEXT NOT NULL DEFAULT ''"
        )
    if "contact_number" not in order_cols:
        conn.execute(
            "ALTER TABLE orders ADD COLUMN contact_number TEXT NOT NULL DEFAULT ''"
        )


def _migration_004_shipment_event_previous_status(conn: sqlite3.Connection) -> None:
    event_cols = {
        str(row["name"])
        for row in conn.execute("PRAGMA table_info(shipment_events)").fetchall()
    }
    if "previous_status" not in event_cols:
        conn.execute(
            "ALTER TABLE shipment_events ADD COLUMN previous_status TEXT"
        )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_shipments_order_id ON shipments(order_id);"
    )


MIGRATIONS: tuple[Migration, ...] = (
    Migration(
        version=1,
        name="001_initial_schema",
        handler=_migration_001_initial_schema,
    ),
    Migration(
        version=2,
        name="002_product_pricing",
        handler=_migration_002_product_pricing,
    ),
    Migration(
        version=3,
        name="003_cart_and_order_delivery",
        handler=_migration_003_cart_and_order_delivery,
    ),
    Migration(
        version=4,
        name="004_shipment_event_previous_status",
        handler=_migration_004_shipment_event_previous_status,
    ),
)


def get_schema_version(db: DatabaseManager) -> int:
    """Return the highest applied migration version (0 if none applied)."""
    with db.connection() as conn:
        row = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='schema_migrations'"
        ).fetchone()
        if row is None:
            return 0
        ver = conn.execute("SELECT COALESCE(MAX(version), 0) AS v FROM schema_migrations").fetchone()
        return int(ver["v"])


def apply_migrations(db: DatabaseManager) -> list[int]:
    """Apply all pending schema migrations in order inside transactions."""
    applied: list[int] = []
    with db.transaction() as conn:
        conn.execute(SCHEMA_MIGRATIONS_TABLE_SQL)
        existing_rows = conn.execute("SELECT version FROM schema_migrations").fetchall()
        applied_versions = {int(r["version"]) for r in existing_rows}

        for migration in MIGRATIONS:
            if migration.version in applied_versions:
                continue
            logger.info("Applying migration v%d: %s", migration.version, migration.name)
            migration.handler(conn)
            conn.execute(
                "INSERT INTO schema_migrations (version, name, applied_at) VALUES (?, ?, ?)",
                (migration.version, migration.name, utc_now_iso()),
            )
            applied.append(migration.version)

    return applied
