"""Business logic, backend pricing, atomic order approval, and RBAC for Phase 5."""

from __future__ import annotations

import logging
from typing import Any

from app.core.validators import (
    ValidationError,
    validate_address,
    validate_int_value,
    validate_non_negative_price,
    validate_phone,
    validate_required_text,
)
from app.database.connection import DatabaseManager
from app.repositories.inventory_repository import InventoryRepository
from app.repositories.order_repository import OrderRepository
from app.repositories.shipping_repository import ShippingRepository
from app.repositories.user_repository import UserRepository
from app.services.auth_service import AuthService, AuthorizationError, ConflictError
from app.services.inventory_service import NotFoundError

logger = logging.getLogger("isms.orders")


class OrderService:
    """Manages Customer catalogue, persistent cart, order placement, cancellation, and Admin approval."""

    def __init__(
        self,
        db: DatabaseManager,
        auth_service: AuthService,
        order_repo: OrderRepository | None = None,
        inventory_repo: InventoryRepository | None = None,
        user_repo: UserRepository | None = None,
        shipping_repo: ShippingRepository | None = None,
    ) -> None:
        self._db = db
        self._auth = auth_service
        self._repo = order_repo or OrderRepository()
        self._inv_repo = inventory_repo or InventoryRepository()
        self._user_repo = user_repo or UserRepository()
        self._ship_repo = shipping_repo or ShippingRepository()

    # --- Customer Catalogue ---

    def list_catalogue(
        self,
        *,
        search: str = "",
        category_id: int | None = None,
        sort_by: str = "name",
    ) -> dict[str, Any]:
        self._auth.require_permission("customer.shop")
        with self._db.connection() as conn:
            products = self._repo.list_active_catalogue(
                conn, search=search, category_id=category_id, sort_by=sort_by
            )
            categories = self._repo.list_catalogue_categories(conn)
            return {"products": products, "categories": categories}

    # --- Persistent Cart ---

    def get_cart(self) -> dict[str, Any]:
        customer_id = self._auth.require_customer_id()
        with self._db.connection() as conn:
            items = self._repo.list_cart_items(conn, customer_id)
            shipping_charge = self._repo.get_shipping_charge(conn)
            subtotal = round(sum(it.line_total for it in items), 2)
            total_items = sum(it.quantity for it in items)
            grand_total = round(subtotal + shipping_charge, 2) if items else 0.0
            return {
                "items": [it.to_dict() for it in items],
                "total_items": total_items,
                "subtotal": subtotal,
                "shipping_charge": shipping_charge,
                "grand_total": grand_total,
            }

    def add_to_cart(self, product_id: int, quantity: int = 1) -> dict[str, Any]:
        self._auth.require_permission("customer.shop")
        customer_id = self._auth.require_customer_id()
        clean_pid = validate_int_value(product_id, "Product", min_value=1)
        clean_qty = validate_int_value(quantity, "Quantity", min_value=1)

        with self._db.transaction() as conn:
            product = self._inv_repo.get_product_by_id(conn, clean_pid)
            if product is None:
                raise NotFoundError("Product not found.")
            if not product.is_active:
                raise ValidationError("This product is inactive and cannot be ordered.")
            if product.stock_quantity <= 0:
                raise ValidationError("This product is currently out of stock.")

            existing = self._repo.get_cart_item(conn, customer_id, clean_pid)
            new_qty = (existing.quantity if existing is not None else 0) + clean_qty
            if new_qty > product.stock_quantity:
                raise ValidationError(
                    f"Only {product.stock_quantity} unit(s) of '{product.product_name}' are currently available."
                )

            self._repo.upsert_cart_item(
                conn,
                customer_id=customer_id,
                product_id=clean_pid,
                quantity=new_qty,
            )

        return self.get_cart()

    def update_cart_item(self, product_id: int, quantity: int) -> dict[str, Any]:
        self._auth.require_permission("customer.shop")
        customer_id = self._auth.require_customer_id()
        clean_pid = validate_int_value(product_id, "Product", min_value=1)
        clean_qty = validate_int_value(quantity, "Quantity", min_value=0)

        with self._db.transaction() as conn:
            if clean_qty == 0:
                self._repo.delete_cart_item(conn, customer_id, clean_pid)
            else:
                product = self._inv_repo.get_product_by_id(conn, clean_pid)
                if product is None or not product.is_active:
                    raise ValidationError("This product is no longer available for ordering.")
                if clean_qty > product.stock_quantity:
                    raise ValidationError(
                        f"Only {product.stock_quantity} unit(s) of '{product.product_name}' are available."
                    )
                self._repo.upsert_cart_item(
                    conn,
                    customer_id=customer_id,
                    product_id=clean_pid,
                    quantity=clean_qty,
                )

        return self.get_cart()

    def remove_from_cart(self, product_id: int) -> dict[str, Any]:
        self._auth.require_permission("customer.shop")
        customer_id = self._auth.require_customer_id()
        clean_pid = validate_int_value(product_id, "Product", min_value=1)

        with self._db.transaction() as conn:
            self._repo.delete_cart_item(conn, customer_id, clean_pid)
        return self.get_cart()

    # --- Order Placement ---

    def place_order(
        self,
        *,
        recipient_name: str,
        contact_number: str,
        delivery_address: str,
    ) -> dict[str, Any]:
        """Place a Pending Approval order strictly using backend SQLite prices & cart items."""
        session = self._auth.require_permission("customer.orders")
        customer_id = self._auth.require_customer_id()
        clean_recipient = validate_required_text(recipient_name, "Recipient name", 2, 100)
        clean_phone = validate_phone(contact_number)
        clean_address = validate_address(delivery_address)

        with self._db.transaction() as conn:
            cart_items = self._repo.list_cart_items(conn, customer_id)
            if not cart_items:
                raise ValidationError("Your cart is empty. Add active products before placing an order.")

            items_payload: list[dict[str, Any]] = []
            subtotal = 0.0

            for ci in cart_items:
                product = self._inv_repo.get_product_by_id(conn, ci.product_id)
                if product is None or not product.is_active:
                    raise ValidationError(
                        f"Product '{ci.product_name}' is inactive and cannot be ordered."
                    )
                if ci.quantity <= 0:
                    raise ValidationError("Order quantities must be positive.")
                if product.stock_quantity < ci.quantity:
                    raise ValidationError(
                        f"Insufficient stock for '{product.product_name}': available {product.stock_quantity}, requested {ci.quantity}."
                    )

                unit_price = round(float(product.selling_price), 2)
                line_total = round(unit_price * ci.quantity, 2)
                subtotal = round(subtotal + line_total, 2)
                items_payload.append(
                    {
                        "product_id": product.id,
                        "product_name_snapshot": product.product_name,
                        "sku_snapshot": product.sku,
                        "unit_price_snapshot": unit_price,
                        "quantity": ci.quantity,
                        "line_total": line_total,
                    }
                )

            shipping_charge = self._repo.get_shipping_charge(conn)
            grand_total = round(subtotal + shipping_charge, 2)

            order_id = self._repo.create_order(
                conn,
                customer_id=customer_id,
                subtotal=subtotal,
                shipping_charge=shipping_charge,
                grand_total=grand_total,
                recipient_name=clean_recipient,
                delivery_address=clean_address,
                contact_number=clean_phone,
                items_payload=items_payload,
            )
            self._repo.clear_cart(conn, customer_id)

            order = self._repo.get_order_by_id(conn, order_id, include_items=True)
            assert order is not None

            self._user_repo.record_audit_log(
                conn,
                user_id=session.user_id,
                action="ORDER_PLACED",
                entity_type="order",
                entity_id=order_id,
                details=f"Placed {order.order_number} (Pending Approval, total {grand_total:.2f}).",
            )
            return order.to_dict(include_items=True)

    # --- Customer Order Management ---

    def list_my_orders(self) -> list[dict[str, Any]]:
        self._auth.require_permission("customer.orders")
        customer_id = self._auth.require_customer_id()
        with self._db.connection() as conn:
            return [
                o.to_dict(include_items=True)
                for o in self._repo.list_orders(conn, customer_id=customer_id)
            ]

    def get_my_order_details(self, order_id: int) -> dict[str, Any]:
        self._auth.require_permission("customer.orders")
        customer_id = self._auth.require_customer_id()
        clean_id = validate_int_value(order_id, "Order ID", min_value=1)

        with self._db.connection() as conn:
            order = self._repo.get_order_by_id(conn, clean_id, include_items=True)
            if order is None:
                raise NotFoundError("Order not found.")
            if order.customer_id != customer_id:
                raise AuthorizationError("You do not have permission to view this order.")
            return order.to_dict(include_items=True)

    def cancel_my_order(self, order_id: int) -> dict[str, Any]:
        session = self._auth.require_permission("customer.orders")
        customer_id = self._auth.require_customer_id()
        clean_id = validate_int_value(order_id, "Order ID", min_value=1)

        with self._db.transaction() as conn:
            order = self._repo.get_order_by_id(conn, clean_id, include_items=True)
            if order is None:
                raise NotFoundError("Order not found.")
            if order.customer_id != customer_id:
                raise AuthorizationError("You do not have permission to cancel this order.")
            if order.order_status != "Pending Approval":
                raise ValidationError(
                    f"Order cannot be cancelled because its status is '{order.order_status}'."
                )

            ok = self._repo.transition_pending_order(
                conn,
                order_id=clean_id,
                new_status="Cancelled",
            )
            if not ok:
                raise ConflictError("Order status changed concurrently; please refresh.")

            self._user_repo.record_audit_log(
                conn,
                user_id=session.user_id,
                action="ORDER_CANCELLED",
                entity_type="order",
                entity_id=clean_id,
                details=f"Customer cancelled pending order {order.order_number}.",
            )
            updated = self._repo.get_order_by_id(conn, clean_id, include_items=True)
            assert updated is not None
            return updated.to_dict(include_items=True)

    # --- Admin / Permitted Staff Order Management ---

    def list_orders(
        self, *, status_filter: str = "all", search: str = ""
    ) -> list[dict[str, Any]]:
        self._auth.require_permission("orders.view")
        with self._db.connection() as conn:
            return [
                o.to_dict(include_items=True)
                for o in self._repo.list_orders(
                    conn, status_filter=status_filter, search=search
                )
            ]

    def get_order_details(self, order_id: int) -> dict[str, Any]:
        self._auth.require_permission("orders.view")
        clean_id = validate_int_value(order_id, "Order ID", min_value=1)
        with self._db.connection() as conn:
            order = self._repo.get_order_by_id(conn, clean_id, include_items=True)
            if order is None:
                raise NotFoundError("Order not found.")
            return order.to_dict(include_items=True)

    def approve_order(self, order_id: int) -> dict[str, Any]:
        """Atomically approve a Pending Approval order and deduct stock exactly once."""
        actor = self._auth.require_permission("orders.review")
        clean_id = validate_int_value(order_id, "Order ID", min_value=1)

        with self._db.transaction() as conn:
            order = self._repo.get_order_by_id(conn, clean_id, include_items=True)
            if order is None:
                raise NotFoundError("Order not found.")
            if order.order_status in {"Approved", "Completed"}:
                raise ConflictError(
                    f"Order {order.order_number} has already been approved; duplicate approval is blocked."
                )
            if order.order_status != "Pending Approval":
                raise ValidationError(
                    f"Cannot approve order {order.order_number} because status is '{order.order_status}'."
                )
            if not order.items:
                raise ValidationError("Order has no line items to approve.")

            # Validate stock for EVERY item before mutating any row
            products_to_deduct: list[tuple[Any, int]] = []
            for item in order.items:
                product = self._inv_repo.get_product_by_id(conn, item.product_id)
                if product is None:
                    raise ValidationError(
                        f"Product '{item.sku_snapshot}' no longer exists."
                    )
                if product.stock_quantity < item.quantity:
                    raise ValidationError(
                        f"Insufficient stock for '{product.sku}' ({product.product_name}): available {product.stock_quantity}, required {item.quantity}."
                    )
                products_to_deduct.append((product, item.quantity))

            for product, qty in products_to_deduct:
                prev_qty = product.stock_quantity
                new_qty = prev_qty - qty
                ok = self._inv_repo.update_product_stock_checked(
                    conn,
                    product_id=product.id,
                    expected_previous_qty=prev_qty,
                    new_qty=new_qty,
                )
                if not ok:
                    raise ConflictError(
                        f"Concurrent stock update detected for '{product.sku}'; approval rolled back."
                    )
                self._inv_repo.insert_stock_movement(
                    conn,
                    product_id=product.id,
                    movement_type="OUT",
                    quantity=qty,
                    previous_quantity=prev_qty,
                    new_quantity=new_qty,
                    reason=f"Order {order.order_number} approved",
                    reference_type="ORDER",
                    reference_id=order.id,
                    performed_by=actor.user_id,
                )

            transitioned = self._repo.transition_pending_order(
                conn,
                order_id=clean_id,
                new_status="Approved",
                reviewed_by=actor.user_id,
            )
            if not transitioned:
                raise ConflictError(
                    "Order was already reviewed concurrently; approval rolled back."
                )

            if self._ship_repo.get_shipment_by_order_id(conn, clean_id, include_events=False) is not None:
                raise ConflictError("Shipment already exists for this order.")

            shipment_id = self._ship_repo.create_shipment_for_order(
                conn,
                order_id=clean_id,
                recipient_name=order.recipient_name or order.customer_name,
                delivery_address=order.delivery_address,
                contact_number=order.contact_number,
                shipping_charge=order.shipping_charge,
                created_by=actor.user_id,
            )
            shipment = self._ship_repo.get_shipment_by_id(conn, shipment_id, include_events=True)
            assert shipment is not None

            self._user_repo.record_audit_log(
                conn,
                user_id=actor.user_id,
                action="ORDER_APPROVED",
                entity_type="order",
                entity_id=clean_id,
                details=f"Approved order {order.order_number} and deducted stock for {len(order.items)} item(s).",
            )
            self._user_repo.record_audit_log(
                conn,
                user_id=actor.user_id,
                action="SHIPMENT_CREATED",
                entity_type="shipment",
                entity_id=shipment_id,
                details=f"Auto-created shipment {shipment.tracking_number} for order {order.order_number}.",
            )
            updated = self._repo.get_order_by_id(conn, clean_id, include_items=True)
            assert updated is not None
            result = updated.to_dict(include_items=True)
            result["shipment"] = shipment.to_admin_dict(include_events=True)
            return result

    def reject_order(self, order_id: int, reason: str) -> dict[str, Any]:
        """Reject a Pending Approval order with a required reason and zero stock changes."""
        actor = self._auth.require_permission("orders.review")
        clean_id = validate_int_value(order_id, "Order ID", min_value=1)
        clean_reason = validate_required_text(reason, "Rejection reason", 3, 400)

        with self._db.transaction() as conn:
            order = self._repo.get_order_by_id(conn, clean_id, include_items=True)
            if order is None:
                raise NotFoundError("Order not found.")
            if order.order_status != "Pending Approval":
                raise ConflictError(
                    f"Cannot reject order {order.order_number} because status is '{order.order_status}'."
                )

            transitioned = self._repo.transition_pending_order(
                conn,
                order_id=clean_id,
                new_status="Rejected",
                reviewed_by=actor.user_id,
                rejection_reason=clean_reason,
            )
            if not transitioned:
                raise ConflictError("Order status changed concurrently; please refresh.")

            self._user_repo.record_audit_log(
                conn,
                user_id=actor.user_id,
                action="ORDER_REJECTED",
                entity_type="order",
                entity_id=clean_id,
                details=f"Rejected order {order.order_number}. Reason: {clean_reason}",
            )
            updated = self._repo.get_order_by_id(conn, clean_id, include_items=True)
            assert updated is not None
            return updated.to_dict(include_items=True)

    def get_order_summary(self) -> dict[str, Any]:
        self._auth.require_permission("orders.view")
        with self._db.connection() as conn:
            return self._repo.get_order_summary(conn)

    def get_shipping_charge_setting(self) -> float:
        self._auth.get_session_or_raise()
        with self._db.connection() as conn:
            return self._repo.get_shipping_charge(conn)

    def update_shipping_charge_setting(self, amount: float) -> float:
        actor = self._auth.require_permission("settings.manage")
        clean_amount = validate_non_negative_price(amount, "Default shipping charge")
        with self._db.transaction() as conn:
            saved = self._repo.set_shipping_charge(conn, clean_amount)
            self._user_repo.record_audit_log(
                conn,
                user_id=actor.user_id,
                action="SHIPPING_CHARGE_UPDATED",
                entity_type="app_settings",
                details=f"Updated default_shipping_charge to {saved:.2f}.",
            )
            return saved
