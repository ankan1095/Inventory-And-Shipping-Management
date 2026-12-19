"""Controller layer mediating bridge calls to ShippingService."""

from __future__ import annotations

import logging
from typing import Any

from app.core.validators import ValidationError
from app.services.auth_service import AuthenticationError, AuthorizationError, ConflictError
from app.services.inventory_service import NotFoundError
from app.services.shipping_service import ShippingService

logger = logging.getLogger("isms.controllers.shipping")


def _ok(data: Any = None) -> dict[str, Any]:
    return {"success": True, "data": data, "error": None}


def _err(message: str) -> dict[str, Any]:
    return {"success": False, "data": None, "error": message}


_HANDLED_ERRORS = (
    ValidationError,
    ConflictError,
    NotFoundError,
    AuthenticationError,
    AuthorizationError,
)


class ShippingController:
    """Validates bridge payloads and routes shipping actions to ShippingService."""

    def __init__(self, shipping_service: ShippingService) -> None:
        self._svc = shipping_service

    def list_shipments(self, filters: dict[str, Any] | None = None) -> dict[str, Any]:
        filters = filters or {}
        if not isinstance(filters, dict):
            return _err("Invalid shipment filters.")
        try:
            return _ok(
                self._svc.list_shipments(
                    status_filter=str(filters.get("status_filter", "all")),
                    search=str(filters.get("search", "")),
                )
            )
        except _HANDLED_ERRORS as exc:
            return _err(str(exc))
        except Exception:
            logger.exception("Failed to list shipments")
            return _err("Unable to load shipments.")

    def get_shipment_details(self, shipment_id: int) -> dict[str, Any]:
        try:
            return _ok(self._svc.get_shipment_details(shipment_id))
        except _HANDLED_ERRORS as exc:
            return _err(str(exc))
        except Exception:
            logger.exception("Failed to get shipment details")
            return _err("Unable to load shipment details.")

    def update_shipment_status(
        self, shipment_id: int, status: str, note: str
    ) -> dict[str, Any]:
        try:
            return _ok(self._svc.update_shipment_status(shipment_id, status, note))
        except _HANDLED_ERRORS as exc:
            return _err(str(exc))
        except Exception:
            logger.exception("Failed to update shipment status")
            return _err("Unable to update shipment status.")

    def get_shipping_summary(self) -> dict[str, Any]:
        try:
            return _ok(self._svc.get_shipping_summary())
        except _HANDLED_ERRORS as exc:
            return _err(str(exc))
        except Exception:
            logger.exception("Failed to load shipping summary")
            return _err("Unable to load shipping summary.")

    def list_my_shipments(self, search: str = "") -> dict[str, Any]:
        try:
            return _ok(self._svc.list_my_shipments(search=str(search or "")))
        except _HANDLED_ERRORS as exc:
            return _err(str(exc))
        except Exception:
            logger.exception("Failed to list customer shipments")
            return _err("Unable to load your shipments.")

    def get_my_shipment_details(self, shipment_id: int) -> dict[str, Any]:
        try:
            return _ok(self._svc.get_my_shipment_details(shipment_id))
        except _HANDLED_ERRORS as exc:
            return _err(str(exc))
        except Exception:
            logger.exception("Failed to load customer shipment details")
            return _err("Unable to load shipment details.")
