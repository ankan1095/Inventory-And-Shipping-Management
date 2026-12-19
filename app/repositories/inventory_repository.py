"""Parameterized SQLite repository for categories, suppliers, products, and stock movements."""

from __future__ import annotations

import sqlite3
from typing import Any

from app.core.security import utc_now_iso
from app.models.inventory import Category, Product, StockMovement, Supplier

_PRODUCT_SORT_ALLOWLIST = {
    "name": "p.product_name ASC",
    "sku": "p.sku ASC",
    "selling_price": "p.selling_price ASC",
    "purchase_price": "p.purchase_price ASC",
    "stock_quantity": "p.stock_quantity ASC",
    "updated_at": "p.updated_at DESC",
}


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class InventoryRepository:
    """Data access layer for inventory entities and stock movements."""

    @staticmethod
    def _row_to_category(row: sqlite3.Row) -> Category:
        return Category(
            id=int(row["id"]),
            category_name=str(row["category_name"]),
            description=str(row["description"]),
            is_active=bool(row["is_active"]),
            product_count=int(row["product_count"]) if "product_count" in row.keys() else 0,
        )

    @staticmethod
    def _row_to_supplier(row: sqlite3.Row) -> Supplier:
        return Supplier(
            id=int(row["id"]),
            supplier_name=str(row["supplier_name"]),
            contact_person=str(row["contact_person"]),
            phone=str(row["phone"]),
            email=str(row["email"]),
            address=str(row["address"]),
            is_active=bool(row["is_active"]),
            product_count=int(row["product_count"]) if "product_count" in row.keys() else 0,
        )

    @staticmethod
    def _row_to_product(row: sqlite3.Row) -> Product:
        return Product(
            id=int(row["id"]),
            sku=str(row["sku"]),
            product_name=str(row["product_name"]),
            category_id=int(row["category_id"]),
            category_name=str(row["category_name"]),
            supplier_id=int(row["supplier_id"]) if row["supplier_id"] is not None else None,
            supplier_name=str(row["supplier_name"] or ""),
            description=str(row["description"]),
            purchase_price=float(row["purchase_price"]),
            selling_price=float(row["selling_price"]),
            stock_quantity=int(row["stock_quantity"]),
            low_stock_threshold=int(row["low_stock_threshold"]),
            is_active=bool(row["is_active"]),
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
        )

    @staticmethod
    def _row_to_movement(row: sqlite3.Row) -> StockMovement:
        return StockMovement(
            id=int(row["id"]),
            product_id=int(row["product_id"]),
            sku=str(row["sku"]),
            product_name=str(row["product_name"]),
            movement_type=str(row["movement_type"]),
            quantity=int(row["quantity"]),
            previous_quantity=int(row["previous_quantity"]),
            new_quantity=int(row["new_quantity"]),
            reason=str(row["reason"]),
            reference_type=str(row["reference_type"]),
            reference_id=int(row["reference_id"]) if row["reference_id"] is not None else None,
            performed_by=int(row["performed_by"]),
            performed_by_name=str(row["performed_by_name"]),
            performed_by_username=str(row["performed_by_username"]),
            created_at=str(row["created_at"]),
        )

    # --- Categories ---

    def list_categories(
        self,
        conn: sqlite3.Connection,
        *,
        include_inactive: bool = True,
        search: str = "",
    ) -> list[Category]:
        clauses: list[str] = []
        params: list[Any] = []
        if not include_inactive:
            clauses.append("c.is_active = 1")
        if search.strip():
            like = f"%{_escape_like(search.strip().lower())}%"
            clauses.append("(LOWER(c.category_name) LIKE ? ESCAPE '\\' OR LOWER(c.description) LIKE ? ESCAPE '\\')")
            params.extend([like, like])

        where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        rows = conn.execute(
            f"""
            SELECT c.id, c.category_name, c.description, c.is_active,
                   COUNT(p.id) AS product_count
            FROM categories c
            LEFT JOIN products p ON p.category_id = c.id
            {where_sql}
            GROUP BY c.id
            ORDER BY c.category_name COLLATE NOCASE ASC
            """,
            params,
        ).fetchall()
        return [self._row_to_category(r) for r in rows]

    def get_category_by_id(self, conn: sqlite3.Connection, category_id: int) -> Category | None:
        row = conn.execute(
            """
            SELECT c.id, c.category_name, c.description, c.is_active,
                   COUNT(p.id) AS product_count
            FROM categories c
            LEFT JOIN products p ON p.category_id = c.id
            WHERE c.id = ?
            GROUP BY c.id
            """,
            (category_id,),
        ).fetchone()
        return self._row_to_category(row) if row is not None else None

    def get_category_by_name(self, conn: sqlite3.Connection, name: str) -> Category | None:
        row = conn.execute(
            "SELECT *, 0 AS product_count FROM categories WHERE LOWER(category_name) = LOWER(?)",
            (name.strip(),),
        ).fetchone()
        return self._row_to_category(row) if row is not None else None

    def create_category(
        self, conn: sqlite3.Connection, *, category_name: str, description: str, is_active: bool = True
    ) -> int:
        cur = conn.execute(
            """
            INSERT INTO categories (category_name, description, is_active)
            VALUES (?, ?, ?)
            """,
            (category_name, description, 1 if is_active else 0),
        )
        return int(cur.lastrowid)

    def update_category(
        self,
        conn: sqlite3.Connection,
        category_id: int,
        *,
        category_name: str,
        description: str,
        is_active: bool,
    ) -> None:
        conn.execute(
            """
            UPDATE categories
            SET category_name = ?, description = ?, is_active = ?
            WHERE id = ?
            """,
            (category_name, description, 1 if is_active else 0, category_id),
        )

    def set_category_active(self, conn: sqlite3.Connection, category_id: int, is_active: bool) -> None:
        conn.execute(
            "UPDATE categories SET is_active = ? WHERE id = ?",
            (1 if is_active else 0, category_id),
        )

    # --- Suppliers ---

    def list_suppliers(
        self,
        conn: sqlite3.Connection,
        *,
        include_inactive: bool = True,
        search: str = "",
    ) -> list[Supplier]:
        clauses: list[str] = []
        params: list[Any] = []
        if not include_inactive:
            clauses.append("s.is_active = 1")
        if search.strip():
            like = f"%{_escape_like(search.strip().lower())}%"
            clauses.append(
                "(LOWER(s.supplier_name) LIKE ? ESCAPE '\\' OR LOWER(s.contact_person) LIKE ? ESCAPE '\\' OR LOWER(s.email) LIKE ? ESCAPE '\\')"
            )
            params.extend([like, like, like])

        where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        rows = conn.execute(
            f"""
            SELECT s.id, s.supplier_name, s.contact_person, s.phone, s.email, s.address, s.is_active,
                   COUNT(p.id) AS product_count
            FROM suppliers s
            LEFT JOIN products p ON p.supplier_id = s.id
            {where_sql}
            GROUP BY s.id
            ORDER BY s.supplier_name COLLATE NOCASE ASC
            """,
            params,
        ).fetchall()
        return [self._row_to_supplier(r) for r in rows]

    def get_supplier_by_id(self, conn: sqlite3.Connection, supplier_id: int) -> Supplier | None:
        row = conn.execute(
            """
            SELECT s.id, s.supplier_name, s.contact_person, s.phone, s.email, s.address, s.is_active,
                   COUNT(p.id) AS product_count
            FROM suppliers s
            LEFT JOIN products p ON p.supplier_id = s.id
            WHERE s.id = ?
            GROUP BY s.id
            """,
            (supplier_id,),
        ).fetchone()
        return self._row_to_supplier(row) if row is not None else None

    def get_supplier_by_name(self, conn: sqlite3.Connection, name: str) -> Supplier | None:
        row = conn.execute(
            "SELECT *, 0 AS product_count FROM suppliers WHERE LOWER(supplier_name) = LOWER(?)",
            (name.strip(),),
        ).fetchone()
        return self._row_to_supplier(row) if row is not None else None

    def create_supplier(
        self,
        conn: sqlite3.Connection,
        *,
        supplier_name: str,
        contact_person: str,
        phone: str,
        email: str,
        address: str,
        is_active: bool = True,
    ) -> int:
        cur = conn.execute(
            """
            INSERT INTO suppliers (supplier_name, contact_person, phone, email, address, is_active)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (supplier_name, contact_person, phone, email, address, 1 if is_active else 0),
        )
        return int(cur.lastrowid)

    def update_supplier(
        self,
        conn: sqlite3.Connection,
        supplier_id: int,
        *,
        supplier_name: str,
        contact_person: str,
        phone: str,
        email: str,
        address: str,
        is_active: bool,
    ) -> None:
        conn.execute(
            """
            UPDATE suppliers
            SET supplier_name = ?, contact_person = ?, phone = ?, email = ?, address = ?, is_active = ?
            WHERE id = ?
            """,
            (supplier_name, contact_person, phone, email, address, 1 if is_active else 0, supplier_id),
        )

    def set_supplier_active(self, conn: sqlite3.Connection, supplier_id: int, is_active: bool) -> None:
        conn.execute(
            "UPDATE suppliers SET is_active = ? WHERE id = ?",
            (1 if is_active else 0, supplier_id),
        )

    # --- Products ---

    def list_products(
        self,
        conn: sqlite3.Connection,
        *,
        search: str = "",
        category_id: int | None = None,
        supplier_id: int | None = None,
        stock_status: str = "all",
        active_filter: str = "all",
        sort_by: str = "name",
    ) -> list[Product]:
        clauses: list[str] = []
        params: list[Any] = []

        if search.strip():
            like = f"%{_escape_like(search.strip().lower())}%"
            clauses.append(
                "(LOWER(p.sku) LIKE ? ESCAPE '\\' OR LOWER(p.product_name) LIKE ? ESCAPE '\\' OR LOWER(p.description) LIKE ? ESCAPE '\\')"
            )
            params.extend([like, like, like])

        if category_id is not None:
            clauses.append("p.category_id = ?")
            params.append(category_id)

        if supplier_id is not None:
            clauses.append("p.supplier_id = ?")
            params.append(supplier_id)

        if active_filter == "active":
            clauses.append("p.is_active = 1")
        elif active_filter == "inactive":
            clauses.append("p.is_active = 0")

        if stock_status == "out_of_stock":
            clauses.append("p.stock_quantity = 0")
        elif stock_status == "low_stock":
            clauses.append("p.stock_quantity > 0 AND p.stock_quantity <= p.low_stock_threshold")
        elif stock_status == "low_or_out":
            clauses.append("p.stock_quantity <= p.low_stock_threshold")
        elif stock_status == "in_stock":
            clauses.append("p.stock_quantity > p.low_stock_threshold")

        where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        order_sql = _PRODUCT_SORT_ALLOWLIST.get(sort_by, _PRODUCT_SORT_ALLOWLIST["name"])

        rows = conn.execute(
            f"""
            SELECT p.*, c.category_name, COALESCE(s.supplier_name, '') AS supplier_name
            FROM products p
            JOIN categories c ON c.id = p.category_id
            LEFT JOIN suppliers s ON s.id = p.supplier_id
            {where_sql}
            ORDER BY {order_sql}, p.id ASC
            """,
            params,
        ).fetchall()
        return [self._row_to_product(r) for r in rows]

    def get_product_by_id(self, conn: sqlite3.Connection, product_id: int) -> Product | None:
        row = conn.execute(
            """
            SELECT p.*, c.category_name, COALESCE(s.supplier_name, '') AS supplier_name
            FROM products p
            JOIN categories c ON c.id = p.category_id
            LEFT JOIN suppliers s ON s.id = p.supplier_id
            WHERE p.id = ?
            """,
            (product_id,),
        ).fetchone()
        return self._row_to_product(row) if row is not None else None

    def get_product_by_sku(self, conn: sqlite3.Connection, sku: str) -> Product | None:
        row = conn.execute(
            """
            SELECT p.*, c.category_name, COALESCE(s.supplier_name, '') AS supplier_name
            FROM products p
            JOIN categories c ON c.id = p.category_id
            LEFT JOIN suppliers s ON s.id = p.supplier_id
            WHERE UPPER(p.sku) = UPPER(?)
            """,
            (sku.strip(),),
        ).fetchone()
        return self._row_to_product(row) if row is not None else None

    def create_product(
        self,
        conn: sqlite3.Connection,
        *,
        sku: str,
        product_name: str,
        category_id: int,
        supplier_id: int | None,
        description: str,
        purchase_price: float,
        selling_price: float,
        stock_quantity: int,
        low_stock_threshold: int,
        is_active: bool = True,
    ) -> int:
        now = utc_now_iso()
        cur = conn.execute(
            """
            INSERT INTO products (
                sku, product_name, category_id, supplier_id, description,
                unit_price, purchase_price, selling_price,
                stock_quantity, low_stock_threshold, is_active, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                sku,
                product_name,
                category_id,
                supplier_id,
                description,
                selling_price,
                purchase_price,
                selling_price,
                stock_quantity,
                low_stock_threshold,
                1 if is_active else 0,
                now,
                now,
            ),
        )
        return int(cur.lastrowid)

    def update_product(
        self,
        conn: sqlite3.Connection,
        product_id: int,
        *,
        sku: str,
        product_name: str,
        category_id: int,
        supplier_id: int | None,
        description: str,
        purchase_price: float,
        selling_price: float,
        low_stock_threshold: int,
        is_active: bool,
    ) -> None:
        conn.execute(
            """
            UPDATE products
            SET sku = ?, product_name = ?, category_id = ?, supplier_id = ?,
                description = ?, unit_price = ?, purchase_price = ?, selling_price = ?,
                low_stock_threshold = ?, is_active = ?, updated_at = ?
            WHERE id = ?
            """,
            (
                sku,
                product_name,
                category_id,
                supplier_id,
                description,
                selling_price,
                purchase_price,
                selling_price,
                low_stock_threshold,
                1 if is_active else 0,
                utc_now_iso(),
                product_id,
            ),
        )

    def set_product_active(self, conn: sqlite3.Connection, product_id: int, is_active: bool) -> None:
        conn.execute(
            "UPDATE products SET is_active = ?, updated_at = ? WHERE id = ?",
            (1 if is_active else 0, utc_now_iso(), product_id),
        )

    # --- Stock Movements ---

    def update_product_stock_checked(
        self,
        conn: sqlite3.Connection,
        *,
        product_id: int,
        expected_previous_qty: int,
        new_qty: int,
    ) -> bool:
        cur = conn.execute(
            """
            UPDATE products
            SET stock_quantity = ?, updated_at = ?
            WHERE id = ? AND stock_quantity = ? AND ? >= 0
            """,
            (new_qty, utc_now_iso(), product_id, expected_previous_qty, new_qty),
        )
        return cur.rowcount == 1

    def insert_stock_movement(
        self,
        conn: sqlite3.Connection,
        *,
        product_id: int,
        movement_type: str,
        quantity: int,
        previous_quantity: int,
        new_quantity: int,
        reason: str,
        reference_type: str,
        reference_id: int | None,
        performed_by: int,
    ) -> int:
        cur = conn.execute(
            """
            INSERT INTO stock_movements (
                product_id, movement_type, quantity, previous_quantity, new_quantity,
                reason, reference_type, reference_id, performed_by, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                product_id,
                movement_type,
                quantity,
                previous_quantity,
                new_quantity,
                reason,
                reference_type,
                reference_id,
                performed_by,
                utc_now_iso(),
            ),
        )
        return int(cur.lastrowid)

    def get_stock_movement_by_id(
        self, conn: sqlite3.Connection, movement_id: int
    ) -> StockMovement | None:
        row = conn.execute(
            """
            SELECT m.*, p.sku, p.product_name,
                   u.full_name AS performed_by_name, u.username AS performed_by_username
            FROM stock_movements m
            JOIN products p ON p.id = m.product_id
            JOIN users u ON u.id = m.performed_by
            WHERE m.id = ?
            """,
            (movement_id,),
        ).fetchone()
        return self._row_to_movement(row) if row is not None else None

    def list_stock_movements(
        self,
        conn: sqlite3.Connection,
        *,
        product_id: int | None = None,
        movement_type: str = "all",
        search: str = "",
        limit: int = 200,
    ) -> list[StockMovement]:
        clauses: list[str] = []
        params: list[Any] = []

        if product_id is not None:
            clauses.append("m.product_id = ?")
            params.append(product_id)

        if movement_type in {"IN", "OUT", "ADJUSTMENT"}:
            clauses.append("m.movement_type = ?")
            params.append(movement_type)

        if search.strip():
            like = f"%{_escape_like(search.strip().lower())}%"
            clauses.append(
                "(LOWER(p.sku) LIKE ? ESCAPE '\\' OR LOWER(p.product_name) LIKE ? ESCAPE '\\' OR LOWER(m.reason) LIKE ? ESCAPE '\\' OR LOWER(m.reference_type) LIKE ? ESCAPE '\\')"
            )
            params.extend([like, like, like, like])

        where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        params.append(max(1, min(int(limit), 1000)))

        rows = conn.execute(
            f"""
            SELECT m.*, p.sku, p.product_name,
                   u.full_name AS performed_by_name, u.username AS performed_by_username
            FROM stock_movements m
            JOIN products p ON p.id = m.product_id
            JOIN users u ON u.id = m.performed_by
            {where_sql}
            ORDER BY m.id DESC
            LIMIT ?
            """,
            params,
        ).fetchall()
        return [self._row_to_movement(r) for r in rows]

    # --- Summary & Settings ---

    def get_default_low_stock_threshold(self, conn: sqlite3.Connection) -> int:
        row = conn.execute(
            "SELECT setting_value FROM app_settings WHERE setting_key = 'default_low_stock_threshold'"
        ).fetchone()
        if row is None:
            return 10
        try:
            return max(0, int(row["setting_value"]))
        except ValueError:
            return 10

    def get_inventory_summary(self, conn: sqlite3.Connection) -> dict[str, Any]:
        counts = conn.execute(
            """
            SELECT
                COUNT(*) AS total_products,
                COALESCE(SUM(CASE WHEN is_active = 1 THEN 1 ELSE 0 END), 0) AS active_products,
                COALESCE(SUM(CASE WHEN is_active = 1 AND stock_quantity = 0 THEN 1 ELSE 0 END), 0) AS out_of_stock_count,
                COALESCE(SUM(CASE WHEN is_active = 1 AND stock_quantity > 0 AND stock_quantity <= low_stock_threshold THEN 1 ELSE 0 END), 0) AS low_stock_only_count,
                COALESCE(SUM(CASE WHEN is_active = 1 AND stock_quantity <= low_stock_threshold THEN 1 ELSE 0 END), 0) AS low_or_out_count,
                COALESCE(SUM(CASE WHEN is_active = 1 AND stock_quantity > low_stock_threshold THEN 1 ELSE 0 END), 0) AS healthy_stock_count,
                COALESCE(SUM(CASE WHEN is_active = 1 THEN stock_quantity ELSE 0 END), 0) AS total_units,
                COALESCE(SUM(CASE WHEN is_active = 1 THEN stock_quantity * purchase_price ELSE 0 END), 0.0) AS total_cost_value,
                COALESCE(SUM(CASE WHEN is_active = 1 THEN stock_quantity * selling_price ELSE 0 END), 0.0) AS total_selling_value
            FROM products
            """
        ).fetchone()

        low_stock_rows = conn.execute(
            """
            SELECT p.*, c.category_name, COALESCE(s.supplier_name, '') AS supplier_name
            FROM products p
            JOIN categories c ON c.id = p.category_id
            LEFT JOIN suppliers s ON s.id = p.supplier_id
            WHERE p.is_active = 1 AND p.stock_quantity <= p.low_stock_threshold
            ORDER BY p.stock_quantity ASC, p.product_name ASC
            """
        ).fetchall()

        return {
            "total_products": int(counts["total_products"]),
            "active_products": int(counts["active_products"]),
            "out_of_stock_count": int(counts["out_of_stock_count"]),
            "low_stock_only_count": int(counts["low_stock_only_count"]),
            "low_or_out_count": int(counts["low_or_out_count"]),
            "healthy_stock_count": int(counts["healthy_stock_count"]),
            "total_units": int(counts["total_units"]),
            "total_cost_value": round(float(counts["total_cost_value"]), 2),
            "total_selling_value": round(float(counts["total_selling_value"]), 2),
            "low_stock_products": [self._row_to_product(r).to_dict() for r in low_stock_rows],
        }
