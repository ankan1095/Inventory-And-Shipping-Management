"""Controller layer mediating bridge calls to InventoryService."""

from __future__ import annotations

import logging
from typing import Any

from app.core.validators import ValidationError
from app.services.auth_service import AuthenticationError, AuthorizationError, ConflictError
from app.services.inventory_service import InventoryService, NotFoundError

logger = logging.getLogger("isms.controllers.inventory")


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


class InventoryController:
    """Validates bridge input shapes and routes inventory actions to InventoryService."""

    def __init__(self, inventory_service: InventoryService) -> None:
        self._svc = inventory_service

    def list_categories(
        self, include_inactive: bool = True, search: str = ""
    ) -> dict[str, Any]:
        try:
            return _ok(
                self._svc.list_categories(
                    include_inactive=bool(include_inactive),
                    search=str(search or ""),
                )
            )
        except _HANDLED_ERRORS as exc:
            return _err(str(exc))
        except Exception:
            logger.exception("Failed to list categories")
            return _err("Unable to load categories.")

    def save_category(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(payload, dict):
            return _err("Invalid category payload.")
        try:
            cat_id = payload.get("id")
            if cat_id in (None, "", 0):
                result = self._svc.create_category(
                    category_name=payload.get("category_name", ""),
                    description=payload.get("description", ""),
                    is_active=bool(payload.get("is_active", True)),
                )
            else:
                result = self._svc.update_category(
                    int(cat_id),
                    category_name=payload.get("category_name", ""),
                    description=payload.get("description", ""),
                    is_active=bool(payload.get("is_active", True)),
                )
            return _ok(result)
        except _HANDLED_ERRORS as exc:
            return _err(str(exc))
        except (TypeError, ValueError):
            return _err("Invalid category ID.")
        except Exception:
            logger.exception("Failed to save category")
            return _err("Unable to save category.")

    def set_category_active(self, category_id: int, is_active: bool) -> dict[str, Any]:
        try:
            if not isinstance(category_id, int) or category_id <= 0:
                return _err("Invalid category ID.")
            return _ok(self._svc.set_category_active(category_id, bool(is_active)))
        except _HANDLED_ERRORS as exc:
            return _err(str(exc))
        except Exception:
            logger.exception("Failed to update category status")
            return _err("Unable to update category status.")

    def list_suppliers(
        self, include_inactive: bool = True, search: str = ""
    ) -> dict[str, Any]:
        try:
            return _ok(
                self._svc.list_suppliers(
                    include_inactive=bool(include_inactive),
                    search=str(search or ""),
                )
            )
        except _HANDLED_ERRORS as exc:
            return _err(str(exc))
        except Exception:
            logger.exception("Failed to list suppliers")
            return _err("Unable to load suppliers.")

    def save_supplier(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(payload, dict):
            return _err("Invalid supplier payload.")
        try:
            sup_id = payload.get("id")
            if sup_id in (None, "", 0):
                result = self._svc.create_supplier(
                    supplier_name=payload.get("supplier_name", ""),
                    contact_person=payload.get("contact_person", ""),
                    phone=payload.get("phone", ""),
                    email=payload.get("email", ""),
                    address=payload.get("address", ""),
                    is_active=bool(payload.get("is_active", True)),
                )
            else:
                result = self._svc.update_supplier(
                    int(sup_id),
                    supplier_name=payload.get("supplier_name", ""),
                    contact_person=payload.get("contact_person", ""),
                    phone=payload.get("phone", ""),
                    email=payload.get("email", ""),
                    address=payload.get("address", ""),
                    is_active=bool(payload.get("is_active", True)),
                )
            return _ok(result)
        except _HANDLED_ERRORS as exc:
            return _err(str(exc))
        except (TypeError, ValueError):
            return _err("Invalid supplier ID.")
        except Exception:
            logger.exception("Failed to save supplier")
            return _err("Unable to save supplier.")

    def set_supplier_active(self, supplier_id: int, is_active: bool) -> dict[str, Any]:
        try:
            if not isinstance(supplier_id, int) or supplier_id <= 0:
                return _err("Invalid supplier ID.")
            return _ok(self._svc.set_supplier_active(supplier_id, bool(is_active)))
        except _HANDLED_ERRORS as exc:
            return _err(str(exc))
        except Exception:
            logger.exception("Failed to update supplier status")
            return _err("Unable to update supplier status.")

    def list_products(self, filters: dict[str, Any] | None = None) -> dict[str, Any]:
        filters = filters or {}
        if not isinstance(filters, dict):
            return _err("Invalid product filters.")
        try:
            cat_raw = filters.get("category_id")
            sup_raw = filters.get("supplier_id")
            cat_id = int(cat_raw) if cat_raw not in (None, "", "all") else None
            sup_id = int(sup_raw) if sup_raw not in (None, "", "all") else None
            return _ok(
                self._svc.list_products(
                    search=str(filters.get("search", "")),
                    category_id=cat_id,
                    supplier_id=sup_id,
                    stock_status=str(filters.get("stock_status", "all")),
                    active_filter=str(filters.get("active_filter", "all")),
                    sort_by=str(filters.get("sort_by", "name")),
                )
            )
        except _HANDLED_ERRORS as exc:
            return _err(str(exc))
        except (TypeError, ValueError):
            return _err("Invalid product filter value.")
        except Exception:
            logger.exception("Failed to list products")
            return _err("Unable to load products.")

    def save_product(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(payload, dict):
            return _err("Invalid product payload.")
        try:
            prod_id = payload.get("id")
            if prod_id in (None, "", 0):
                result = self._svc.create_product(
                    sku=payload.get("sku", ""),
                    product_name=payload.get("product_name", ""),
                    category_id=payload.get("category_id"),
                    supplier_id=payload.get("supplier_id"),
                    description=payload.get("description", ""),
                    purchase_price=payload.get("purchase_price"),
                    selling_price=payload.get("selling_price"),
                    opening_stock=payload.get("opening_stock", 0),
                    low_stock_threshold=payload.get("low_stock_threshold"),
                    is_active=bool(payload.get("is_active", True)),
                )
            else:
                result = self._svc.update_product(
                    int(prod_id),
                    sku=payload.get("sku", ""),
                    product_name=payload.get("product_name", ""),
                    category_id=payload.get("category_id"),
                    supplier_id=payload.get("supplier_id"),
                    description=payload.get("description", ""),
                    purchase_price=payload.get("purchase_price"),
                    selling_price=payload.get("selling_price"),
                    low_stock_threshold=payload.get("low_stock_threshold", 10),
                    is_active=bool(payload.get("is_active", True)),
                )
            return _ok(result)
        except _HANDLED_ERRORS as exc:
            return _err(str(exc))
        except (TypeError, ValueError):
            return _err("Invalid product ID.")
        except Exception:
            logger.exception("Failed to save product")
            return _err("Unable to save product.")

    def set_product_active(self, product_id: int, is_active: bool) -> dict[str, Any]:
        try:
            if not isinstance(product_id, int) or product_id <= 0:
                return _err("Invalid product ID.")
            return _ok(self._svc.set_product_active(product_id, bool(is_active)))
        except _HANDLED_ERRORS as exc:
            return _err(str(exc))
        except Exception:
            logger.exception("Failed to update product status")
            return _err("Unable to update product status.")

    def record_stock_movement(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(payload, dict):
            return _err("Invalid stock movement payload.")
        try:
            ref_id = payload.get("reference_id")
            clean_ref_id = int(ref_id) if ref_id not in (None, "") else None
            return _ok(
                self._svc.record_stock_movement(
                    product_id=payload.get("product_id"),
                    movement_type=payload.get("movement_type", ""),
                    quantity=payload.get("quantity"),
                    reason=payload.get("reason", ""),
                    reference_type=payload.get("reference_type", "MANUAL"),
                    reference_id=clean_ref_id,
                )
            )
        except _HANDLED_ERRORS as exc:
            return _err(str(exc))
        except (TypeError, ValueError):
            return _err("Invalid stock movement parameters.")
        except Exception:
            logger.exception("Failed to record stock movement")
            return _err("Unable to update stock.")

    def list_stock_movements(self, filters: dict[str, Any] | None = None) -> dict[str, Any]:
        filters = filters or {}
        if not isinstance(filters, dict):
            return _err("Invalid movement filters.")
        try:
            pid_raw = filters.get("product_id")
            pid = int(pid_raw) if pid_raw not in (None, "", "all") else None
            limit = int(filters.get("limit", 200))
            return _ok(
                self._svc.list_stock_movements(
                    product_id=pid,
                    movement_type=str(filters.get("movement_type", "all")),
                    search=str(filters.get("search", "")),
                    limit=limit,
                )
            )
        except _HANDLED_ERRORS as exc:
            return _err(str(exc))
        except (TypeError, ValueError):
            return _err("Invalid stock movement filter.")
        except Exception:
            logger.exception("Failed to list stock movements")
            return _err("Unable to load stock movement history.")

    def get_inventory_summary(self) -> dict[str, Any]:
        try:
            return _ok(self._svc.get_inventory_summary())
        except _HANDLED_ERRORS as exc:
            return _err(str(exc))
        except Exception:
            logger.exception("Failed to load inventory summary")
            return _err("Unable to load inventory summary.")
