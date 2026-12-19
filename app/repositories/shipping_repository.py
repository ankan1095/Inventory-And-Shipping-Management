"""Parameterized SQLite repository for shipments and immutable shipment events."""

from __future__ import annotations

import secrets
import sqlite3
from typing import Any

from app.core.security import utc_now_iso
from app.models.shipping import ShipmentEvent, ShipmentRecord


def _escape_like(term: str) -> str:
    return term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


class ShippingRepository:
    """Data access methods for shipments and chronological shipment_events."""

    @staticmethod
    def _row_to_event(row: sqlite3.Row) -> ShipmentEvent:
        return ShipmentEvent(
            id=int(row["id"]),
            shipment_id=int(row["shipment_id"]),
            previous_status=(
                str(row["previous_status"])
                if row["previous_status"] is not None
                else None
            ),
            status=str(row["status"]),
            note=str(row["note"]),
            updated_by=int(row["updated_by"]),
            updated_by_name=str(row["updated_by_name"]),
            updated_by_role=str(row["updated_by_role"]),
            created_at=str(row["created_at"]),
        )

    @staticmethod
    def _row_to_shipment(
        row: sqlite3.Row, events: tuple[ShipmentEvent, ...] = ()
    ) -> ShipmentRecord:
        return ShipmentRecord(
            id=int(row["id"]),
            order_id=int(row["order_id"]),
            order_number=str(row["order_number"]),
            customer_id=int(row["customer_id"]),
            customer_name=str(row["customer_name"]),
            tracking_number=str(row["tracking_number"]),
            recipient_name=str(row["recipient_name"]),
            delivery_address=str(row["delivery_address"]),
            contact_number=str(row["contact_number"]),
            shipping_charge=round(float(row["shipping_charge"]), 2),
            shipment_status=str(row["shipment_status"]),
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
            events=events,
        )

    def generate_unique_tracking_number(
        self, conn: sqlite3.Connection, order_id: int
    ) -> str:
        date_part = utc_now_iso()[:10].replace("-", "")
        for _ in range(10):
            candidate = f"TRK-{date_part}-{order_id:05d}-{secrets.token_hex(2).upper()}"
            exists = conn.execute(
                "SELECT 1 FROM shipments WHERE tracking_number = ?",
                (candidate,),
            ).fetchone()
            if exists is None:
                return candidate
        raise RuntimeError("Unable to generate a unique tracking number.")

    def create_shipment_for_order(
        self,
        conn: sqlite3.Connection,
        *,
        order_id: int,
        recipient_name: str,
        delivery_address: str,
        contact_number: str,
        shipping_charge: float,
        created_by: int,
        initial_note: str = "Shipment automatically created upon order approval.",
    ) -> int:
        now = utc_now_iso()
        tracking_number = self.generate_unique_tracking_number(conn, order_id)
        cur = conn.execute(
            """
            INSERT INTO shipments (
                order_id, tracking_number, recipient_name, delivery_address,
                contact_number, shipping_charge, shipment_status, created_at, updated_at
            )
            VALUES (?, ?, ?, ?, ?, ?, 'Shipment Created', ?, ?)
            """,
            (
                order_id,
                tracking_number,
                recipient_name,
                delivery_address,
                contact_number,
                round(float(shipping_charge), 2),
                now,
                now,
            ),
        )
        shipment_id = int(cur.lastrowid)
        conn.execute(
            """
            INSERT INTO shipment_events (
                shipment_id, previous_status, status, note, updated_by, created_at
            )
            VALUES (?, NULL, 'Shipment Created', ?, ?, ?)
            """,
            (shipment_id, initial_note, created_by, now),
        )
        return shipment_id

    def get_events_for_shipment(
        self, conn: sqlite3.Connection, shipment_id: int
    ) -> tuple[ShipmentEvent, ...]:
        rows = conn.execute(
            """
            SELECT se.*, u.full_name AS updated_by_name, r.role_name AS updated_by_role
            FROM shipment_events se
            JOIN users u ON u.id = se.updated_by
            JOIN roles r ON r.id = u.role_id
            WHERE se.shipment_id = ?
            ORDER BY se.id DESC
            """,
            (shipment_id,),
        ).fetchall()
        return tuple(self._row_to_event(r) for r in rows)

    def get_shipment_by_id(
        self,
        conn: sqlite3.Connection,
        shipment_id: int,
        *,
        include_events: bool = True,
    ) -> ShipmentRecord | None:
        row = conn.execute(
            """
            SELECT s.*, o.order_number, o.customer_id, u.full_name AS customer_name
            FROM shipments s
            JOIN orders o ON o.id = s.order_id
            JOIN customers c ON c.id = o.customer_id
            JOIN users u ON u.id = c.user_id
            WHERE s.id = ?
            """,
            (shipment_id,),
        ).fetchone()
        if row is None:
            return None
        events = self.get_events_for_shipment(conn, shipment_id) if include_events else ()
        return self._row_to_shipment(row, events=events)

    def get_shipment_by_order_id(
        self,
        conn: sqlite3.Connection,
        order_id: int,
        *,
        include_events: bool = True,
    ) -> ShipmentRecord | None:
        row = conn.execute(
            """
            SELECT s.*, o.order_number, o.customer_id, u.full_name AS customer_name
            FROM shipments s
            JOIN orders o ON o.id = s.order_id
            JOIN customers c ON c.id = o.customer_id
            JOIN users u ON u.id = c.user_id
            WHERE s.order_id = ?
            """,
            (order_id,),
        ).fetchone()
        if row is None:
            return None
        events = (
            self.get_events_for_shipment(conn, int(row["id"])) if include_events else ()
        )
        return self._row_to_shipment(row, events=events)

    def list_shipments(
        self,
        conn: sqlite3.Connection,
        *,
        customer_id: int | None = None,
        status_filter: str = "all",
        search: str = "",
    ) -> list[ShipmentRecord]:
        clauses: list[str] = []
        params: list[Any] = []

        if customer_id is not None:
            clauses.append("o.customer_id = ?")
            params.append(customer_id)

        if status_filter and status_filter != "all":
            clauses.append("s.shipment_status = ?")
            params.append(status_filter)

        if search.strip():
            like = f"%{_escape_like(search.strip().lower())}%"
            clauses.append(
                "(LOWER(s.tracking_number) LIKE ? ESCAPE '\\' OR LOWER(o.order_number) LIKE ? ESCAPE '\\' OR LOWER(s.recipient_name) LIKE ? ESCAPE '\\' OR LOWER(u.full_name) LIKE ? ESCAPE '\\')"
            )
            params.extend([like, like, like, like])

        where_sql = ("WHERE " + " AND ".join(clauses)) if clauses else ""
        rows = conn.execute(
            f"""
            SELECT s.*, o.order_number, o.customer_id, u.full_name AS customer_name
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
            self._row_to_shipment(
                r, events=self.get_events_for_shipment(conn, int(r["id"]))
            )
            for r in rows
        ]

    def update_shipment_status_checked(
        self,
        conn: sqlite3.Connection,
        *,
        shipment_id: int,
        expected_current_status: str,
        new_status: str,
        note: str,
        updated_by: int,
    ) -> bool:
        now = utc_now_iso()
        cur = conn.execute(
            """
            UPDATE shipments
            SET shipment_status = ?, updated_at = ?
            WHERE id = ? AND shipment_status = ?
            """,
            (new_status, now, shipment_id, expected_current_status),
        )
        if cur.rowcount != 1:
            return False

        conn.execute(
            """
            INSERT INTO shipment_events (
                shipment_id, previous_status, status, note, updated_by, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (shipment_id, expected_current_status, new_status, note, updated_by, now),
        )
        return True

    def mark_order_completed_on_delivery(
        self, conn: sqlite3.Connection, order_id: int
    ) -> None:
        conn.execute(
            """
            UPDATE orders
            SET order_status = 'Completed', updated_at = ?
            WHERE id = ? AND order_status = 'Approved'
            """,
            (utc_now_iso(), order_id),
        )

    def get_shipping_summary(self, conn: sqlite3.Connection) -> dict[str, int]:
        row = conn.execute(
            """
            SELECT
                COUNT(*) AS total_shipments,
                COALESCE(SUM(CASE WHEN shipment_status IN ('Shipment Created', 'Packed') THEN 1 ELSE 0 END), 0) AS pending_dispatch,
                COALESCE(SUM(CASE WHEN shipment_status IN ('Shipped', 'Out for Delivery') THEN 1 ELSE 0 END), 0) AS in_transit,
                COALESCE(SUM(CASE WHEN shipment_status NOT IN ('Delivered', 'Returned') THEN 1 ELSE 0 END), 0) AS in_progress,
                COALESCE(SUM(CASE WHEN shipment_status = 'Delivered' THEN 1 ELSE 0 END), 0) AS delivered,
                COALESCE(SUM(CASE WHEN shipment_status IN ('Delivery Failed', 'Returned') THEN 1 ELSE 0 END), 0) AS failed_or_returned
            FROM shipments
            """
        ).fetchone()
        return {
            "total_shipments": int(row["total_shipments"]),
            "pending_dispatch": int(row["pending_dispatch"]),
            "in_transit": int(row["in_transit"]),
            "in_progress": int(row["in_progress"]),
            "delivered": int(row["delivered"]),
            "failed_or_returned": int(row["failed_or_returned"]),
        }
