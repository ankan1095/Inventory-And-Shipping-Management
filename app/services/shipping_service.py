"""Business logic, status transition validation, and RBAC for Shipping Management."""

from __future__ import annotations

import logging
from typing import Any

from app.core.validators import ValidationError, validate_int_value, validate_required_text
from app.database.connection import DatabaseManager
from app.models.shipping import ALLOWED_SHIPMENT_TRANSITIONS, SHIPMENT_STATUSES
from app.repositories.shipping_repository import ShippingRepository
from app.repositories.user_repository import UserRepository
from app.services.auth_service import AuthService, AuthorizationError, ConflictError
from app.services.inventory_service import NotFoundError

logger = logging.getLogger("isms.shipping")


class ShippingService:
    """Manages shipment queue, manual status transitions, timelines, and customer tracking."""

    def __init__(
        self,
        db: DatabaseManager,
        auth_service: AuthService,
        shipping_repo: ShippingRepository | None = None,
        user_repo: UserRepository | None = None,
    ) -> None:
        self._db = db
        self._auth = auth_service
        self._repo = shipping_repo or ShippingRepository()
        self._user_repo = user_repo or UserRepository()

    # --- Admin / Shipping Staff ---

    def list_shipments(
        self, *, status_filter: str = "all", search: str = ""
    ) -> list[dict[str, Any]]:
        self._auth.require_permission("shipping.view")
        with self._db.connection() as conn:
            return [
                s.to_admin_dict(include_events=True)
                for s in self._repo.list_shipments(
                    conn, status_filter=status_filter, search=search
                )
            ]

    def get_shipment_details(self, shipment_id: int) -> dict[str, Any]:
        self._auth.require_permission("shipping.view")
        clean_id = validate_int_value(shipment_id, "Shipment ID", min_value=1)
        with self._db.connection() as conn:
            shipment = self._repo.get_shipment_by_id(conn, clean_id, include_events=True)
            if shipment is None:
                raise NotFoundError("Shipment not found.")
            return shipment.to_admin_dict(include_events=True)

    def update_shipment_status(
        self, shipment_id: int, new_status: str, note: str
    ) -> dict[str, Any]:
        """Validate transition in Python and atomically update shipment + append event."""
        actor = self._auth.require_permission("shipping.update")
        clean_id = validate_int_value(shipment_id, "Shipment ID", min_value=1)
        clean_status = str(new_status or "").strip()
        if clean_status not in SHIPMENT_STATUSES:
            raise ValidationError(f"Unknown shipment status '{clean_status}'.")
        clean_note = validate_required_text(note, "Status note", 3, 300)

        with self._db.transaction() as conn:
            shipment = self._repo.get_shipment_by_id(conn, clean_id, include_events=False)
            if shipment is None:
                raise NotFoundError("Shipment not found.")

            current_status = shipment.shipment_status
            if clean_status == current_status:
                raise ValidationError(
                    f"Shipment is already in '{current_status}' status."
                )

            allowed_next = ALLOWED_SHIPMENT_TRANSITIONS.get(current_status, ())
            if clean_status not in allowed_next:
                allowed_str = ", ".join(allowed_next) if allowed_next else "none (terminal state)"
                raise ValidationError(
                    f"Invalid transition from '{current_status}' to '{clean_status}'. Allowed: {allowed_str}."
                )

            ok = self._repo.update_shipment_status_checked(
                conn,
                shipment_id=clean_id,
                expected_current_status=current_status,
                new_status=clean_status,
                note=clean_note,
                updated_by=actor.user_id,
            )
            if not ok:
                raise ConflictError(
                    "Shipment status changed concurrently; please refresh and retry."
                )

            if clean_status == "Delivered":
                self._repo.mark_order_completed_on_delivery(conn, shipment.order_id)

            self._user_repo.record_audit_log(
                conn,
                user_id=actor.user_id,
                action="SHIPMENT_STATUS_UPDATED",
                entity_type="shipment",
                entity_id=clean_id,
                details=(
                    f"Shipment {shipment.tracking_number}: {current_status} -> {clean_status}. "
                    f"Note: {clean_note}"
                ),
            )
            updated = self._repo.get_shipment_by_id(conn, clean_id, include_events=True)
            assert updated is not None
            return updated.to_admin_dict(include_events=True)

    def get_shipping_summary(self) -> dict[str, int]:
        self._auth.require_permission("shipping.view")
        with self._db.connection() as conn:
            return self._repo.get_shipping_summary(conn)

    # --- Customer Tracking (Ownership & Privacy Enforced) ---

    def list_my_shipments(self, *, search: str = "") -> list[dict[str, Any]]:
        self._auth.require_permission("customer.track")
        customer_id = self._auth.require_customer_id()
        with self._db.connection() as conn:
            return [
                s.to_customer_dict(include_events=True)
                for s in self._repo.list_shipments(
                    conn, customer_id=customer_id, search=search
                )
            ]

    def get_my_shipment_details(self, shipment_id: int) -> dict[str, Any]:
        self._auth.require_permission("customer.track")
        customer_id = self._auth.require_customer_id()
        clean_id = validate_int_value(shipment_id, "Shipment ID", min_value=1)
        with self._db.connection() as conn:
            shipment = self._repo.get_shipment_by_id(conn, clean_id, include_events=True)
            if shipment is None:
                raise NotFoundError("Shipment not found.")
            if shipment.customer_id != customer_id:
                raise AuthorizationError(
                    "You do not have permission to view this shipment."
                )
            return shipment.to_customer_dict(include_events=True)
