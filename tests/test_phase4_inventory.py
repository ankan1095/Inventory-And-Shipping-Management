"""Phase 4 Inventory Management comprehensive verification tests."""

from __future__ import annotations

import json
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from app.core.validators import ValidationError
from app.database.connection import DatabaseManager
from app.database.migrations import apply_migrations, get_schema_version
from app.database.seed import (
    ROLE_INVENTORY_STAFF,
    ROLE_SHIPPING_STAFF,
    seed_initial_data,
)
from app.desktop.bridge import AppBridge
from app.desktop.main_window import MainWindow
from app.services.auth_service import AuthService, AuthorizationError, ConflictError
from app.services.inventory_service import InventoryService, NotFoundError
from tests.test_phase1_foundation import _eval_js, _get_qapp, _wait_for_condition


def _setup_admin_inventory(tmp_path: Path) -> tuple[DatabaseManager, AuthService, InventoryService]:
    db = DatabaseManager(db_path=tmp_path / "phase4.db")
    apply_migrations(db)
    seed_initial_data(db)
    auth = AuthService(db)
    auth.setup_initial_admin(
        full_name="Ankan Sen",
        username="admin",
        password="AdminPassword123",
    )
    inv = InventoryService(db, auth)
    return db, auth, inv


def test_migration_v2_and_category_supplier_crud(tmp_path: Path) -> None:
    db, _auth, inv = _setup_admin_inventory(tmp_path)
    assert get_schema_version(db) >= 2

    # Also verify a v1 database upgrades to v2 without losing existing records
    legacy_db = DatabaseManager(db_path=tmp_path / "legacy_v1.db")
    with legacy_db.transaction() as conn:
        from app.database.migrations import _migration_001_initial_schema
        from app.database.schema import SCHEMA_MIGRATIONS_TABLE_SQL

        conn.execute(SCHEMA_MIGRATIONS_TABLE_SQL)
        _migration_001_initial_schema(conn)
        conn.execute(
            "INSERT INTO schema_migrations (version, name, applied_at) VALUES (1, '001_initial_schema', '2026-01-01T00:00:00Z')"
        )
        conn.execute("INSERT INTO categories (category_name, description) VALUES ('Legacy Cat', 'Kept')")
        cat_row = conn.execute("SELECT id FROM categories WHERE category_name='Legacy Cat'").fetchone()
        conn.execute(
            """
            INSERT INTO products (sku, product_name, category_id, unit_price, stock_quantity, low_stock_threshold, is_active, created_at, updated_at)
            VALUES ('LEG-01', 'Legacy Product', ?, 99.5, 12, 5, 1, '2026-01-01T00:00:00Z', '2026-01-01T00:00:00Z')
            """,
            (int(cat_row["id"]),),
        )

    applied = apply_migrations(legacy_db)
    assert 2 in applied
    with legacy_db.connection() as conn:
        row = conn.execute("SELECT sku, selling_price, purchase_price, stock_quantity FROM products WHERE sku='LEG-01'").fetchone()
        assert row is not None
        assert float(row["selling_price"]) == 99.5
        assert float(row["purchase_price"]) == 0.0
        assert int(row["stock_quantity"]) == 12

    # Category CRUD
    cat1 = inv.create_category(category_name="Shipping Boxes", description="Cartons and mailers")
    assert cat1["category_name"] == "Shipping Boxes"
    assert cat1["is_active"] is True

    with pytest.raises(ConflictError):
        inv.create_category(category_name="shipping boxes", description="Duplicate")

    cat1_upd = inv.update_category(
        cat1["id"], category_name="Corrugated Cartons", description="Updated desc", is_active=True
    )
    assert cat1_upd["category_name"] == "Corrugated Cartons"

    cat2 = inv.create_category(category_name="Thermal Labels", description="4x6 rolls")
    inv.set_category_active(cat2["id"], False)
    active_cats = inv.list_categories(include_inactive=False)
    assert [c["id"] for c in active_cats] == [cat1["id"]]

    # Supplier CRUD
    sup1 = inv.create_supplier(
        supplier_name="Bengal PackWorks",
        contact_person="S. Chatterjee",
        phone="+91 98311 22010",
        email="orders@bengalpack.demo",
        address="Howrah Industrial Estate",
    )
    assert sup1["supplier_name"] == "Bengal PackWorks"

    with pytest.raises(ConflictError):
        inv.create_supplier(supplier_name="bengal packworks")

    sup1_upd = inv.update_supplier(
        sup1["id"],
        supplier_name="Bengal PackWorks Pvt Ltd",
        contact_person="S. Chatterjee",
        phone="+91 98311 22010",
        email="sales@bengalpack.demo",
        address="Howrah, WB",
        is_active=True,
    )
    assert sup1_upd["supplier_name"] == "Bengal PackWorks Pvt Ltd"
    inv.set_supplier_active(sup1["id"], False)
    assert inv.list_suppliers(include_inactive=False) == []
    inv.set_supplier_active(sup1["id"], True)
    assert len(inv.list_suppliers(include_inactive=False)) == 1


def test_product_crud_unique_sku_search_filters_and_low_stock(tmp_path: Path) -> None:
    _db, _auth, inv = _setup_admin_inventory(tmp_path)
    cat_box = inv.create_category(category_name="Boxes")
    cat_tape = inv.create_category(category_name="Tapes")
    sup1 = inv.create_supplier(supplier_name="Vendor A")
    sup2 = inv.create_supplier(supplier_name="Vendor B")

    p1 = inv.create_product(
        sku="box-m12",
        product_name="Medium Box",
        category_id=cat_box["id"],
        supplier_id=sup1["id"],
        description="5-ply corrugated carton",
        purchase_price=42.5,
        selling_price=68.0,
        opening_stock=50,
        low_stock_threshold=15,
    )
    assert p1["sku"] == "BOX-M12"
    assert p1["purchase_price"] == 42.5
    assert p1["selling_price"] == 68.0
    assert p1["stock_status"] == "In Stock"
    assert p1["is_low_stock"] is False

    # Opening stock must create an IN movement record
    movs = inv.list_stock_movements(product_id=p1["id"])
    assert len(movs) == 1
    assert movs[0]["movement_type"] == "IN"
    assert movs[0]["quantity"] == 50

    # Duplicate SKU rejection (case-insensitive)
    with pytest.raises(ConflictError):
        inv.create_product(
            sku="BOX-M12",
            product_name="Duplicate SKU",
            category_id=cat_box["id"],
            purchase_price=10,
            selling_price=20,
        )

    # Low-stock & Out-of-stock products
    p2 = inv.create_product(
        sku="TAPE-48",
        product_name="Security Tape",
        category_id=cat_tape["id"],
        supplier_id=sup2["id"],
        purchase_price=90.0,
        selling_price=150.0,
        opening_stock=10,
        low_stock_threshold=10,  # Equal to threshold -> Low Stock
    )
    assert p2["stock_status"] == "Low Stock"
    assert p2["is_low_stock"] is True

    p3 = inv.create_product(
        sku="LBL-001",
        product_name="Fragile Sticker",
        category_id=cat_tape["id"],
        supplier_id=sup2["id"],
        purchase_price=50.0,
        selling_price=100.0,
        opening_stock=0,
        low_stock_threshold=5,
    )
    assert p3["stock_status"] == "Out of Stock"

    # Update product metadata without altering stock
    p1_upd = inv.update_product(
        p1["id"],
        sku="BOX-M12",
        product_name="Medium Box Pro",
        category_id=cat_box["id"],
        supplier_id=sup1["id"],
        description="Updated",
        purchase_price=45.0,
        selling_price=72.0,
        low_stock_threshold=20,
        is_active=True,
    )
    assert p1_upd["product_name"] == "Medium Box Pro"
    assert p1_upd["stock_quantity"] == 50

    # Deactivate product & preserve movement history
    inv.set_product_active(p3["id"], False)
    assert [p["sku"] for p in inv.list_products(active_filter="active")] == ["BOX-M12", "TAPE-48"]
    assert [p["sku"] for p in inv.list_products(active_filter="inactive")] == ["LBL-001"]

    # Search & filter tests
    assert len(inv.list_products(search="tape")) == 1
    assert len(inv.list_products(category_id=cat_box["id"])) == 1
    assert len(inv.list_products(supplier_id=sup2["id"])) == 2
    assert [p["sku"] for p in inv.list_products(stock_status="low_stock")] == ["TAPE-48"]
    assert [p["sku"] for p in inv.list_products(stock_status="in_stock")] == ["BOX-M12"]

    # Summary check
    summary = inv.get_inventory_summary()
    assert summary["total_products"] == 3
    assert summary["active_products"] == 2
    assert summary["healthy_stock_count"] == 1
    assert summary["low_stock_only_count"] == 1
    assert summary["out_of_stock_count"] == 0  # p3 is inactive
    assert summary["total_units"] == 60
    assert summary["total_cost_value"] == round(50 * 45.0 + 10 * 90.0, 2)
    assert summary["total_selling_value"] == round(50 * 72.0 + 10 * 150.0, 2)


def test_stock_movements_negative_prevention_and_audit_history(tmp_path: Path) -> None:
    db, _auth, inv = _setup_admin_inventory(tmp_path)
    cat = inv.create_category(category_name="General")
    prod = inv.create_product(
        sku="SKU-100",
        product_name="Parcel Pouch",
        category_id=cat["id"],
        purchase_price=10,
        selling_price=20,
        opening_stock=20,
        low_stock_threshold=5,
    )

    # Stock IN
    res_in = inv.record_stock_movement(
        product_id=prod["id"],
        movement_type="IN",
        quantity=15,
        reason="Restock PO-10",
        reference_type="SUPPLIER_PO",
    )
    assert res_in["product"]["stock_quantity"] == 35
    assert res_in["movement"]["previous_quantity"] == 20
    assert res_in["movement"]["new_quantity"] == 35

    # Stock OUT
    res_out = inv.record_stock_movement(
        product_id=prod["id"],
        movement_type="OUT",
        quantity=10,
        reason="Manual dispatch sample",
    )
    assert res_out["product"]["stock_quantity"] == 25

    # Stock ADJUSTMENT (negative and positive)
    res_adj_neg = inv.record_stock_movement(
        product_id=prod["id"],
        movement_type="ADJUSTMENT",
        quantity=-5,
        reason="Damaged during handling",
        reference_type="AUDIT",
    )
    assert res_adj_neg["product"]["stock_quantity"] == 20

    res_adj_pos = inv.record_stock_movement(
        product_id=prod["id"],
        movement_type="ADJUSTMENT",
        quantity=4,
        reason="Found extra pack in bin",
        reference_type="AUDIT",
    )
    assert res_adj_pos["product"]["stock_quantity"] == 24

    # Prevent negative stock via OUT
    with pytest.raises(ValidationError, match="Insufficient stock"):
        inv.record_stock_movement(
            product_id=prod["id"],
            movement_type="OUT",
            quantity=25,
            reason="Over-deduct test",
        )

    # Prevent negative stock via ADJUSTMENT
    with pytest.raises(ValidationError, match="Insufficient stock"):
        inv.record_stock_movement(
            product_id=prod["id"],
            movement_type="ADJUSTMENT",
            quantity=-25,
            reason="Over-adjust test",
        )

    # Zero adjustment rejected
    with pytest.raises(ValidationError):
        inv.record_stock_movement(
            product_id=prod["id"],
            movement_type="ADJUSTMENT",
            quantity=0,
            reason="Zero adjustment",
        )

    # Verify DB CHECK constraint also blocks negative stock directly
    with pytest.raises(sqlite3.IntegrityError):
        with db.transaction() as conn:
            conn.execute("UPDATE products SET stock_quantity = -1 WHERE id = ?", (prod["id"],))

    # Verify full immutable audit history (opening IN + IN + OUT + 2 ADJUSTMENT = 5)
    history = inv.list_stock_movements(product_id=prod["id"])
    assert len(history) == 5
    assert history[0]["new_quantity"] == 24
    assert history[-1]["movement_type"] == "IN"
    assert history[-1]["reason"] == "Opening stock on product creation"


def test_concurrent_stock_update_safety(tmp_path: Path) -> None:
    db, _auth, inv = _setup_admin_inventory(tmp_path)
    cat = inv.create_category(category_name="Concurrent")
    prod = inv.create_product(
        sku="CONC-01",
        product_name="Concurrent Item",
        category_id=cat["id"],
        purchase_price=5,
        selling_price=10,
        opening_stock=30,
        low_stock_threshold=5,
    )

    def worker(worker_idx: int) -> bool:
        # Each worker uses its own InventoryService/AuthService session against the same SQLite DB
        w_auth = AuthService(db)
        w_auth.login("admin", "AdminPassword123")
        w_inv = InventoryService(db, w_auth)
        try:
            w_inv.record_stock_movement(
                product_id=prod["id"],
                movement_type="OUT",
                quantity=3,
                reason=f"Concurrent worker {worker_idx}",
            )
            return True
        except ValidationError:
            return False

    # 15 workers each trying to deduct 3 units from 30 available => at most 10 succeed!
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(worker, range(15)))

    succeeded = sum(1 for r in results if r)
    failed = sum(1 for r in results if not r)
    assert succeeded == 10
    assert failed == 5

    final_prod = inv.get_product(prod["id"])
    assert final_prod["stock_quantity"] == 0
    movements = inv.list_stock_movements(product_id=prod["id"])
    assert len(movements) == 11  # 1 opening IN + 10 OUT


def test_inventory_rbac_enforcement_across_roles(tmp_path: Path) -> None:
    db, auth, inv = _setup_admin_inventory(tmp_path)
    cat = inv.create_category(category_name="Protected")
    prod = inv.create_product(
        sku="PROT-1",
        product_name="Protected Product",
        category_id=cat["id"],
        purchase_price=10,
        selling_price=20,
        opening_stock=10,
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
    auth.register_customer(
        full_name="Priya Mehta",
        username="priya.m",
        password="CustomerPassword123",
        phone="+91 98300 41290",
        email="priya@example.com",
        address="42 Park Street, Kolkata",
    )

    bridge = AppBridge(
        preferences_path=tmp_path / "prefs.json",
        db_path=tmp_path / "phase4.db",
    )

    # Customer must be rejected from all Inventory endpoints
    assert json.loads(bridge.login("priya.m", "CustomerPassword123"))["success"] is True
    for raw in (
        bridge.list_categories(True, ""),
        bridge.save_category(json.dumps({"category_name": "Hack"})),
        bridge.list_suppliers(True, ""),
        bridge.list_products("{}"),
        bridge.save_product(json.dumps({"sku": "HACK", "product_name": "Hack", "category_id": cat["id"], "purchase_price": 1, "selling_price": 2})),
        bridge.record_stock_movement(json.dumps({"product_id": prod["id"], "movement_type": "OUT", "quantity": 1, "reason": "hack"})),
        bridge.get_inventory_summary(),
    ):
        res = json.loads(raw)
        assert res["success"] is False
        assert "permission" in res["error"].lower()

    # Shipping Staff must also be rejected from inventory management
    assert json.loads(bridge.login("arjun.ship", "StaffPassword123"))["success"] is True
    assert json.loads(bridge.save_product(json.dumps({"sku": "HACK2", "product_name": "Hack", "category_id": cat["id"], "purchase_price": 1, "selling_price": 2})))["success"] is False
    assert json.loads(bridge.record_stock_movement(json.dumps({"product_id": prod["id"], "movement_type": "IN", "quantity": 5, "reason": "hack"})))["success"] is False

    # Inventory Staff IS permitted
    assert json.loads(bridge.login("riya.inv", "StaffPassword123"))["success"] is True
    mov_res = json.loads(
        bridge.record_stock_movement(
            json.dumps(
                {
                    "product_id": prod["id"],
                    "movement_type": "IN",
                    "quantity": 5,
                    "reason": "Inventory staff restock",
                }
            )
        )
    )
    assert mov_res["success"] is True
    assert mov_res["data"]["product"]["stock_quantity"] == 15


def test_desktop_window_inventory_crud_and_stock_ui(tmp_path: Path) -> None:
    app = _get_qapp()
    window = MainWindow(
        preferences_path=tmp_path / "ui_prefs.json",
        db_path=tmp_path / "ui_phase4.db",
    )
    window.show()

    try:
        assert _wait_for_condition(lambda: window.is_loaded, timeout_ms=10000)
        assert _wait_for_condition(
            lambda: bool(_eval_js(window.web_page, "Boolean(window.__ismsUiReady)")),
            timeout_ms=10000,
        )

        # Complete First-Run Admin Setup
        _eval_js(
            window.web_page,
            """
            document.getElementById('adm-name').value = 'Ankan Sen';
            document.getElementById('adm-user').value = 'admin';
            document.getElementById('adm-pass').value = 'AdminSecret123';
            document.getElementById('adm-pass2').value = 'AdminSecret123';
            document.getElementById('btn-setup-submit').click();
            true;
            """,
        )
        assert _wait_for_condition(
            lambda: bool(_eval_js(window.web_page, "window.ISMSApp.getState().isAuthenticated")),
            timeout_ms=5000,
        )

        # 1. Create Category via UI
        _eval_js(window.web_page, "window.ISMSApp.navigate('categories'); true;")
        assert _wait_for_condition(
            lambda: bool(_eval_js(window.web_page, "Boolean(document.getElementById('btn-add-cat'))")),
            timeout_ms=5000,
        )
        _eval_js(window.web_page, "document.getElementById('btn-add-cat').click(); true;")
        _eval_js(
            window.web_page,
            """
            document.getElementById('cm-name').value = 'Shipping Cartons';
            document.getElementById('cm-desc').value = 'Corrugated packaging';
            document.getElementById('cm-save').click();
            true;
            """,
        )
        assert _wait_for_condition(
            lambda: "Shipping Cartons" in (_eval_js(window.web_page, "document.getElementById('page-content').textContent") or ""),
            timeout_ms=5000,
        )

        # 2. Create Supplier via UI
        _eval_js(window.web_page, "window.ISMSApp.navigate('suppliers'); true;")
        assert _wait_for_condition(
            lambda: bool(_eval_js(window.web_page, "Boolean(document.getElementById('btn-add-sup'))")),
            timeout_ms=5000,
        )
        _eval_js(window.web_page, "document.getElementById('btn-add-sup').click(); true;")
        _eval_js(
            window.web_page,
            """
            document.getElementById('sm-name').value = 'Bengal PackWorks';
            document.getElementById('sm-contact').value = 'S. Chatterjee';
            document.getElementById('sm-phone').value = '+91 98311 22010';
            document.getElementById('sm-save').click();
            true;
            """,
        )
        assert _wait_for_condition(
            lambda: "Bengal PackWorks" in (_eval_js(window.web_page, "document.getElementById('page-content').textContent") or ""),
            timeout_ms=5000,
        )

        # 3. Create Product via UI & verify live listing
        _eval_js(window.web_page, "window.ISMSApp.navigate('products'); true;")
        assert _wait_for_condition(
            lambda: bool(_eval_js(window.web_page, "Boolean(document.getElementById('btn-add-product'))")),
            timeout_ms=5000,
        )
        _eval_js(window.web_page, "document.getElementById('btn-add-product').click(); true;")
        _eval_js(
            window.web_page,
            """
            document.getElementById('pm-sku').value = 'BOX-UI-01';
            document.getElementById('pm-name').value = 'Live UI Box';
            document.getElementById('pm-buy').value = '40.00';
            document.getElementById('pm-sell').value = '75.00';
            document.getElementById('pm-stock').value = '8';
            document.getElementById('pm-thresh').value = '10';
            document.getElementById('pm-save').click();
            true;
            """,
        )
        assert _wait_for_condition(
            lambda: (
                "BOX-UI-01" in (_eval_js(window.web_page, "document.getElementById('page-content').textContent") or "")
                and "Low Stock" in (_eval_js(window.web_page, "document.getElementById('page-content').textContent") or "")
            ),
            timeout_ms=5000,
        )

        # 4. Duplicate SKU blocked in UI modal
        _eval_js(window.web_page, "document.getElementById('btn-add-product').click(); true;")
        _eval_js(
            window.web_page,
            """
            document.getElementById('pm-sku').value = 'BOX-UI-01';
            document.getElementById('pm-name').value = 'Duplicate UI Box';
            document.getElementById('pm-buy').value = '10';
            document.getElementById('pm-sell').value = '20';
            document.getElementById('pm-save').click();
            true;
            """,
        )
        assert _wait_for_condition(
            lambda: "already exists" in (_eval_js(window.web_page, "document.getElementById('pm-global-err').textContent") or "").lower(),
            timeout_ms=5000,
        )
        _eval_js(window.web_page, "window.ISMSComponents.closeModal(); true;")

        # 5. Inventory Stock IN + Negative stock rejection in UI
        _eval_js(window.web_page, "window.ISMSApp.navigate('inventory'); true;")
        assert _wait_for_condition(
            lambda: bool(_eval_js(window.web_page, "Boolean(document.getElementById('btn-stock-adj'))")),
            timeout_ms=5000,
        )
        _eval_js(window.web_page, "document.getElementById('btn-stock-adj').click(); true;")
        _eval_js(
            window.web_page,
            """
            document.getElementById('mv-type').value = 'OUT';
            document.getElementById('mv-qty').value = '999';
            document.getElementById('mv-reason').value = 'Too much';
            document.getElementById('mv-save').click();
            true;
            """,
        )
        assert _wait_for_condition(
            lambda: "insufficient stock" in (_eval_js(window.web_page, "document.getElementById('mv-global-err').textContent") or "").lower(),
            timeout_ms=5000,
        )

        # Valid Stock IN (8 + 12 = 20 -> In Stock!)
        _eval_js(
            window.web_page,
            """
            document.getElementById('mv-type').value = 'IN';
            document.getElementById('mv-qty').value = '12';
            document.getElementById('mv-reason').value = 'Restock via UI';
            document.getElementById('mv-save').click();
            true;
            """,
        )
        assert _wait_for_condition(
            lambda: (
                "Restock via UI" in (_eval_js(window.web_page, "document.getElementById('page-content').textContent") or "")
                and "In Stock" in (_eval_js(window.web_page, "document.getElementById('page-content').textContent") or "")
            ),
            timeout_ms=5000,
        )
    finally:
        window.close()
        app.processEvents()
