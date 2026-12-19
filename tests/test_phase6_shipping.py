"""Phase 6 Shipping Management comprehensive verification tests."""

from __future__ import annotations

import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from app.core.validators import ValidationError
from app.database.connection import DatabaseManager
from app.database.migrations import MIGRATIONS, apply_migrations, get_schema_version
from app.database.seed import (
    ROLE_INVENTORY_STAFF,
    ROLE_SHIPPING_STAFF,
    seed_initial_data,
)
from app.desktop.bridge import AppBridge
from app.desktop.main_window import MainWindow
from app.services.auth_service import AuthService, AuthorizationError, ConflictError
from app.services.inventory_service import InventoryService
from app.services.order_service import OrderService
from app.services.shipping_service import ShippingService
from tests.test_phase1_foundation import _eval_js, _get_qapp, _wait_for_condition


def _bootstrap_phase6(tmp_path: Path):
    db = DatabaseManager(db_path=tmp_path / "phase6.db")
    apply_migrations(db)
    seed_initial_data(db)

    auth = AuthService(db)
    auth.setup_initial_admin(
        full_name="Ankan Sen",
        username="admin",
        password="AdminPassword123",
    )
    inv = InventoryService(db, auth)
    cat = inv.create_category(category_name="Packaging")
    prod = inv.create_product(
        sku="BOX-SHP-1",
        product_name="Shipping Box",
        category_id=cat["id"],
        purchase_price=40.0,
        selling_price=80.0,
        opening_stock=20,
        low_stock_threshold=5,
    )

    auth.create_staff_account(
        full_name="Riya Das",
        username="riya.inv",
        password="StaffPassword123",
        role_name=ROLE_INVENTORY_STAFF,
    )
    auth.create_staff_account(
        full_name="Arjun Roy",
        username="arjun.ship",
        password="StaffPassword123",
        role_name=ROLE_SHIPPING_STAFF,
    )
    auth.logout()

    auth.register_customer(
        full_name="Priya Mehta",
        username="priya.m",
        password="CustomerPassword123",
        phone="+91 98300 41290",
        email="priya@example.com",
        address="42 Park Street, Kolkata 700016",
    )
    auth.logout()
    auth.register_customer(
        full_name="Karan Verma",
        username="karan.v",
        password="CustomerPassword123",
        phone="+91 98745 10922",
        email="karan@example.com",
        address="18 Salt Lake Sector V, Kolkata",
    )
    auth.logout()

    orders = OrderService(db, auth)
    shipping = ShippingService(db, auth)
    return db, auth, inv, orders, shipping, prod["id"]


def test_auto_shipment_creation_uniqueness_and_rollback(tmp_path: Path) -> None:
    db, auth, inv, orders, shipping, prod_id = _bootstrap_phase6(tmp_path)
    assert get_schema_version(db) == MIGRATIONS[-1].version

    # Customer places two orders
    auth.login("priya.m", "CustomerPassword123")
    orders.add_to_cart(prod_id, 2)
    ord1 = orders.place_order(
        recipient_name="Priya Mehta",
        contact_number="+91 98300 41290",
        delivery_address="42 Park Street, Kolkata 700016",
    )
    orders.add_to_cart(prod_id, 3)
    ord2 = orders.place_order(
        recipient_name="Priya Mehta",
        contact_number="+91 98300 41290",
        delivery_address="42 Park Street, Kolkata 700016",
    )
    orders.add_to_cart(prod_id, 19)  # Exceeds remaining stock once ord1+ord2 are approved
    ord_fail = orders.place_order(
        recipient_name="Priya Mehta",
        contact_number="+91 98300 41290",
        delivery_address="42 Park Street, Kolkata 700016",
    )
    auth.logout()

    # Admin approves ord1 & ord2 -> each gets exactly 1 shipment with unique tracking number
    auth.login("admin", "AdminPassword123")
    app1 = orders.approve_order(ord1["id"])
    app2 = orders.approve_order(ord2["id"])
    s1 = app1["shipment"]
    s2 = app2["shipment"]

    assert s1["shipment_status"] == "Shipment Created"
    assert s2["shipment_status"] == "Shipment Created"
    assert s1["tracking_number"].startswith("TRK-")
    assert s2["tracking_number"].startswith("TRK-")
    assert s1["tracking_number"] != s2["tracking_number"]
    assert len(s1["events"]) == 1
    assert s1["events"][0]["previous_status"] is None
    assert s1["events"][0]["status"] == "Shipment Created"

    # Repeated approval must NOT create duplicate shipment
    with pytest.raises(ConflictError):
        orders.approve_order(ord1["id"])

    # Database-level UNIQUE constraint prevents duplicate shipment per order
    with pytest.raises(sqlite3.IntegrityError):
        with db.transaction() as conn:
            conn.execute(
                """
                INSERT INTO shipments (
                    order_id, tracking_number, recipient_name, delivery_address,
                    contact_number, shipping_charge, shipment_status, created_at, updated_at
                )
                VALUES (?, 'TRK-DUP-1', 'X', 'Addr', '1234567', 0, 'Shipment Created', '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z')
                """,
                (ord1["id"],),
            )

    # Failed approval due to insufficient stock must roll back shipment creation too
    with pytest.raises(ValidationError, match="Insufficient stock"):
        orders.approve_order(ord_fail["id"])
    assert len(shipping.list_shipments()) == 2


def test_valid_and_invalid_transitions_history_and_immutability(tmp_path: Path) -> None:
    db, auth, _inv, orders, shipping, prod_id = _bootstrap_phase6(tmp_path)

    auth.login("priya.m", "CustomerPassword123")
    orders.add_to_cart(prod_id, 1)
    ord1 = orders.place_order(
        recipient_name="Priya Mehta",
        contact_number="+91 98300 41290",
        delivery_address="42 Park Street, Kolkata 700016",
    )
    orders.add_to_cart(prod_id, 1)
    ord2 = orders.place_order(
        recipient_name="Priya Mehta",
        contact_number="+91 98300 41290",
        delivery_address="42 Park Street, Kolkata 700016",
    )
    auth.logout()

    auth.login("admin", "AdminPassword123")
    s1 = orders.approve_order(ord1["id"])["shipment"]
    s2 = orders.approve_order(ord2["id"])["shipment"]

    # Invalid transitions rejected in Python
    with pytest.raises(ValidationError, match="Invalid transition"):
        shipping.update_shipment_status(s1["id"], "Delivered", "Cannot skip")
    with pytest.raises(ValidationError, match="already in"):
        shipping.update_shipment_status(s1["id"], "Shipment Created", "Same state")
    with pytest.raises(ValidationError, match="Status note"):
        shipping.update_shipment_status(s1["id"], "Packed", "x")

    # Full happy path lifecycle -> Delivered marks order Completed
    auth.login("arjun.ship", "StaffPassword123")
    shipping.update_shipment_status(s1["id"], "Packed", "Packed in carton")
    shipping.update_shipment_status(s1["id"], "Shipped", "Left hub")
    shipping.update_shipment_status(s1["id"], "Out for Delivery", "On van #2")
    delivered = shipping.update_shipment_status(s1["id"], "Delivered", "Signed at gate")
    assert delivered["shipment_status"] == "Delivered"
    assert len(delivered["events"]) == 5  # Created + 4 transitions

    # Historical events are immutable & record previous_status
    events_chron = list(reversed(delivered["events"]))
    assert [e["status"] for e in events_chron] == [
        "Shipment Created",
        "Packed",
        "Shipped",
        "Out for Delivery",
        "Delivered",
    ]
    assert events_chron[1]["previous_status"] == "Shipment Created"
    assert events_chron[4]["previous_status"] == "Out for Delivery"

    # Terminal state cannot transition further
    with pytest.raises(ValidationError, match="terminal"):
        shipping.update_shipment_status(s1["id"], "Returned", "Cannot return after delivered")

    # Linked order transitioned to Completed
    auth.login("admin", "AdminPassword123")
    assert orders.get_order_details(ord1["id"])["order_status"] == "Completed"

    # Failure -> Retry -> Returned branch on s2
    shipping.update_shipment_status(s2["id"], "Packed", "Packed")
    shipping.update_shipment_status(s2["id"], "Shipped", "Shipped")
    shipping.update_shipment_status(s2["id"], "Out for Delivery", "Attempt 1")
    shipping.update_shipment_status(s2["id"], "Delivery Failed", "Recipient unavailable")
    shipping.update_shipment_status(s2["id"], "Returned", "Returned to warehouse")
    with pytest.raises(ValidationError, match="terminal"):
        shipping.update_shipment_status(s2["id"], "Out for Delivery", "Cannot reopen returned")


def test_customer_ownership_privacy_rbac_and_concurrency(tmp_path: Path) -> None:
    db, auth, _inv, orders, shipping, prod_id = _bootstrap_phase6(tmp_path)

    auth.login("priya.m", "CustomerPassword123")
    orders.add_to_cart(prod_id, 2)
    ord1 = orders.place_order(
        recipient_name="Priya Mehta",
        contact_number="+91 98300 41290",
        delivery_address="42 Park Street, Kolkata 700016",
    )
    auth.logout()

    auth.login("admin", "AdminPassword123")
    s1 = orders.approve_order(ord1["id"])["shipment"]
    auth.logout()

    bridge = AppBridge(preferences_path=tmp_path / "prefs.json", db_path=tmp_path / "phase6.db")

    # Customer A sees own tracking timeline without internal staff usernames/user IDs
    assert json.loads(bridge.login("priya.m", "CustomerPassword123"))["success"] is True
    my_ships = json.loads(bridge.list_my_shipments(""))
    assert my_ships["success"] is True
    assert len(my_ships["data"]) == 1
    assert my_ships["data"][0]["tracking_number"] == s1["tracking_number"]
    assert "updated_by" not in my_ships["data"][0]["events"][0]
    assert "updated_by_name" not in my_ships["data"][0]["events"][0]

    # Customer A cannot access admin shipping endpoints
    assert json.loads(bridge.list_shipments("{}"))["success"] is False
    assert json.loads(bridge.update_shipment_status(s1["id"], "Packed", "hack"))["success"] is False

    # Customer B cannot access Customer A's shipment
    assert json.loads(bridge.login("karan.v", "CustomerPassword123"))["success"] is True
    assert json.loads(bridge.list_my_shipments(""))["data"] == []
    assert json.loads(bridge.get_my_shipment_details(s1["id"]))["success"] is False

    # Inventory Staff cannot access or update shipping
    assert json.loads(bridge.login("riya.inv", "StaffPassword123"))["success"] is True
    assert json.loads(bridge.list_shipments("{}"))["success"] is False
    assert json.loads(bridge.update_shipment_status(s1["id"], "Packed", "hack"))["success"] is False

    # Shipping Staff CAN update shipping, but CANNOT approve orders
    assert json.loads(bridge.login("arjun.ship", "StaffPassword123"))["success"] is True
    assert json.loads(bridge.review_order(ord1["id"], "approve", ""))["success"] is False

    # Concurrent shipment updates: 8 threads try Shipment Created -> Packed -> exactly 1 succeeds!
    def pack_worker(_idx: int) -> bool:
        w_auth = AuthService(db)
        w_auth.login("arjun.ship", "StaffPassword123")
        w_ship = ShippingService(db, w_auth)
        try:
            w_ship.update_shipment_status(s1["id"], "Packed", "Concurrent pack")
            return True
        except (ConflictError, ValidationError):
            return False

    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(pack_worker, range(8)))

    assert sum(1 for r in results if r) == 1
    assert sum(1 for r in results if not r) == 7

    auth.login("admin", "AdminPassword123")
    final_ship = shipping.get_shipment_details(s1["id"])
    assert final_ship["shipment_status"] == "Packed"
    assert len(final_ship["events"]) == 2


def test_desktop_window_shipping_staff_and_customer_tracking_ui(tmp_path: Path) -> None:
    app = _get_qapp()
    window = MainWindow(
        preferences_path=tmp_path / "ui_prefs.json",
        db_path=tmp_path / "ui_phase6.db",
    )
    window.show()

    try:
        assert _wait_for_condition(lambda: window.is_loaded, timeout_ms=10000)
        assert _wait_for_condition(
            lambda: bool(_eval_js(window.web_page, "Boolean(window.__ismsUiReady)")),
            timeout_ms=10000,
        )

        auth = window.bridge.auth_service
        auth.setup_initial_admin(full_name="Ankan Sen", username="admin", password="AdminSecret123")
        inv = window.bridge.inventory_service
        cat = inv.create_category(category_name="Boxes")
        prod = inv.create_product(
            sku="BOX-UI-SHP",
            product_name="UI Track Box",
            category_id=cat["id"],
            purchase_price=20.0,
            selling_price=50.0,
            opening_stock=10,
        )
        auth.create_staff_account(
            full_name="Arjun Roy",
            username="arjun.ship",
            password="StaffSecret123",
            role_name=ROLE_SHIPPING_STAFF,
        )
        auth.logout()

        auth.register_customer(
            full_name="Priya Mehta",
            username="priya.m",
            password="CustomerSecret123",
            phone="+91 98300 41290",
            email="priya@example.com",
            address="42 Park Street, Kolkata 700016",
        )
        orders = window.bridge.order_service
        orders.add_to_cart(prod["id"], 2)
        ord1 = orders.place_order(
            recipient_name="Priya Mehta",
            contact_number="+91 98300 41290",
            delivery_address="42 Park Street, Kolkata 700016",
        )
        auth.logout()

        auth.login("admin", "AdminSecret123")
        approved = orders.approve_order(ord1["id"])
        tracking_num = approved["shipment"]["tracking_number"]
        auth.logout()

        # 1. Shipping Staff logs in via UI, opens Shipping Queue, updates status to Packed
        _eval_js(
            window.web_page,
            """
            document.querySelector('[data-auth-tab="login"]').click();
            document.getElementById('login-username').value = 'arjun.ship';
            document.getElementById('login-password').value = 'StaffSecret123';
            document.getElementById('btn-login-submit').click();
            true;
            """,
        )
        assert _wait_for_condition(
            lambda: bool(_eval_js(window.web_page, "window.ISMSApp.getState().isAuthenticated")),
            timeout_ms=5000,
        )
        _eval_js(window.web_page, "window.ISMSApp.navigate('shipping'); true;")
        assert _wait_for_condition(
            lambda: tracking_num in (_eval_js(window.web_page, "document.getElementById('page-content').textContent") or ""),
            timeout_ms=5000,
        )
        _eval_js(window.web_page, "document.querySelector('[data-ship-update]').click(); true;")
        assert _wait_for_condition(
            lambda: bool(_eval_js(window.web_page, "Boolean(document.getElementById('sh-save'))")),
            timeout_ms=5000,
        )
        _eval_js(
            window.web_page,
            """
            document.getElementById('sh-status').value = 'Packed';
            document.getElementById('sh-note').value = 'Packed at dispatch bay';
            document.getElementById('sh-save').click();
            true;
            """,
        )
        assert _wait_for_condition(
            lambda: "Packed" in (_eval_js(window.web_page, "document.getElementById('page-content').textContent") or ""),
            timeout_ms=5000,
        )

        # 2. Customer logs in via UI and checks live Track Order timeline
        _eval_js(window.web_page, "window.ISMSApp.logout(); true;")
        assert _wait_for_condition(
            lambda: not _eval_js(window.web_page, "window.ISMSApp.getState().isAuthenticated"),
            timeout_ms=5000,
        )
        _eval_js(
            window.web_page,
            """
            document.getElementById('login-username').value = 'priya.m';
            document.getElementById('login-password').value = 'CustomerSecret123';
            document.getElementById('btn-login-submit').click();
            true;
            """,
        )
        assert _wait_for_condition(
            lambda: bool(_eval_js(window.web_page, "window.ISMSApp.getState().isAuthenticated")),
            timeout_ms=5000,
        )
        _eval_js(window.web_page, "window.ISMSApp.navigate('customer_track'); true;")
        assert _wait_for_condition(
            lambda: (
                tracking_num in (_eval_js(window.web_page, "document.getElementById('page-content').textContent") or "")
                and "Packed at dispatch bay" in (_eval_js(window.web_page, "document.getElementById('page-content').textContent") or "")
            ),
            timeout_ms=5000,
        )
    finally:
        window.close()
        app.processEvents()
