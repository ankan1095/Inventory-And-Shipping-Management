"""Idempotent seed data for roles, permissions, and default settings (no hardcoded users)."""

from __future__ import annotations

import logging

from app.database.connection import DatabaseManager

logger = logging.getLogger("isms.seed")

ROLE_ADMIN = "Admin"
ROLE_INVENTORY_STAFF = "Inventory Staff"
ROLE_SHIPPING_STAFF = "Shipping Staff"
ROLE_CUSTOMER = "Customer"

DEFAULT_ROLES: tuple[str, ...] = (
    ROLE_ADMIN,
    ROLE_INVENTORY_STAFF,
    ROLE_SHIPPING_STAFF,
    ROLE_CUSTOMER,
)

DEFAULT_PERMISSIONS: tuple[tuple[str, str], ...] = (
    ("dashboard.view", "View operational dashboard"),
    ("products.view", "View products catalog"),
    ("products.manage", "Create, edit, and deactivate products"),
    ("categories.view", "View product categories"),
    ("categories.manage", "Create and edit categories"),
    ("suppliers.view", "View suppliers directory"),
    ("suppliers.manage", "Create and edit suppliers"),
    ("inventory.view", "View inventory stock and movements"),
    ("inventory.adjust", "Perform stock IN, OUT, and adjustments"),
    ("orders.view", "View customer orders"),
    ("orders.review", "Approve or reject pending orders"),
    ("shipping.view", "View shipments and timelines"),
    ("shipping.update", "Update shipment statuses and notes"),
    ("customers.view", "View registered customers"),
    ("staff.manage", "Create staff accounts and manage role permissions"),
    ("reports.view", "View inventory, order, and shipping reports"),
    ("reports.export", "Export supported reports to PDF"),
    ("settings.manage", "Modify application settings and run backups"),
    ("audit.view", "View system audit logs"),
    ("customer.shop", "Browse active products and manage shopping cart"),
    ("customer.orders", "Place orders and view own order history"),
    ("customer.track", "View own shipment tracking timeline"),
)

ROLE_PERMISSION_MAP: dict[str, tuple[str, ...]] = {
    ROLE_ADMIN: tuple(
        key for key, _ in DEFAULT_PERMISSIONS if not key.startswith("customer.")
    ),
    ROLE_INVENTORY_STAFF: (
        "dashboard.view",
        "products.view",
        "products.manage",
        "categories.view",
        "categories.manage",
        "suppliers.view",
        "suppliers.manage",
        "inventory.view",
        "inventory.adjust",
    ),
    ROLE_SHIPPING_STAFF: (
        "dashboard.view",
        "orders.view",
        "shipping.view",
        "shipping.update",
    ),
    ROLE_CUSTOMER: (
        "customer.shop",
        "customer.orders",
        "customer.track",
    ),
}

DEFAULT_SETTINGS: tuple[tuple[str, str], ...] = (
    ("default_shipping_charge", "0.00"),
    ("default_low_stock_threshold", "10"),
)


def seed_initial_data(db: DatabaseManager) -> None:
    """Seed roles, permissions, role_permissions, and default settings idempotently."""
    with db.transaction() as conn:
        for role_name in DEFAULT_ROLES:
            conn.execute(
                "INSERT OR IGNORE INTO roles (role_name) VALUES (?)",
                (role_name,),
            )

        for perm_key, desc in DEFAULT_PERMISSIONS:
            conn.execute(
                "INSERT OR IGNORE INTO permissions (permission_key, description) VALUES (?, ?)",
                (perm_key, desc),
            )

        role_ids = {
            r["role_name"]: int(r["id"])
            for r in conn.execute("SELECT id, role_name FROM roles").fetchall()
        }
        perm_ids = {
            p["permission_key"]: int(p["id"])
            for p in conn.execute("SELECT id, permission_key FROM permissions").fetchall()
        }

        for role_name, perm_keys in ROLE_PERMISSION_MAP.items():
            role_id = role_ids[role_name]
            # Only seed default permissions for a role if it currently has none,
            # preserving any Admin customisations made later.
            existing = conn.execute(
                "SELECT COUNT(*) AS cnt FROM role_permissions WHERE role_id = ?",
                (role_id,),
            ).fetchone()
            if int(existing["cnt"]) == 0:
                for perm_key in perm_keys:
                    conn.execute(
                        "INSERT OR IGNORE INTO role_permissions (role_id, permission_id) VALUES (?, ?)",
                        (role_id, perm_ids[perm_key]),
                    )

        for key, value in DEFAULT_SETTINGS:
            conn.execute(
                "INSERT OR IGNORE INTO app_settings (setting_key, setting_value) VALUES (?, ?)",
                (key, value),
            )

    logger.info("Initial database seed verified")
