"""Inventory domain models for categories, suppliers, products, and stock movements."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Category:
    id: int
    category_name: str
    description: str
    is_active: bool
    product_count: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "category_name": self.category_name,
            "description": self.description,
            "is_active": self.is_active,
            "product_count": self.product_count,
        }


@dataclass(frozen=True)
class Supplier:
    id: int
    supplier_name: str
    contact_person: str
    phone: str
    email: str
    address: str
    is_active: bool
    product_count: int = 0

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "supplier_name": self.supplier_name,
            "contact_person": self.contact_person,
            "phone": self.phone,
            "email": self.email,
            "address": self.address,
            "is_active": self.is_active,
            "product_count": self.product_count,
        }


@dataclass(frozen=True)
class Product:
    id: int
    sku: str
    product_name: str
    category_id: int
    category_name: str
    supplier_id: int | None
    supplier_name: str
    description: str
    purchase_price: float
    selling_price: float
    stock_quantity: int
    low_stock_threshold: int
    is_active: bool
    created_at: str
    updated_at: str

    @property
    def stock_status(self) -> str:
        if self.stock_quantity == 0:
            return "Out of Stock"
        if self.stock_quantity <= self.low_stock_threshold:
            return "Low Stock"
        return "In Stock"

    @property
    def is_low_stock(self) -> bool:
        return self.stock_quantity <= self.low_stock_threshold

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "sku": self.sku,
            "product_name": self.product_name,
            "category_id": self.category_id,
            "category_name": self.category_name,
            "supplier_id": self.supplier_id,
            "supplier_name": self.supplier_name,
            "description": self.description,
            "purchase_price": self.purchase_price,
            "selling_price": self.selling_price,
            "unit_price": self.selling_price,
            "stock_quantity": self.stock_quantity,
            "low_stock_threshold": self.low_stock_threshold,
            "stock_status": self.stock_status,
            "is_low_stock": self.is_low_stock,
            "is_active": self.is_active,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }


@dataclass(frozen=True)
class StockMovement:
    id: int
    product_id: int
    sku: str
    product_name: str
    movement_type: str
    quantity: int
    previous_quantity: int
    new_quantity: int
    reason: str
    reference_type: str
    reference_id: int | None
    performed_by: int
    performed_by_name: str
    performed_by_username: str
    created_at: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "product_id": self.product_id,
            "sku": self.sku,
            "product_name": self.product_name,
            "movement_type": self.movement_type,
            "quantity": self.quantity,
            "previous_quantity": self.previous_quantity,
            "new_quantity": self.new_quantity,
            "reason": self.reason,
            "reference_type": self.reference_type,
            "reference_id": self.reference_id,
            "performed_by": self.performed_by,
            "performed_by_name": self.performed_by_name,
            "performed_by_username": self.performed_by_username,
            "created_at": self.created_at,
        }
