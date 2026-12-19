"""Domain models and lifecycle rules for Shipments and Shipment Events."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

SHIPMENT_STATUSES: tuple[str, ...] = (
    "Shipment Created",
    "Packed",
    "Shipped",
    "Out for Delivery",
    "Delivered",
    "Delivery Failed",
    "Returned",
)

ALLOWED_SHIPMENT_TRANSITIONS: dict[str, tuple[str, ...]] = {
    "Shipment Created": ("Packed",),
    "Packed": ("Shipped",),
    "Shipped": ("Out for Delivery", "Delivery Failed"),
    "Out for Delivery": ("Delivered", "Delivery Failed"),
    "Delivery Failed": ("Out for Delivery", "Returned"),
    "Delivered": (),
    "Returned": (),
}


@dataclass(frozen=True)
class ShipmentEvent:
    id: int
    shipment_id: int
    previous_status: str | None
    status: str
    note: str
    updated_by: int
    updated_by_name: str
    updated_by_role: str
    created_at: str

    def to_admin_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "shipment_id": self.shipment_id,
            "previous_status": self.previous_status,
            "status": self.status,
            "note": self.note,
            "updated_by": self.updated_by,
            "updated_by_name": self.updated_by_name,
            "updated_by_role": self.updated_by_role,
            "created_at": self.created_at,
        }

    def to_customer_dict(self) -> dict[str, Any]:
        """Customer-safe timeline entry without exposing internal user IDs or staff names."""
        return {
            "id": self.id,
            "previous_status": self.previous_status,
            "status": self.status,
            "note": self.note,
            "updated_by_label": "Dispatch & Logistics Team",
            "created_at": self.created_at,
        }


@dataclass(frozen=True)
class ShipmentRecord:
    id: int
    order_id: int
    order_number: str
    customer_id: int
    customer_name: str
    tracking_number: str
    recipient_name: str
    delivery_address: str
    contact_number: str
    shipping_charge: float
    shipment_status: str
    created_at: str
    updated_at: str
    events: tuple[ShipmentEvent, ...] = ()

    @property
    def allowed_next_statuses(self) -> tuple[str, ...]:
        return ALLOWED_SHIPMENT_TRANSITIONS.get(self.shipment_status, ())

    def to_admin_dict(self, include_events: bool = True) -> dict[str, Any]:
        data: dict[str, Any] = {
            "id": self.id,
            "order_id": self.order_id,
            "order_number": self.order_number,
            "customer_id": self.customer_id,
            "customer_name": self.customer_name,
            "tracking_number": self.tracking_number,
            "recipient_name": self.recipient_name,
            "delivery_address": self.delivery_address,
            "contact_number": self.contact_number,
            "shipping_charge": self.shipping_charge,
            "shipment_status": self.shipment_status,
            "allowed_next_statuses": list(self.allowed_next_statuses),
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }
        if include_events:
            data["events"] = [ev.to_admin_dict() for ev in self.events]
        return data

    def to_customer_dict(self, include_events: bool = True) -> dict[str, Any]:
        data: dict[str, Any] = {
            "id": self.id,
            "order_id": self.order_id,
            "order_number": self.order_number,
            "tracking_number": self.tracking_number,
            "recipient_name": self.recipient_name,
            "delivery_address": self.delivery_address,
            "contact_number": self.contact_number,
            "shipping_charge": self.shipping_charge,
            "shipment_status": self.shipment_status,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
        }
        if include_events:
            data["events"] = [ev.to_customer_dict() for ev in self.events]
        return data
