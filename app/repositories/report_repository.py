"""Parameterized SQLite queries for Inventory, Orders, Shipping reports, and Audit Logs."""

from __future__ import annotations

import sqlite3
from typing import Any


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class ReportRepository:
    """Read-only SQLite report and audit log queries."""

    def query_inventory_report(
        self,
        conn: sqlite3.Connection,
        *,
        category_id: int | None = None,
        stock_status: str = "all",
        active_filter: str = "all",
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []

        if category_id is not None:
            clauses.append("p.category_id = ?")
            params.append(category_id)

        if active_filter == "active":
            clauses.append("p.is_active = 1")
        elif active_filter == "inactive":
            clauses.append("p.is_active = 0")

        if stock_status == "out_of_stock":
            clauses.append("p.stock_quantity = 0")
        elif stock_status == "low_stock":
            clauses.append("p.stock_quantity > 0 AND p.stock_quantity <= p.low_stock_threshold")
        elif stock_status == "in_stock":
            clauses.append("p.stock_quantity > p.low_stock_threshold")

        where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        rows = conn.execute(
            f"""
            SELECT p.id, p.sku, p.product_name, c.category_name,
                   COALESCE(s.supplier_name, '-') AS supplier_name,
                   p.purchase_price, p.selling_price, p.stock_quantity,
                   p.low_stock_threshold, p.is_active
            FROM products p
            JOIN categories c ON c.id = p.category_id
            LEFT JOIN suppliers s ON s.id = p.supplier_id
            {where_sql}
            ORDER BY p.product_name COLLATE NOCASE ASC, p.id ASC
            """,
            params,
        ).fetchall()

        results: list[dict[str, Any]] = []
        for r in rows:
            qty = int(r["stock_quantity"])
            thresh = int(r["low_stock_threshold"])
            purchase = round(float(r["purchase_price"]), 2)
            selling = round(float(r["selling_price"]), 2)
            status_label = (
                "Out of Stock" if qty == 0 else "Low Stock" if qty <= thresh else "In Stock"
            )
            results.append(
                {
                    "id": int(r["id"]),
                    "sku": str(r["sku"]),
                    "product_name": str(r["product_name"]),
                    "category_name": str(r["category_name"]),
                    "supplier_name": str(r["supplier_name"]),
                    "purchase_price": purchase,
                    "selling_price": selling,
                    "stock_quantity": qty,
                    "low_stock_threshold": thresh,
                    "stock_status": status_label,
                    "cost_valuation": round(qty * purchase, 2),
                    "selling_valuation": round(qty * selling, 2),
                    "is_active": bool(r["is_active"]),
                }
            )
        return results

    def query_orders_report(
        self,
        conn: sqlite3.Connection,
        *,
        date_from: str = "",
        date_to: str = "",
        status_filter: str = "all",
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []

        if date_from:
            clauses.append("substr(o.created_at, 1, 10) >= ?")
            params.append(date_from)
        if date_to:
            clauses.append("substr(o.created_at, 1, 10) <= ?")
            params.append(date_to)
        if status_filter and status_filter != "all":
            clauses.append("o.order_status = ?")
            params.append(status_filter)

        where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        order_rows = conn.execute(
            f"""
            SELECT o.id, o.order_number, u.full_name AS customer_name,
                   o.created_at, o.subtotal, o.shipping_charge, o.grand_total, o.order_status
            FROM orders o
            JOIN customers c ON c.id = o.customer_id
            JOIN users u ON u.id = c.user_id
            {where_sql}
            ORDER BY o.id DESC
            """,
            params,
        ).fetchall()

        results: list[dict[str, Any]] = []
        for r in order_rows:
            oid = int(r["id"])
            item_rows = conn.execute(
                """
                SELECT sku_snapshot, product_name_snapshot, quantity
                FROM order_items
                WHERE order_id = ?
                ORDER BY id ASC
                """,
                (oid,),
            ).fetchall()
            total_qty = sum(int(ir["quantity"]) for ir in item_rows)
            products_summary = ", ".join(
                f"{ir['sku_snapshot']} x{int(ir['quantity'])}" for ir in item_rows
            )
            results.append(
                {
                    "id": oid,
                    "order_number": str(r["order_number"]),
                    "customer_name": str(r["customer_name"]),
                    "created_at": str(r["created_at"]),
                    "products_summary": products_summary or "-",
                    "total_quantity": total_qty,
                    "subtotal": round(float(r["subtotal"]), 2),
                    "shipping_charge": round(float(r["shipping_charge"]), 2),
                    "grand_total": round(float(r["grand_total"]), 2),
                    "order_status": str(r["order_status"]),
                }
            )
        return results

    def query_shipping_report(
        self,
        conn: sqlite3.Connection,
        *,
        date_from: str = "",
        date_to: str = "",
        status_filter: str = "all",
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []

        if date_from:
            clauses.append("substr(s.created_at, 1, 10) >= ?")
            params.append(date_from)
        if date_to:
            clauses.append("substr(s.created_at, 1, 10) <= ?")
            params.append(date_to)
        if status_filter and status_filter != "all":
            clauses.append("s.shipment_status = ?")
            params.append(status_filter)

        where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        rows = conn.execute(
            f"""
            SELECT s.id, s.tracking_number, o.order_number, u.full_name AS customer_name,
                   s.recipient_name, s.shipping_charge, s.shipment_status,
                   s.created_at,
                   (
                       SELECT MAX(se.created_at)
                       FROM shipment_events se
                       WHERE se.shipment_id = s.id AND se.status = 'Delivered'
                   ) AS delivered_at
            FROM shipments s
            JOIN orders o ON o.id = s.order_id
            JOIN customers c ON c.id = o.customer_id
            JOIN users u ON u.id = c.user_id
            {where_sql}
            ORDER BY s.id DESC
            """,
            params,
        ).fetchall()

        return [
            {
                "id": int(r["id"]),
                "tracking_number": str(r["tracking_number"]),
                "order_number": str(r["order_number"]),
                "customer_name": str(r["customer_name"]),
                "recipient_name": str(r["recipient_name"]),
                "shipping_charge": round(float(r["shipping_charge"]), 2),
                "shipment_status": str(r["shipment_status"]),
                "created_at": str(r["created_at"]),
                "delivered_at": str(r["delivered_at"]) if r["delivered_at"] is not None else None,
            }
            for r in rows
        ]

    def query_audit_logs(
        self,
        conn: sqlite3.Connection,
        *,
        action: str = "all",
        actor: str = "",
        date_from: str = "",
        date_to: str = "",
        limit: int = 300,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []

        if action and action != "all":
            clauses.append("a.action = ?")
            params.append(action)

        if actor.strip():
            like = f"%{_escape_like(actor.strip().lower())}%"
            clauses.append(
                "(LOWER(COALESCE(u.username, '')) LIKE ? ESCAPE '\\' OR LOWER(COALESCE(u.full_name, '')) LIKE ? ESCAPE '\\' OR LOWER(a.details) LIKE ? ESCAPE '\\')"
            )
            params.extend([like, like, like])

        if date_from:
            clauses.append("substr(a.created_at, 1, 10) >= ?")
            params.append(date_from)
        if date_to:
            clauses.append("substr(a.created_at, 1, 10) <= ?")
            params.append(date_to)

        where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        params.append(max(1, min(int(limit), 1000)))

        rows = conn.execute(
            f"""
            SELECT a.id, a.user_id, COALESCE(u.username, 'system') AS actor_username,
                   COALESCE(u.full_name, 'System') AS actor_name,
                   a.action, a.entity_type, a.entity_id, a.details, a.created_at
            FROM audit_logs a
            LEFT JOIN users u ON u.id = a.user_id
            {where_sql}
            ORDER BY a.id DESC
            LIMIT ?
            """,
            params,
        ).fetchall()

        return [
            {
                "id": int(r["id"]),
                "actor_username": str(r["actor_username"]),
                "actor_name": str(r["actor_name"]),
                "action": str(r["action"]),
                "entity_type": str(r["entity_type"]),
                "entity_id": int(r["entity_id"]) if r["entity_id"] is not None else None,
                "details": str(r["details"]),
                "created_at": str(r["created_at"]),
            }
            for r in rows
        ]

    def list_audit_actions(self, conn: sqlite3.Connection) -> list[str]:
        rows = conn.execute(
            "SELECT DISTINCT action FROM audit_logs ORDER BY action ASC"
        ).fetchall()
        return [str(r["action"]) for r in rows]
