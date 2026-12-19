"""Report calculations, RBAC privacy enforcement, and Audit Log viewer service."""

from __future__ import annotations

import re
from typing import Any

from app.core.validators import ValidationError
from app.database.connection import DatabaseManager
from app.database.seed import ROLE_ADMIN
from app.repositories.report_repository import ReportRepository
from app.services.auth_service import AuthService

_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _validate_optional_date(value: object, label: str) -> str:
    if value is None or (isinstance(value, str) and not value.strip()):
        return ""
    if not isinstance(value, str) or not _DATE_RE.match(value.strip()):
        raise ValidationError(f"{label} must be formatted as YYYY-MM-DD.")
    return value.strip()


class ReportService:
    """Computes live SQLite reports and enforces RBAC + purchase-price privacy."""

    def __init__(
        self,
        db: DatabaseManager,
        auth_service: AuthService,
        report_repo: ReportRepository | None = None,
    ) -> None:
        self._db = db
        self._auth = auth_service
        self._repo = report_repo or ReportRepository()

    def _can_view_purchase_prices(self) -> bool:
        session = self._auth.get_session_or_raise()
        return session.role_name == ROLE_ADMIN or session.has_permission("products.manage")

    def get_inventory_report(
        self,
        *,
        category_id: int | None = None,
        stock_status: str = "all",
        active_filter: str = "all",
    ) -> dict[str, Any]:
        self._auth.require_permission("reports.view")
        include_cost = self._can_view_purchase_prices()

        with self._db.connection() as conn:
            rows = self._repo.query_inventory_report(
                conn,
                category_id=category_id,
                stock_status=stock_status,
                active_filter=active_filter,
            )

        sanitized_rows: list[dict[str, Any]] = []
        total_units = 0
        low_count = 0
        out_count = 0
        total_cost = 0.0
        total_selling = 0.0

        for r in rows:
            total_units += r["stock_quantity"]
            if r["stock_status"] == "Low Stock":
                low_count += 1
            elif r["stock_status"] == "Out of Stock":
                out_count += 1
            total_selling = round(total_selling + r["selling_valuation"], 2)
            if include_cost:
                total_cost = round(total_cost + r["cost_valuation"], 2)
                sanitized_rows.append(r)
            else:
                clean = dict(r)
                clean.pop("purchase_price", None)
                clean.pop("cost_valuation", None)
                sanitized_rows.append(clean)

        summary: dict[str, Any] = {
            "total_skus": len(sanitized_rows),
            "total_units": total_units,
            "low_stock_count": low_count,
            "out_of_stock_count": out_count,
            "total_selling_valuation": total_selling,
            "include_cost_data": include_cost,
        }
        if include_cost:
            summary["total_cost_valuation"] = total_cost

        return {
            "report_type": "inventory",
            "filters": {
                "category_id": category_id,
                "stock_status": stock_status,
                "active_filter": active_filter,
            },
            "summary": summary,
            "rows": sanitized_rows,
        }

    def get_orders_report(
        self,
        *,
        date_from: str = "",
        date_to: str = "",
        status_filter: str = "all",
    ) -> dict[str, Any]:
        self._auth.require_permission("reports.view")
        clean_from = _validate_optional_date(date_from, "Start date")
        clean_to = _validate_optional_date(date_to, "End date")
        if clean_from and clean_to and clean_from > clean_to:
            raise ValidationError("Start date cannot be after end date.")

        with self._db.connection() as conn:
            rows = self._repo.query_orders_report(
                conn,
                date_from=clean_from,
                date_to=clean_to,
                status_filter=status_filter,
            )

        pending_count = sum(1 for r in rows if r["order_status"] == "Pending Approval")
        approved_or_completed = [
            r for r in rows if r["order_status"] in {"Approved", "Completed"}
        ]
        rejected_or_cancelled = sum(
            1 for r in rows if r["order_status"] in {"Rejected", "Cancelled"}
        )
        confirmed_revenue = round(
            sum(r["grand_total"] for r in approved_or_completed), 2
        )
        gross_total = round(sum(r["grand_total"] for r in rows), 2)
        total_items_qty = sum(r["total_quantity"] for r in rows)

        return {
            "report_type": "orders",
            "filters": {
                "date_from": clean_from,
                "date_to": clean_to,
                "status_filter": status_filter,
            },
            "summary": {
                "total_orders": len(rows),
                "pending_count": pending_count,
                "approved_or_completed_count": len(approved_or_completed),
                "rejected_or_cancelled_count": rejected_or_cancelled,
                "total_items_quantity": total_items_qty,
                "confirmed_revenue": confirmed_revenue,
                "gross_ordered_total": gross_total,
            },
            "rows": rows,
        }

    def get_shipping_report(
        self,
        *,
        date_from: str = "",
        date_to: str = "",
        status_filter: str = "all",
    ) -> dict[str, Any]:
        self._auth.require_permission("reports.view")
        clean_from = _validate_optional_date(date_from, "Start date")
        clean_to = _validate_optional_date(date_to, "End date")
        if clean_from and clean_to and clean_from > clean_to:
            raise ValidationError("Start date cannot be after end date.")

        with self._db.connection() as conn:
            rows = self._repo.query_shipping_report(
                conn,
                date_from=clean_from,
                date_to=clean_to,
                status_filter=status_filter,
            )

        delivered_count = sum(1 for r in rows if r["shipment_status"] == "Delivered")
        failed_or_returned = sum(
            1 for r in rows if r["shipment_status"] in {"Delivery Failed", "Returned"}
        )
        in_progress = len(rows) - delivered_count - failed_or_returned
        total_charges = round(sum(r["shipping_charge"] for r in rows), 2)

        return {
            "report_type": "shipping",
            "filters": {
                "date_from": clean_from,
                "date_to": clean_to,
                "status_filter": status_filter,
            },
            "summary": {
                "total_shipments": len(rows),
                "in_progress_count": in_progress,
                "delivered_count": delivered_count,
                "failed_or_returned_count": failed_or_returned,
                "total_shipping_charges": total_charges,
            },
            "rows": rows,
        }

    def list_audit_logs(
        self,
        *,
        action: str = "all",
        actor: str = "",
        date_from: str = "",
        date_to: str = "",
        limit: int = 300,
    ) -> dict[str, Any]:
        self._auth.require_permission("audit.view")
        clean_from = _validate_optional_date(date_from, "Start date")
        clean_to = _validate_optional_date(date_to, "End date")
        if clean_from and clean_to and clean_from > clean_to:
            raise ValidationError("Start date cannot be after end date.")

        with self._db.connection() as conn:
            logs = self._repo.query_audit_logs(
                conn,
                action=str(action or "all"),
                actor=str(actor or ""),
                date_from=clean_from,
                date_to=clean_to,
                limit=limit,
            )
            actions = self._repo.list_audit_actions(conn)

        return {"logs": logs, "actions": actions}
