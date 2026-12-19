"""Business logic and RBAC enforcement for Inventory Management (Phase 4)."""

from __future__ import annotations

import logging
import sqlite3
from typing import Any

from app.core.validators import (
    ValidationError,
    validate_email,
    validate_int_value,
    validate_non_negative_price,
    validate_optional_phone,
    validate_optional_text,
    validate_required_text,
    validate_sku,
)
from app.database.connection import DatabaseManager
from app.repositories.inventory_repository import InventoryRepository
from app.repositories.user_repository import UserRepository
from app.services.auth_service import AuthService, ConflictError

logger = logging.getLogger("isms.inventory")

VALID_MOVEMENT_TYPES = {"IN", "OUT", "ADJUSTMENT"}


class NotFoundError(Exception):
    """Raised when a requested inventory entity does not exist."""


class InventoryService:
    """Enforces inventory business rules, atomic stock updates, and RBAC."""

    def __init__(
        self,
        db: DatabaseManager,
        auth_service: AuthService,
        inventory_repo: InventoryRepository | None = None,
        user_repo: UserRepository | None = None,
    ) -> None:
        self._db = db
        self._auth = auth_service
        self._repo = inventory_repo or InventoryRepository()
        self._user_repo = user_repo or UserRepository()

    # --- Categories ---

    def list_categories(
        self, *, include_inactive: bool = True, search: str = ""
    ) -> list[dict[str, Any]]:
        self._auth.require_permission("categories.view")
        with self._db.connection() as conn:
            return [
                c.to_dict()
                for c in self._repo.list_categories(
                    conn, include_inactive=include_inactive, search=search
                )
            ]

    def create_category(
        self, *, category_name: str, description: str = "", is_active: bool = True
    ) -> dict[str, Any]:
        actor = self._auth.require_permission("categories.manage")
        clean_name = validate_required_text(category_name, "Category name", 2, 80)
        clean_desc = validate_optional_text(description, "Description", 300)

        try:
            with self._db.transaction() as conn:
                if self._repo.get_category_by_name(conn, clean_name) is not None:
                    raise ConflictError(f"Category '{clean_name}' already exists.")
                cat_id = self._repo.create_category(
                    conn,
                    category_name=clean_name,
                    description=clean_desc,
                    is_active=bool(is_active),
                )
                self._user_repo.record_audit_log(
                    conn,
                    user_id=actor.user_id,
                    action="CATEGORY_CREATED",
                    entity_type="category",
                    entity_id=cat_id,
                    details=f"Created category '{clean_name}'.",
                )
                created = self._repo.get_category_by_id(conn, cat_id)
                assert created is not None
                return created.to_dict()
        except sqlite3.IntegrityError as exc:
            raise ConflictError(f"Category '{clean_name}' already exists.") from exc

    def update_category(
        self,
        category_id: int,
        *,
        category_name: str,
        description: str = "",
        is_active: bool = True,
    ) -> dict[str, Any]:
        actor = self._auth.require_permission("categories.manage")
        clean_name = validate_required_text(category_name, "Category name", 2, 80)
        clean_desc = validate_optional_text(description, "Description", 300)

        try:
            with self._db.transaction() as conn:
                existing = self._repo.get_category_by_id(conn, category_id)
                if existing is None:
                    raise NotFoundError("Category not found.")
                dup = self._repo.get_category_by_name(conn, clean_name)
                if dup is not None and dup.id != category_id:
                    raise ConflictError(f"Category '{clean_name}' already exists.")
                self._repo.update_category(
                    conn,
                    category_id,
                    category_name=clean_name,
                    description=clean_desc,
                    is_active=bool(is_active),
                )
                self._user_repo.record_audit_log(
                    conn,
                    user_id=actor.user_id,
                    action="CATEGORY_UPDATED",
                    entity_type="category",
                    entity_id=category_id,
                    details=f"Updated category '{clean_name}'.",
                )
                updated = self._repo.get_category_by_id(conn, category_id)
                assert updated is not None
                return updated.to_dict()
        except sqlite3.IntegrityError as exc:
            raise ConflictError(f"Category '{clean_name}' already exists.") from exc

    def set_category_active(self, category_id: int, is_active: bool) -> dict[str, Any]:
        actor = self._auth.require_permission("categories.manage")
        with self._db.transaction() as conn:
            existing = self._repo.get_category_by_id(conn, category_id)
            if existing is None:
                raise NotFoundError("Category not found.")
            self._repo.set_category_active(conn, category_id, bool(is_active))
            self._user_repo.record_audit_log(
                conn,
                user_id=actor.user_id,
                action="CATEGORY_STATUS_CHANGED",
                entity_type="category",
                entity_id=category_id,
                details=f"Set category '{existing.category_name}' active={bool(is_active)}.",
            )
            updated = self._repo.get_category_by_id(conn, category_id)
            assert updated is not None
            return updated.to_dict()

    # --- Suppliers ---

    def list_suppliers(
        self, *, include_inactive: bool = True, search: str = ""
    ) -> list[dict[str, Any]]:
        self._auth.require_permission("suppliers.view")
        with self._db.connection() as conn:
            return [
                s.to_dict()
                for s in self._repo.list_suppliers(
                    conn, include_inactive=include_inactive, search=search
                )
            ]

    def create_supplier(
        self,
        *,
        supplier_name: str,
        contact_person: str = "",
        phone: str = "",
        email: str = "",
        address: str = "",
        is_active: bool = True,
    ) -> dict[str, Any]:
        actor = self._auth.require_permission("suppliers.manage")
        clean_name = validate_required_text(supplier_name, "Supplier name", 2, 120)
        clean_contact = validate_optional_text(contact_person, "Contact person", 100)
        clean_phone = validate_optional_phone(phone)
        clean_email = validate_email(email, required=False)
        clean_address = validate_optional_text(address, "Address", 300)

        with self._db.transaction() as conn:
            if self._repo.get_supplier_by_name(conn, clean_name) is not None:
                raise ConflictError(f"Supplier '{clean_name}' already exists.")
            sup_id = self._repo.create_supplier(
                conn,
                supplier_name=clean_name,
                contact_person=clean_contact,
                phone=clean_phone,
                email=clean_email,
                address=clean_address,
                is_active=bool(is_active),
            )
            self._user_repo.record_audit_log(
                conn,
                user_id=actor.user_id,
                action="SUPPLIER_CREATED",
                entity_type="supplier",
                entity_id=sup_id,
                details=f"Created supplier '{clean_name}'.",
            )
            created = self._repo.get_supplier_by_id(conn, sup_id)
            assert created is not None
            return created.to_dict()

    def update_supplier(
        self,
        supplier_id: int,
        *,
        supplier_name: str,
        contact_person: str = "",
        phone: str = "",
        email: str = "",
        address: str = "",
        is_active: bool = True,
    ) -> dict[str, Any]:
        actor = self._auth.require_permission("suppliers.manage")
        clean_name = validate_required_text(supplier_name, "Supplier name", 2, 120)
        clean_contact = validate_optional_text(contact_person, "Contact person", 100)
        clean_phone = validate_optional_phone(phone)
        clean_email = validate_email(email, required=False)
        clean_address = validate_optional_text(address, "Address", 300)

        with self._db.transaction() as conn:
            existing = self._repo.get_supplier_by_id(conn, supplier_id)
            if existing is None:
                raise NotFoundError("Supplier not found.")
            dup = self._repo.get_supplier_by_name(conn, clean_name)
            if dup is not None and dup.id != supplier_id:
                raise ConflictError(f"Supplier '{clean_name}' already exists.")
            self._repo.update_supplier(
                conn,
                supplier_id,
                supplier_name=clean_name,
                contact_person=clean_contact,
                phone=clean_phone,
                email=clean_email,
                address=clean_address,
                is_active=bool(is_active),
            )
            self._user_repo.record_audit_log(
                conn,
                user_id=actor.user_id,
                action="SUPPLIER_UPDATED",
                entity_type="supplier",
                entity_id=supplier_id,
                details=f"Updated supplier '{clean_name}'.",
            )
            updated = self._repo.get_supplier_by_id(conn, supplier_id)
            assert updated is not None
            return updated.to_dict()

    def set_supplier_active(self, supplier_id: int, is_active: bool) -> dict[str, Any]:
        actor = self._auth.require_permission("suppliers.manage")
        with self._db.transaction() as conn:
            existing = self._repo.get_supplier_by_id(conn, supplier_id)
            if existing is None:
                raise NotFoundError("Supplier not found.")
            self._repo.set_supplier_active(conn, supplier_id, bool(is_active))
            self._user_repo.record_audit_log(
                conn,
                user_id=actor.user_id,
                action="SUPPLIER_STATUS_CHANGED",
                entity_type="supplier",
                entity_id=supplier_id,
                details=f"Set supplier '{existing.supplier_name}' active={bool(is_active)}.",
            )
            updated = self._repo.get_supplier_by_id(conn, supplier_id)
            assert updated is not None
            return updated.to_dict()

    # --- Products ---

    def list_products(
        self,
        *,
        search: str = "",
        category_id: int | None = None,
        supplier_id: int | None = None,
        stock_status: str = "all",
        active_filter: str = "all",
        sort_by: str = "name",
    ) -> list[dict[str, Any]]:
        self._auth.require_permission("products.view")
        with self._db.connection() as conn:
            return [
                p.to_dict()
                for p in self._repo.list_products(
                    conn,
                    search=search,
                    category_id=category_id,
                    supplier_id=supplier_id,
                    stock_status=stock_status,
                    active_filter=active_filter,
                    sort_by=sort_by,
                )
            ]

    def get_product(self, product_id: int) -> dict[str, Any]:
        self._auth.require_permission("products.view")
        with self._db.connection() as conn:
            product = self._repo.get_product_by_id(conn, product_id)
            if product is None:
                raise NotFoundError("Product not found.")
            return product.to_dict()

    def create_product(
        self,
        *,
        sku: str,
        product_name: str,
        category_id: int,
        supplier_id: int | None = None,
        description: str = "",
        purchase_price: float,
        selling_price: float,
        opening_stock: int = 0,
        low_stock_threshold: int | None = None,
        is_active: bool = True,
    ) -> dict[str, Any]:
        actor = self._auth.require_permission("products.manage")
        clean_sku = validate_sku(sku)
        clean_name = validate_required_text(product_name, "Product name", 2, 140)
        clean_desc = validate_optional_text(description, "Description", 800)
        clean_purchase = validate_non_negative_price(purchase_price, "Purchase price")
        clean_selling = validate_non_negative_price(selling_price, "Selling price")
        clean_stock = validate_int_value(opening_stock, "Opening stock", min_value=0)
        clean_cat_id = validate_int_value(category_id, "Category", min_value=1)
        clean_sup_id = (
            validate_int_value(supplier_id, "Supplier", min_value=1)
            if supplier_id not in (None, "", 0)
            else None
        )

        try:
            with self._db.transaction() as conn:
                if self._repo.get_product_by_sku(conn, clean_sku) is not None:
                    raise ConflictError(f"A product with SKU '{clean_sku}' already exists.")

                cat = self._repo.get_category_by_id(conn, clean_cat_id)
                if cat is None or not cat.is_active:
                    raise ValidationError("Select an active product category.")

                if clean_sup_id is not None:
                    sup = self._repo.get_supplier_by_id(conn, clean_sup_id)
                    if sup is None or not sup.is_active:
                        raise ValidationError("Select an active supplier.")

                if low_stock_threshold in (None, ""):
                    clean_threshold = self._repo.get_default_low_stock_threshold(conn)
                else:
                    clean_threshold = validate_int_value(
                        low_stock_threshold, "Low-stock threshold", min_value=0
                    )

                product_id = self._repo.create_product(
                    conn,
                    sku=clean_sku,
                    product_name=clean_name,
                    category_id=clean_cat_id,
                    supplier_id=clean_sup_id,
                    description=clean_desc,
                    purchase_price=clean_purchase,
                    selling_price=clean_selling,
                    stock_quantity=clean_stock,
                    low_stock_threshold=clean_threshold,
                    is_active=bool(is_active),
                )

                if clean_stock > 0:
                    self._repo.insert_stock_movement(
                        conn,
                        product_id=product_id,
                        movement_type="IN",
                        quantity=clean_stock,
                        previous_quantity=0,
                        new_quantity=clean_stock,
                        reason="Opening stock on product creation",
                        reference_type="PRODUCT_CREATE",
                        reference_id=product_id,
                        performed_by=actor.user_id,
                    )

                self._user_repo.record_audit_log(
                    conn,
                    user_id=actor.user_id,
                    action="PRODUCT_CREATED",
                    entity_type="product",
                    entity_id=product_id,
                    details=f"Created product '{clean_sku}' ({clean_name}) with opening stock {clean_stock}.",
                )
                created = self._repo.get_product_by_id(conn, product_id)
                assert created is not None
                return created.to_dict()
        except sqlite3.IntegrityError as exc:
            raise ConflictError(f"A product with SKU '{clean_sku}' already exists.") from exc

    def update_product(
        self,
        product_id: int,
        *,
        sku: str,
        product_name: str,
        category_id: int,
        supplier_id: int | None = None,
        description: str = "",
        purchase_price: float,
        selling_price: float,
        low_stock_threshold: int,
        is_active: bool = True,
    ) -> dict[str, Any]:
        actor = self._auth.require_permission("products.manage")
        clean_sku = validate_sku(sku)
        clean_name = validate_required_text(product_name, "Product name", 2, 140)
        clean_desc = validate_optional_text(description, "Description", 800)
        clean_purchase = validate_non_negative_price(purchase_price, "Purchase price")
        clean_selling = validate_non_negative_price(selling_price, "Selling price")
        clean_threshold = validate_int_value(
            low_stock_threshold, "Low-stock threshold", min_value=0
        )
        clean_cat_id = validate_int_value(category_id, "Category", min_value=1)
        clean_sup_id = (
            validate_int_value(supplier_id, "Supplier", min_value=1)
            if supplier_id not in (None, "", 0)
            else None
        )

        try:
            with self._db.transaction() as conn:
                existing = self._repo.get_product_by_id(conn, product_id)
                if existing is None:
                    raise NotFoundError("Product not found.")

                dup = self._repo.get_product_by_sku(conn, clean_sku)
                if dup is not None and dup.id != product_id:
                    raise ConflictError(f"A product with SKU '{clean_sku}' already exists.")

                cat = self._repo.get_category_by_id(conn, clean_cat_id)
                if cat is None or (not cat.is_active and clean_cat_id != existing.category_id):
                    raise ValidationError("Select an active product category.")

                if clean_sup_id is not None:
                    sup = self._repo.get_supplier_by_id(conn, clean_sup_id)
                    if sup is None or (not sup.is_active and clean_sup_id != existing.supplier_id):
                        raise ValidationError("Select an active supplier.")

                self._repo.update_product(
                    conn,
                    product_id,
                    sku=clean_sku,
                    product_name=clean_name,
                    category_id=clean_cat_id,
                    supplier_id=clean_sup_id,
                    description=clean_desc,
                    purchase_price=clean_purchase,
                    selling_price=clean_selling,
                    low_stock_threshold=clean_threshold,
                    is_active=bool(is_active),
                )
                self._user_repo.record_audit_log(
                    conn,
                    user_id=actor.user_id,
                    action="PRODUCT_UPDATED",
                    entity_type="product",
                    entity_id=product_id,
                    details=f"Updated product '{clean_sku}' ({clean_name}).",
                )
                updated = self._repo.get_product_by_id(conn, product_id)
                assert updated is not None
                return updated.to_dict()
        except sqlite3.IntegrityError as exc:
            raise ConflictError(f"A product with SKU '{clean_sku}' already exists.") from exc

    def set_product_active(self, product_id: int, is_active: bool) -> dict[str, Any]:
        actor = self._auth.require_permission("products.manage")
        with self._db.transaction() as conn:
            existing = self._repo.get_product_by_id(conn, product_id)
            if existing is None:
                raise NotFoundError("Product not found.")
            self._repo.set_product_active(conn, product_id, bool(is_active))
            self._user_repo.record_audit_log(
                conn,
                user_id=actor.user_id,
                action="PRODUCT_STATUS_CHANGED",
                entity_type="product",
                entity_id=product_id,
                details=f"Set product '{existing.sku}' active={bool(is_active)}.",
            )
            updated = self._repo.get_product_by_id(conn, product_id)
            assert updated is not None
            return updated.to_dict()

    # --- Stock Movements ---

    def record_stock_movement(
        self,
        *,
        product_id: int,
        movement_type: str,
        quantity: int,
        reason: str,
        reference_type: str = "MANUAL",
        reference_id: int | None = None,
    ) -> dict[str, Any]:
        """Atomically update product stock and append an immutable stock movement record."""
        actor = self._auth.require_permission("inventory.adjust")
        clean_product_id = validate_int_value(product_id, "Product", min_value=1)
        clean_type = str(movement_type or "").strip().upper()
        if clean_type not in VALID_MOVEMENT_TYPES:
            raise ValidationError("Movement type must be IN, OUT, or ADJUSTMENT.")

        clean_reason = validate_required_text(reason, "Reason", 3, 240)
        clean_ref_type = validate_optional_text(reference_type, "Reference", 60) or "MANUAL"

        if clean_type in {"IN", "OUT"}:
            clean_qty = validate_int_value(quantity, "Quantity", min_value=1)
        else:
            clean_qty = validate_int_value(quantity, "Adjustment quantity", allow_zero=False)

        with self._db.transaction() as conn:
            product = self._repo.get_product_by_id(conn, clean_product_id)
            if product is None:
                raise NotFoundError("Product not found.")

            prev_qty = product.stock_quantity
            if clean_type == "IN":
                new_qty = prev_qty + clean_qty
                stored_qty = clean_qty
            elif clean_type == "OUT":
                new_qty = prev_qty - clean_qty
                stored_qty = clean_qty
            else:
                new_qty = prev_qty + clean_qty
                stored_qty = clean_qty

            if new_qty < 0:
                raise ValidationError(
                    f"Insufficient stock for '{product.sku}': available {prev_qty}, requested change {new_qty - prev_qty}."
                )

            ok = self._repo.update_product_stock_checked(
                conn,
                product_id=clean_product_id,
                expected_previous_qty=prev_qty,
                new_qty=new_qty,
            )
            if not ok:
                raise ConflictError("Concurrent stock update detected; please retry.")

            movement_id = self._repo.insert_stock_movement(
                conn,
                product_id=clean_product_id,
                movement_type=clean_type,
                quantity=stored_qty,
                previous_quantity=prev_qty,
                new_quantity=new_qty,
                reason=clean_reason,
                reference_type=clean_ref_type.upper(),
                reference_id=reference_id,
                performed_by=actor.user_id,
            )
            self._user_repo.record_audit_log(
                conn,
                user_id=actor.user_id,
                action=f"STOCK_{clean_type}",
                entity_type="product",
                entity_id=clean_product_id,
                details=f"SKU '{product.sku}': {prev_qty} -> {new_qty} ({clean_type} {stored_qty}). Reason: {clean_reason}",
            )
            movement = self._repo.get_stock_movement_by_id(conn, movement_id)
            updated_product = self._repo.get_product_by_id(conn, clean_product_id)
            assert movement is not None and updated_product is not None
            return {
                "movement": movement.to_dict(),
                "product": updated_product.to_dict(),
            }

    def list_stock_movements(
        self,
        *,
        product_id: int | None = None,
        movement_type: str = "all",
        search: str = "",
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        self._auth.require_permission("inventory.view")
        with self._db.connection() as conn:
            return [
                m.to_dict()
                for m in self._repo.list_stock_movements(
                    conn,
                    product_id=product_id,
                    movement_type=movement_type,
                    search=search,
                    limit=limit,
                )
            ]

    def get_inventory_summary(self) -> dict[str, Any]:
        self._auth.require_permission("inventory.view")
        with self._db.connection() as conn:
            return self._repo.get_inventory_summary(conn)
