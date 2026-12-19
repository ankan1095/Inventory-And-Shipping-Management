"""Domain models for persistent shopping cart, orders, and immutable order-item snapshots."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class CartItem:
    id: int
    customer_id: int
    product_id: int
    sku: str
    product_name: str
    category_name: str
    selling_price: float
    quantity: int
    available_stock: int
    is_active: bool
    line_total: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "customer_id": self.customer_id,
            "product_id": self.product_id,
            "sku": self.sku,
            "product_name": self.product_name,
            "category_name": self.category_name,
            "selling_price": self.selling_price,
            "quantity": self.quantity,
            "available_stock": self.available_stock,
            "is_active": self.is_active,
            "line_total": self.line_total,
        }


@dataclass(frozen=True)
class OrderItem:
    id: int
    order_id: int
    product_id: int
    product_name_snapshot: str
    sku_snapshot: str
    unit_price_snapshot: float
    quantity: int
    line_total: float

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "order_id": self.order_id,
            "product_id": self.product_id,
            "product_name_snapshot": self.product_name_snapshot,
            "sku_snapshot": self.sku_snapshot,
            "unit_price_snapshot": self.unit_price_snapshot,
            "quantity": self.quantity,
            "line_total": self.line_total,
        }


@dataclass(frozen=True)
class OrderRecord:
    id: int
    order_number: str
    customer_id: int
    customer_name: str
    customer_username: str
    order_status: str
    subtotal: float
    shipping_charge: float
    grand_total: float
    recipient_name: str
    delivery_address: str
    contact_number: str
    rejection_reason: str | None
    created_at: str
    updated_at: str
    reviewed_by: int | None
    reviewed_by_name: str | None
    reviewed_at: str | None
    items: tuple[OrderItem, ...] = ()

    def to_dict(self, include_items: bool = True) -> dict[str, Any]:
        data: dict[str, Any] = {
            "id": self.id,
            "order_number": self.order_number,
            "customer_id": self.customer_id,
            "customer_name": self.customer_name,
            "customer_username": self.customer_username,
            "order_status": self.order_status,
            "subtotal": self.subtotal,
            "shipping_charge": self.shipping_charge,
            "grand_total": self.grand_total,
            "recipient_name": self.recipient_name,
            "delivery_address": self.delivery_address,
            "contact_number": self.contact_number,
            "rejection_reason": self.rejection_reason,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "reviewed_by": self.reviewed_by,
            "reviewed_by_name": self.reviewed_by_name,
            "reviewed_at": self.reviewed_at,
        }
        if include_items:
            data["items"] = [it.to_dict() for it in self.items]
        return data
