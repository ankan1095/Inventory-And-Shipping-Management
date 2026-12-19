"""Parameterized SQLite repository for active catalogue, persistent cart, and orders."""

from __future__ import annotations

import sqlite3
from typing import Any

from app.core.security import utc_now_iso
from app.models.order import CartItem, OrderItem, OrderRecord

_CATALOGUE_SORT_ALLOWLIST = {
    "name": "p.product_name ASC",
    "price_asc": "p.selling_price ASC",
    "price_desc": "p.selling_price DESC",
    "stock": "p.stock_quantity DESC",
}


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class OrderRepository:
    """Data access methods for customer shopping, persistent carts, and order lifecycle."""

    @staticmethod
    def _row_to_cart_item(row: sqlite3.Row) -> CartItem:
        price = round(float(row["selling_price"]), 2)
        qty = int(row["quantity"])
        return CartItem(
            id=int(row["id"]),
            customer_id=int(row["customer_id"]),
            product_id=int(row["product_id"]),
            sku=str(row["sku"]),
            product_name=str(row["product_name"]),
            category_name=str(row["category_name"]),
            selling_price=price,
            quantity=qty,
            available_stock=int(row["stock_quantity"]),
            is_active=bool(row["is_active"]),
            line_total=round(price * qty, 2),
        )

    @staticmethod
    def _row_to_order_item(row: sqlite3.Row) -> OrderItem:
        return OrderItem(
            id=int(row["id"]),
            order_id=int(row["order_id"]),
            product_id=int(row["product_id"]),
            product_name_snapshot=str(row["product_name_snapshot"]),
            sku_snapshot=str(row["sku_snapshot"]),
            unit_price_snapshot=round(float(row["unit_price_snapshot"]), 2),
            quantity=int(row["quantity"]),
            line_total=round(float(row["line_total"]), 2),
        )

    @staticmethod
    def _row_to_order(
        row: sqlite3.Row, items: tuple[OrderItem, ...] = ()
    ) -> OrderRecord:
        return OrderRecord(
            id=int(row["id"]),
            order_number=str(row["order_number"]),
            customer_id=int(row["customer_id"]),
            customer_name=str(row["customer_name"]),
            customer_username=str(row["customer_username"]),
            order_status=str(row["order_status"]),
            subtotal=round(float(row["subtotal"]), 2),
            shipping_charge=round(float(row["shipping_charge"]), 2),
            grand_total=round(float(row["grand_total"]), 2),
            recipient_name=str(row["recipient_name"]),
            delivery_address=str(row["delivery_address"]),
            contact_number=str(row["contact_number"]),
            rejection_reason=(
                str(row["rejection_reason"])
                if row["rejection_reason"] is not None
                else None
            ),
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
            reviewed_by=int(row["reviewed_by"]) if row["reviewed_by"] is not None else None,
            reviewed_by_name=(
                str(row["reviewed_by_name"])
                if row["reviewed_by_name"] is not None
                else None
            ),
            reviewed_at=(
                str(row["reviewed_at"]) if row["reviewed_at"] is not None else None
            ),
            items=items,
        )

    # --- Customer Active Catalogue ---

    def list_active_catalogue(
        self,
        conn: sqlite3.Connection,
        *,
        search: str = "",
        category_id: int | None = None,
        sort_by: str = "name",
    ) -> list[dict[str, Any]]:
        clauses = ["p.is_active = 1"]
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

        where_sql = "WHERE " + " AND ".join(clauses)
        order_sql = _CATALOGUE_SORT_ALLOWLIST.get(
            sort_by, _CATALOGUE_SORT_ALLOWLIST["name"]
        )

        rows = conn.execute(
            f"""
            SELECT p.id, p.sku, p.product_name, p.category_id, c.category_name,
                   p.description, p.selling_price, p.stock_quantity, p.low_stock_threshold
            FROM products p
            JOIN categories c ON c.id = p.category_id
            {where_sql}
            ORDER BY {order_sql}, p.id ASC
            """,
            params,
        ).fetchall()

        results: list[dict[str, Any]] = []
        for r in rows:
            stock = int(r["stock_quantity"])
            thresh = int(r["low_stock_threshold"])
            stock_status = (
                "Out of Stock"
                if stock == 0
                else "Low Stock"
                if stock <= thresh
                else "In Stock"
            )
            results.append(
                {
                    "id": int(r["id"]),
                    "sku": str(r["sku"]),
                    "product_name": str(r["product_name"]),
                    "category_id": int(r["category_id"]),
                    "category_name": str(r["category_name"]),
                    "description": str(r["description"]),
                    "selling_price": round(float(r["selling_price"]), 2),
                    "stock_quantity": stock,
                    "stock_status": stock_status,
                }
            )
        return results

    def list_catalogue_categories(self, conn: sqlite3.Connection) -> list[dict[str, Any]]:
        rows = conn.execute(
            """
            SELECT DISTINCT c.id, c.category_name
            FROM categories c
            JOIN products p ON p.category_id = c.id
            WHERE p.is_active = 1
            ORDER BY c.category_name COLLATE NOCASE ASC
            """
        ).fetchall()
        return [
            {"id": int(r["id"]), "category_name": str(r["category_name"])}
            for r in rows
        ]

    # --- Settings ---

    def get_shipping_charge(self, conn: sqlite3.Connection) -> float:
        row = conn.execute(
            "SELECT setting_value FROM app_settings WHERE setting_key = 'default_shipping_charge'"
        ).fetchone()
        if row is None:
            return 0.0
        try:
            return round(max(0.0, float(row["setting_value"])), 2)
        except ValueError:
            return 0.0

    def set_shipping_charge(self, conn: sqlite3.Connection, amount: float) -> float:
        clean_val = f"{round(amount, 2):.2f}"
        conn.execute(
            """
            INSERT INTO app_settings (setting_key, setting_value)
            VALUES ('default_shipping_charge', ?)
            ON CONFLICT(setting_key) DO UPDATE SET setting_value = excluded.setting_value
            """,
            (clean_val,),
        )
        return round(amount, 2)

    # --- Persistent Cart ---

    def list_cart_items(
        self, conn: sqlite3.Connection, customer_id: int
    ) -> list[CartItem]:
        rows = conn.execute(
            """
            SELECT ci.id, ci.customer_id, ci.product_id, ci.quantity,
                   p.sku, p.product_name, p.selling_price, p.stock_quantity, p.is_active,
                   c.category_name
            FROM cart_items ci
            JOIN products p ON p.id = ci.product_id
            JOIN categories c ON c.id = p.category_id
            WHERE ci.customer_id = ?
            ORDER BY ci.id ASC
            """,
            (customer_id,),
        ).fetchall()
        return [self._row_to_cart_item(r) for r in rows]

    def get_cart_item(
        self, conn: sqlite3.Connection, customer_id: int, product_id: int
    ) -> CartItem | None:
        row = conn.execute(
            """
            SELECT ci.id, ci.customer_id, ci.product_id, ci.quantity,
                   p.sku, p.product_name, p.selling_price, p.stock_quantity, p.is_active,
                   c.category_name
            FROM cart_items ci
            JOIN products p ON p.id = ci.product_id
            JOIN categories c ON c.id = p.category_id
            WHERE ci.customer_id = ? AND ci.product_id = ?
            """,
            (customer_id, product_id),
        ).fetchone()
        return self._row_to_cart_item(row) if row is not None else None

    def upsert_cart_item(
        self,
        conn: sqlite3.Connection,
        *,
        customer_id: int,
        product_id: int,
        quantity: int,
    ) -> None:
        now = utc_now_iso()
        conn.execute(
            """
            INSERT INTO cart_items (customer_id, product_id, quantity, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(customer_id, product_id)
            DO UPDATE SET quantity = excluded.quantity, updated_at = excluded.updated_at
            """,
            (customer_id, product_id, quantity, now, now),
        )

    def delete_cart_item(
        self, conn: sqlite3.Connection, customer_id: int, product_id: int
    ) -> bool:
        cur = conn.execute(
            "DELETE FROM cart_items WHERE customer_id = ? AND product_id = ?",
            (customer_id, product_id),
        )
        return cur.rowcount > 0

    def clear_cart(self, conn: sqlite3.Connection, customer_id: int) -> None:
        conn.execute("DELETE FROM cart_items WHERE customer_id = ?", (customer_id,))

    # --- Orders & Snapshots ---

    def create_order(
        self,
        conn: sqlite3.Connection,
        *,
        customer_id: int,
        subtotal: float,
        shipping_charge: float,
        grand_total: float,
        recipient_name: str,
        delivery_address: str,
        contact_number: str,
        items_payload: list[dict[str, Any]],
    ) -> int:
        now = utc_now_iso()
        temp_number = f"TMP-{customer_id}-{now}"
        cur = conn.execute(
            """
            INSERT INTO orders (
                order_number, customer_id, order_status,
                subtotal, shipping_charge, grand_total,
                recipient_name, delivery_address, contact_number,
                created_at, updated_at
            )
            VALUES (?, ?, 'Pending Approval', ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                temp_number,
                customer_id,
                subtotal,
                shipping_charge,
                grand_total,
                recipient_name,
                delivery_address,
                contact_number,
                now,
                now,
            ),
        )
        order_id = int(cur.lastrowid)
        order_number = f"ORD-{now[:4]}-{order_id:05d}"
        conn.execute(
            "UPDATE orders SET order_number = ? WHERE id = ?",
            (order_number, order_id),
        )

        for item in items_payload:
            conn.execute(
                """
                INSERT INTO order_items (
                    order_id, product_id, product_name_snapshot, sku_snapshot,
                    unit_price_snapshot, quantity, line_total
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    order_id,
                    item["product_id"],
                    item["product_name_snapshot"],
                    item["sku_snapshot"],
                    item["unit_price_snapshot"],
                    item["quantity"],
                    item["line_total"],
                ),
            )

        return order_id

    def get_order_items(
        self, conn: sqlite3.Connection, order_id: int
    ) -> tuple[OrderItem, ...]:
        rows = conn.execute(
            "SELECT * FROM order_items WHERE order_id = ? ORDER BY id ASC",
            (order_id,),
        ).fetchall()
        return tuple(self._row_to_order_item(r) for r in rows)

    def get_order_by_id(
        self,
        conn: sqlite3.Connection,
        order_id: int,
        *,
        include_items: bool = True,
    ) -> OrderRecord | None:
        row = conn.execute(
            """
            SELECT o.*, u.full_name AS customer_name, u.username AS customer_username,
                   rev.full_name AS reviewed_by_name
            FROM orders o
            JOIN customers c ON c.id = o.customer_id
            JOIN users u ON u.id = c.user_id
            LEFT JOIN users rev ON rev.id = o.reviewed_by
            WHERE o.id = ?
            """,
            (order_id,),
        ).fetchone()
        if row is None:
            return None
        items = self.get_order_items(conn, order_id) if include_items else ()
        return self._row_to_order(row, items=items)

    def list_orders(
        self,
        conn: sqlite3.Connection,
        *,
        customer_id: int | None = None,
        status_filter: str = "all",
        search: str = "",
    ) -> list[OrderRecord]:
        clauses: list[str] = []
        params: list[Any] = []

        if customer_id is not None:
            clauses.append("o.customer_id = ?")
            params.append(customer_id)

        if status_filter and status_filter != "all":
            clauses.append("o.order_status = ?")
            params.append(status_filter)

        if search.strip():
            like = f"%{_escape_like(search.strip().lower())}%"
            clauses.append(
                "(LOWER(o.order_number) LIKE ? ESCAPE '\\' OR LOWER(u.full_name) LIKE ? ESCAPE '\\' OR LOWER(o.recipient_name) LIKE ? ESCAPE '\\')"
            )
            params.extend([like, like, like])

        where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        rows = conn.execute(
            f"""
            SELECT o.*, u.full_name AS customer_name, u.username AS customer_username,
                   rev.full_name AS reviewed_by_name
            FROM orders o
            JOIN customers c ON c.id = o.customer_id
            JOIN users u ON u.id = c.user_id
            LEFT JOIN users rev ON rev.id = o.reviewed_by
            {where_sql}
            ORDER BY o.id DESC
            """,
            params,
        ).fetchall()
        return [
            self._row_to_order(r, items=self.get_order_items(conn, int(r["id"])))
            for r in rows
        ]

    def transition_pending_order(
        self,
        conn: sqlite3.Connection,
        *,
        order_id: int,
        new_status: str,
        reviewed_by: int | None = None,
        rejection_reason: str | None = None,
    ) -> bool:
        now = utc_now_iso()
        reviewed_at = now if reviewed_by is not None else None
        cur = conn.execute(
            """
            UPDATE orders
            SET order_status = ?,
                rejection_reason = ?,
                reviewed_by = ?,
                reviewed_at = ?,
                updated_at = ?
            WHERE id = ? AND order_status = 'Pending Approval'
            """,
            (new_status, rejection_reason, reviewed_by, reviewed_at, now, order_id),
        )
        return cur.rowcount == 1

    def get_order_summary(self, conn: sqlite3.Connection) -> dict[str, Any]:
        row = conn.execute(
            """
            SELECT
                COUNT(*) AS total_orders,
                COALESCE(SUM(CASE WHEN order_status = 'Pending Approval' THEN 1 ELSE 0 END), 0) AS pending_orders,
                COALESCE(SUM(CASE WHEN order_status = 'Approved' THEN 1 ELSE 0 END), 0) AS approved_orders,
                COALESCE(SUM(CASE WHEN order_status = 'Rejected' THEN 1 ELSE 0 END), 0) AS rejected_orders,
                COALESCE(SUM(CASE WHEN order_status = 'Cancelled' THEN 1 ELSE 0 END), 0) AS cancelled_orders,
                COALESCE(SUM(CASE WHEN order_status = 'Completed' THEN 1 ELSE 0 END), 0) AS completed_orders
            FROM orders
            """
        ).fetchone()
        return {
            "total_orders": int(row["total_orders"]),
            "pending_orders": int(row["pending_orders"]),
            "approved_orders": int(row["approved_orders"]),
            "rejected_orders": int(row["rejected_orders"]),
            "cancelled_orders": int(row["cancelled_orders"]),
            "completed_orders": int(row["completed_orders"]),
        }
