"""Controller layer mediating bridge calls to OrderService."""

from __future__ import annotations

import logging
from typing import Any

from app.core.validators import ValidationError
from app.services.auth_service import AuthenticationError, AuthorizationError, ConflictError
from app.services.inventory_service import NotFoundError
from app.services.order_service import OrderService

logger = logging.getLogger("isms.controllers.order")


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


class OrderController:
    """Validates bridge payloads and routes order/cart operations to OrderService."""

    def __init__(self, order_service: OrderService) -> None:
        self._svc = order_service

    def list_catalogue(self, filters: dict[str, Any] | None = None) -> dict[str, Any]:
        filters = filters or {}
        if not isinstance(filters, dict):
            return _err("Invalid catalogue filters.")
        try:
            cat_raw = filters.get("category_id")
            cat_id = int(cat_raw) if cat_raw not in (None, "", "all") else None
            return _ok(
                self._svc.list_catalogue(
                    search=str(filters.get("search", "")),
                    category_id=cat_id,
                    sort_by=str(filters.get("sort_by", "name")),
                )
            )
        except _HANDLED_ERRORS as exc:
            return _err(str(exc))
        except (TypeError, ValueError):
            return _err("Invalid category filter.")
        except Exception:
            logger.exception("Failed to list active catalogue")
            return _err("Unable to load product catalogue.")

    def get_cart(self) -> dict[str, Any]:
        try:
            return _ok(self._svc.get_cart())
        except _HANDLED_ERRORS as exc:
            return _err(str(exc))
        except Exception:
            logger.exception("Failed to read cart")
            return _err("Unable to load shopping cart.")

    def add_to_cart(self, product_id: int, quantity: int = 1) -> dict[str, Any]:
        try:
            return _ok(self._svc.add_to_cart(product_id, quantity))
        except _HANDLED_ERRORS as exc:
            return _err(str(exc))
        except Exception:
            logger.exception("Failed to add item to cart")
            return _err("Unable to add item to cart.")

    def update_cart_item(self, product_id: int, quantity: int) -> dict[str, Any]:
        try:
            return _ok(self._svc.update_cart_item(product_id, quantity))
        except _HANDLED_ERRORS as exc:
            return _err(str(exc))
        except Exception:
            logger.exception("Failed to update cart item")
            return _err("Unable to update cart item.")

    def remove_from_cart(self, product_id: int) -> dict[str, Any]:
        try:
            return _ok(self._svc.remove_from_cart(product_id))
        except _HANDLED_ERRORS as exc:
            return _err(str(exc))
        except Exception:
            logger.exception("Failed to remove cart item")
            return _err("Unable to remove item from cart.")

    def place_order(self, address_data: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(address_data, dict):
            return _err("Invalid order delivery payload.")
        try:
            return _ok(
                self._svc.place_order(
                    recipient_name=address_data.get("recipient_name", ""),
                    contact_number=address_data.get("contact_number", ""),
                    delivery_address=address_data.get("delivery_address", ""),
                )
            )
        except _HANDLED_ERRORS as exc:
            return _err(str(exc))
        except Exception:
            logger.exception("Failed to place order")
            return _err("Unable to place order.")

    def list_my_orders(self) -> dict[str, Any]:
        try:
            return _ok(self._svc.list_my_orders())
        except _HANDLED_ERRORS as exc:
            return _err(str(exc))
        except Exception:
            logger.exception("Failed to list customer orders")
            return _err("Unable to load your orders.")

    def get_my_order_details(self, order_id: int) -> dict[str, Any]:
        try:
            return _ok(self._svc.get_my_order_details(order_id))
        except _HANDLED_ERRORS as exc:
            return _err(str(exc))
        except Exception:
            logger.exception("Failed to get customer order details")
            return _err("Unable to load order details.")

    def cancel_my_order(self, order_id: int) -> dict[str, Any]:
        try:
            return _ok(self._svc.cancel_my_order(order_id))
        except _HANDLED_ERRORS as exc:
            return _err(str(exc))
        except Exception:
            logger.exception("Failed to cancel order")
            return _err("Unable to cancel order.")

    def list_orders(self, filters: dict[str, Any] | None = None) -> dict[str, Any]:
        filters = filters or {}
        if not isinstance(filters, dict):
            return _err("Invalid order filters.")
        try:
            return _ok(
                self._svc.list_orders(
                    status_filter=str(filters.get("status_filter", "all")),
                    search=str(filters.get("search", "")),
                )
            )
        except _HANDLED_ERRORS as exc:
            return _err(str(exc))
        except Exception:
            logger.exception("Failed to list orders")
            return _err("Unable to load orders.")

    def get_order_details(self, order_id: int) -> dict[str, Any]:
        try:
            return _ok(self._svc.get_order_details(order_id))
        except _HANDLED_ERRORS as exc:
            return _err(str(exc))
        except Exception:
            logger.exception("Failed to load order details")
            return _err("Unable to load order details.")

    def review_order(
        self, order_id: int, decision: str, reason: str = ""
    ) -> dict[str, Any]:
        try:
            action = str(decision or "").strip().lower()
            if action == "approve":
                return _ok(self._svc.approve_order(order_id))
            if action == "reject":
                return _ok(self._svc.reject_order(order_id, reason))
            return _err("Decision must be 'approve' or 'reject'.")
        except _HANDLED_ERRORS as exc:
            return _err(str(exc))
        except Exception:
            logger.exception("Failed to review order")
            return _err("Unable to review order.")

    def get_order_summary(self) -> dict[str, Any]:
        try:
            return _ok(self._svc.get_order_summary())
        except _HANDLED_ERRORS as exc:
            return _err(str(exc))
        except Exception:
            logger.exception("Failed to load order summary")
            return _err("Unable to load order summary.")
