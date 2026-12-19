"""Phase 5 Customer Order Management comprehensive verification tests."""

from __future__ import annotations

import json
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
from tests.test_phase1_foundation import _eval_js, _get_qapp, _wait_for_condition


def _bootstrap_phase5(
    tmp_path: Path,
) -> tuple[DatabaseManager, AuthService, InventoryService, OrderService, dict[str, int]]:
    db = DatabaseManager(db_path=tmp_path / "phase5.db")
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
    sup = inv.create_supplier(supplier_name="Bengal PackWorks")

    p_active = inv.create_product(
        sku="BOX-M12",
        product_name="Medium Shipping Box",
        category_id=cat["id"],
        supplier_id=sup["id"],
        purchase_price=40.0,
        selling_price=75.0,
        opening_stock=20,
        low_stock_threshold=5,
    )
    p_second = inv.create_product(
        sku="LBL-500",
        product_name="Thermal Labels 500",
        category_id=cat["id"],
        supplier_id=sup["id"],
        purchase_price=120.0,
        selling_price=250.0,
        opening_stock=5,
        low_stock_threshold=2,
    )
    p_inactive = inv.create_product(
        sku="OLD-BOX",
        product_name="Discontinued Box",
        category_id=cat["id"],
        purchase_price=10.0,
        selling_price=20.0,
        opening_stock=10,
        is_active=False,
    )
    p_zero = inv.create_product(
        sku="ZERO-SKU",
        product_name="Out of Stock Item",
        category_id=cat["id"],
        purchase_price=15.0,
        selling_price=30.0,
        opening_stock=0,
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
    ids = {
        "cat_id": cat["id"],
        "p_active": p_active["id"],
        "p_second": p_second["id"],
        "p_inactive": p_inactive["id"],
        "p_zero": p_zero["id"],
    }
    return db, auth, inv, orders, ids


def test_migration_v3_active_catalogue_and_persistent_cart(tmp_path: Path) -> None:
    db, auth, _inv, orders, ids = _bootstrap_phase5(tmp_path)
    assert get_schema_version(db) == MIGRATIONS[-1].version

    auth.login("priya.m", "CustomerPassword123")
    cat_data = orders.list_catalogue()
    skus = [p["sku"] for p in cat_data["products"]]
    assert "BOX-M12" in skus
    assert "LBL-500" in skus
    assert "ZERO-SKU" in skus
    assert "OLD-BOX" not in skus  # Inactive excluded
    assert all("purchase_price" not in p for p in cat_data["products"])

    # Cannot add inactive or zero-stock products
    with pytest.raises(ValidationError, match="inactive"):
        orders.add_to_cart(ids["p_inactive"], 1)
    with pytest.raises(ValidationError, match="out of stock"):
        orders.add_to_cart(ids["p_zero"], 1)
    with pytest.raises(ValidationError, match="available"):
        orders.add_to_cart(ids["p_second"], 99)

    # Add & update persistent cart
    cart = orders.add_to_cart(ids["p_active"], 2)
    assert cart["total_items"] == 2
    assert cart["subtotal"] == 150.0

    # Simulate restart / fresh OrderService instance
    auth2 = AuthService(db)
    auth2.login("priya.m", "CustomerPassword123")
    orders2 = OrderService(db, auth2)
    persisted = orders2.get_cart()
    assert persisted["total_items"] == 2
    assert persisted["items"][0]["sku"] == "BOX-M12"

    updated = orders2.update_cart_item(ids["p_active"], 3)
    assert updated["subtotal"] == 225.0
    removed = orders2.remove_from_cart(ids["p_active"])
    assert removed["items"] == []


def test_backend_pricing_manipulation_prevention_snapshots_and_shipping(tmp_path: Path) -> None:
    db, auth, inv, orders, ids = _bootstrap_phase5(tmp_path)
    db_file = tmp_path / "phase5.db"

    bridge = AppBridge(preferences_path=tmp_path / "prefs.json", db_path=db_file)

    # Default shipping charge is 0.00; Admin configures shipping charge to 75.00
    assert json.loads(bridge.login("admin", "AdminPassword123"))["success"] is True
    ship_res = json.loads(bridge.update_shipping_charge_setting(75.0))
    assert ship_res["success"] is True
    assert ship_res["data"] == 75.0
    bridge.logout()

    # Customer logs in and places order with tampered price/total fields in JSON payload
    assert json.loads(bridge.login("priya.m", "CustomerPassword123"))["success"] is True
    assert json.loads(bridge.add_to_cart(ids["p_active"], 2))["success"] is True

    order_res = json.loads(
        bridge.place_order(
            json.dumps(
                {
                    "recipient_name": "Priya Mehta",
                    "contact_number": "+91 98300 41290",
                    "delivery_address": "42 Park Street, Kolkata 700016",
                    "unit_price": 0.01,
                    "subtotal": 0.02,
                    "shipping_charge": 0.0,
                    "grand_total": 0.02,
                }
            )
        )
    )
    assert order_res["success"] is True
    placed = order_res["data"]
    assert placed["order_status"] == "Pending Approval"
    assert placed["subtotal"] == 150.0  # 2 * 75.00 from SQLite
    assert placed["shipping_charge"] == 75.0
    assert placed["grand_total"] == 225.0
    assert placed["items"][0]["sku_snapshot"] == "BOX-M12"
    assert placed["items"][0]["product_name_snapshot"] == "Medium Shipping Box"
    assert placed["items"][0]["unit_price_snapshot"] == 75.0

    # Cart cleared & stock NOT deducted on placement
    assert json.loads(bridge.get_cart())["data"]["items"] == []
    auth.login("admin", "AdminPassword123")
    assert inv.get_product(ids["p_active"])["stock_quantity"] == 20

    # Admin edits product price & name and changes shipping charge -> existing order snapshots remain untouched!
    inv.update_product(
        ids["p_active"],
        sku="BOX-M12",
        product_name="Renamed Box V2",
        category_id=ids["cat_id"],
        purchase_price=50.0,
        selling_price=999.0,
        low_stock_threshold=5,
        is_active=True,
    )
    orders.update_shipping_charge_setting(0.0)

    fetched = orders.get_order_details(placed["id"])
    assert fetched["shipping_charge"] == 75.0
    assert fetched["grand_total"] == 225.0
    assert fetched["items"][0]["product_name_snapshot"] == "Medium Shipping Box"
    assert fetched["items"][0]["unit_price_snapshot"] == 75.0


def test_ownership_cancellation_approval_rollback_and_rejection(tmp_path: Path) -> None:
    db, auth, inv, orders, ids = _bootstrap_phase5(tmp_path)

    # Customer A places two orders
    auth.login("priya.m", "CustomerPassword123")
    orders.add_to_cart(ids["p_active"], 4)
    ord_to_cancel = orders.place_order(
        recipient_name="Priya Mehta",
        contact_number="+91 98300 41290",
        delivery_address="42 Park Street, Kolkata 700016",
    )
    orders.add_to_cart(ids["p_active"], 3)
    orders.add_to_cart(ids["p_second"], 4)
    ord_multi = orders.place_order(
        recipient_name="Priya Mehta",
        contact_number="+91 98300 41290",
        delivery_address="42 Park Street, Kolkata 700016",
    )

    # Customer B cannot access or cancel Customer A's order
    auth.login("karan.v", "CustomerPassword123")
    assert orders.list_my_orders() == []
    with pytest.raises(AuthorizationError):
        orders.get_my_order_details(ord_multi["id"])
    with pytest.raises(AuthorizationError):
        orders.cancel_my_order(ord_to_cancel["id"])

    # Customer A cancels pending order
    auth.login("priya.m", "CustomerPassword123")
    cancelled = orders.cancel_my_order(ord_to_cancel["id"])
    assert cancelled["order_status"] == "Cancelled"
    with pytest.raises(ValidationError):
        orders.cancel_my_order(ord_to_cancel["id"])  # Cannot cancel twice

    # Insufficient stock rollback test:
    # p_second currently has 5 units, ord_multi wants 4. Deduct 2 units so only 3 remain -> ord_multi approval must fail atomically!
    auth.login("admin", "AdminPassword123")
    inv.record_stock_movement(
        product_id=ids["p_second"],
        movement_type="OUT",
        quantity=2,
        reason="Manual adjustment leaving 3",
    )
    with pytest.raises(ValidationError, match="Insufficient stock"):
        orders.approve_order(ord_multi["id"])

    # Verify ZERO partial deduction on p_active (still 20) and order remains Pending Approval
    assert inv.get_product(ids["p_active"])["stock_quantity"] == 20
    assert inv.get_product(ids["p_second"])["stock_quantity"] == 3
    assert orders.get_order_details(ord_multi["id"])["order_status"] == "Pending Approval"

    # Restock p_second (+2 => 5) -> Admin approves ord_multi atomically
    inv.record_stock_movement(
        product_id=ids["p_second"],
        movement_type="IN",
        quantity=2,
        reason="Restock for order",
    )
    approved = orders.approve_order(ord_multi["id"])
    assert approved["order_status"] == "Approved"
    assert inv.get_product(ids["p_active"])["stock_quantity"] == 17  # 20 - 3
    assert inv.get_product(ids["p_second"])["stock_quantity"] == 1  # 5 - 4

    # Repeated approval must NEVER deduct stock twice
    with pytest.raises(ConflictError):
        orders.approve_order(ord_multi["id"])
    assert inv.get_product(ids["p_active"])["stock_quantity"] == 17
    assert inv.get_product(ids["p_second"])["stock_quantity"] == 1

    # Customer cannot cancel an Approved order
    auth.login("priya.m", "CustomerPassword123")
    with pytest.raises(ValidationError, match="Approved"):
        orders.cancel_my_order(ord_multi["id"])

    # New order rejection without stock deduction
    orders.add_to_cart(ids["p_active"], 2)
    ord_reject = orders.place_order(
        recipient_name="Priya Mehta",
        contact_number="+91 98300 41290",
        delivery_address="42 Park Street, Kolkata 700016",
    )
    auth.login("admin", "AdminPassword123")
    rejected = orders.reject_order(ord_reject["id"], "Customer requested hold")
    assert rejected["order_status"] == "Rejected"
    assert rejected["rejection_reason"] == "Customer requested hold"
    assert inv.get_product(ids["p_active"])["stock_quantity"] == 17  # Unchanged

    # Customer cannot cancel a Rejected order
    auth.login("priya.m", "CustomerPassword123")
    with pytest.raises(ValidationError, match="Rejected"):
        orders.cancel_my_order(ord_reject["id"])

    # Verify audit_logs contain ORDER_PLACED, ORDER_CANCELLED, ORDER_APPROVED, ORDER_REJECTED
    with db.connection() as conn:
        actions = {
            r["action"]
            for r in conn.execute(
                "SELECT action FROM audit_logs WHERE entity_type = 'order'"
            ).fetchall()
        }
    assert {"ORDER_PLACED", "ORDER_CANCELLED", "ORDER_APPROVED", "ORDER_REJECTED"}.issubset(
        actions
    )


def test_concurrent_approval_safety_and_rbac(tmp_path: Path) -> None:
    db, auth, inv, orders, ids = _bootstrap_phase5(tmp_path)

    # Customer places order for 5 units of p_active (stock=20)
    auth.login("priya.m", "CustomerPassword123")
    orders.add_to_cart(ids["p_active"], 5)
    ord_conc = orders.place_order(
        recipient_name="Priya Mehta",
        contact_number="+91 98300 41290",
        delivery_address="42 Park Street, Kolkata 700016",
    )
    auth.logout()

    # RBAC: Customer, Inventory Staff, and Shipping Staff cannot approve or reject orders
    for user, pwd in (
        ("priya.m", "CustomerPassword123"),
        ("riya.inv", "StaffPassword123"),
        ("arjun.ship", "StaffPassword123"),
    ):
        auth.login(user, pwd)
        with pytest.raises(AuthorizationError):
            orders.approve_order(ord_conc["id"])
        with pytest.raises(AuthorizationError):
            orders.reject_order(ord_conc["id"], "Unauthorized")
        auth.logout()

    # Concurrent Admin approvals: 8 threads race to approve the same order -> exactly 1 succeeds!
    def approve_worker(_idx: int) -> bool:
        w_auth = AuthService(db)
        w_auth.login("admin", "AdminPassword123")
        w_orders = OrderService(db, w_auth)
        try:
            w_orders.approve_order(ord_conc["id"])
            return True
        except ConflictError:
            return False

    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(approve_worker, range(8)))

    assert sum(1 for r in results if r) == 1
    assert sum(1 for r in results if not r) == 7

    auth.login("admin", "AdminPassword123")
    assert inv.get_product(ids["p_active"])["stock_quantity"] == 15  # 20 - 5 deducted ONCE


def test_desktop_window_customer_order_and_admin_approval_ui(tmp_path: Path) -> None:
    app = _get_qapp()
    db_file = tmp_path / "ui_phase5.db"
    window = MainWindow(
        preferences_path=tmp_path / "ui_prefs.json",
        db_path=db_file,
    )
    window.show()

    try:
        assert _wait_for_condition(lambda: window.is_loaded, timeout_ms=10000)
        assert _wait_for_condition(
            lambda: bool(_eval_js(window.web_page, "Boolean(window.__ismsUiReady)")),
            timeout_ms=10000,
        )

        # Bootstrap Admin, Category, Product, and Customer via Python services
        auth = window.bridge.auth_service
        auth.setup_initial_admin(full_name="Ankan Sen", username="admin", password="AdminSecret123")
        inv = window.bridge.inventory_service
        cat = inv.create_category(category_name="Cartons")
        inv.create_product(
            sku="BOX-E2E-1",
            product_name="E2E Shipping Box",
            category_id=cat["id"],
            purchase_price=30.0,
            selling_price=60.0,
            opening_stock=10,
            low_stock_threshold=3,
        )
        inv.create_product(
            sku="BOX-HIDDEN",
            product_name="Inactive Hidden Box",
            category_id=cat["id"],
            purchase_price=10.0,
            selling_price=20.0,
            opening_stock=10,
            is_active=False,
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
        auth.logout()

        # 1. Customer logs in via UI, verifies active-only catalogue, adds to cart, places order
        _eval_js(
            window.web_page,
            """
            document.querySelector('[data-auth-tab="login"]').click();
            document.getElementById('login-username').value = 'priya.m';
            document.getElementById('login-password').value = 'CustomerSecret123';
            document.getElementById('btn-login-submit').click();
            true;
            """,
        )
        assert _wait_for_condition(
            lambda: "BOX-E2E-1" in (_eval_js(window.web_page, "document.getElementById('page-content').textContent") or ""),
            timeout_ms=5000,
        )
        assert "BOX-HIDDEN" not in (_eval_js(window.web_page, "document.getElementById('page-content').textContent") or "")

        _eval_js(window.web_page, "document.querySelector('[data-add-cart]').click(); true;")
        assert _wait_for_condition(
            lambda: _eval_js(window.web_page, "document.querySelector('[data-nav-badge=\"cartCount\"]')?.textContent") == "1",
            timeout_ms=5000,
        )

        _eval_js(window.web_page, "window.ISMSApp.navigate('customer_cart'); true;")
        assert _wait_for_condition(
            lambda: "E2E Shipping Box" in (_eval_js(window.web_page, "document.getElementById('page-content').textContent") or ""),
            timeout_ms=5000,
        )
        _eval_js(window.web_page, "document.getElementById('btn-place-order').click(); true;")
        assert _wait_for_condition(
            lambda: (
                _eval_js(window.web_page, "window.ISMSApp.getState().activeRoute") == "customer_orders"
                and "Pending Approval" in (_eval_js(window.web_page, "document.getElementById('page-content').textContent") or "")
            ),
            timeout_ms=5000,
        )

        # 2. Logout, Admin logs in, navigates to Orders, approves order, and verifies stock deducted
        _eval_js(window.web_page, "window.ISMSApp.logout(); true;")
        assert _wait_for_condition(
            lambda: not _eval_js(window.web_page, "window.ISMSApp.getState().isAuthenticated"),
            timeout_ms=5000,
        )
        _eval_js(
            window.web_page,
            """
            document.getElementById('login-username').value = 'admin';
            document.getElementById('login-password').value = 'AdminSecret123';
            document.getElementById('btn-login-submit').click();
            true;
            """,
        )
        assert _wait_for_condition(
            lambda: bool(_eval_js(window.web_page, "window.ISMSApp.getState().isAuthenticated")),
            timeout_ms=5000,
        )
        _eval_js(window.web_page, "window.ISMSApp.navigate('orders'); true;")
        assert _wait_for_condition(
            lambda: bool(_eval_js(window.web_page, "Boolean(document.querySelector('[data-approve-order]'))")),
            timeout_ms=5000,
        )
        _eval_js(window.web_page, "document.querySelector('[data-approve-order]').click(); true;")
        assert _wait_for_condition(
            lambda: bool(_eval_js(window.web_page, "Boolean(document.getElementById('confirm-modal-action'))")),
            timeout_ms=5000,
        )
        _eval_js(window.web_page, "document.getElementById('confirm-modal-action').click(); true;")
        assert _wait_for_condition(
            lambda: (
                "Approved" in (_eval_js(window.web_page, "document.getElementById('page-content').textContent") or "")
                and not _eval_js(window.web_page, "Boolean(document.querySelector('[data-approve-order]'))")
            ),
            timeout_ms=5000,
        )

        # Verify stock deducted in SQLite (10 - 1 = 9)
        assert inv.list_products(search="BOX-E2E-1")[0]["stock_quantity"] == 9
    finally:
        window.close()
        app.processEvents()
