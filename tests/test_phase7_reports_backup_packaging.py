"""Phase 7 Reports, PDF Export, Audit Logs, Backup & Restore verification tests."""

from __future__ import annotations

import json
import re
import sqlite3
from pathlib import Path

import pytest

from app.core.validators import ValidationError
from app.database.connection import DatabaseManager
from app.database.migrations import apply_migrations
from app.database.seed import ROLE_SHIPPING_STAFF, seed_initial_data
from app.desktop.main_window import MainWindow
from app.services.auth_service import AuthService, AuthorizationError
from app.services.backup_service import BackupError, BackupService
from app.services.inventory_service import InventoryService
from app.services.order_service import OrderService
from app.services.pdf_export_service import PdfExportService
from app.services.report_service import ReportService
from app.services.shipping_service import ShippingService
from tests.test_phase1_foundation import _eval_js, _get_qapp, _wait_for_condition


def _bootstrap_phase7(tmp_path: Path):
    db_path = tmp_path / "phase7.db"
    backups_dir = tmp_path / "backups"
    db = DatabaseManager(db_path=db_path)
    apply_migrations(db)
    seed_initial_data(db)

    auth = AuthService(db)
    auth.setup_initial_admin(
        full_name="Ankan Sen",
        username="admin",
        password="AdminPassword123",
    )
    inv = InventoryService(db, auth)
    cat = inv.create_category(category_name="Boxes")
    sup = inv.create_supplier(supplier_name="Bengal PackWorks")
    p1 = inv.create_product(
        sku="BOX-RPT-1",
        product_name="Report Box Medium",
        category_id=cat["id"],
        supplier_id=sup["id"],
        purchase_price=50.0,
        selling_price=100.0,
        opening_stock=20,
        low_stock_threshold=5,
    )
    p2 = inv.create_product(
        sku="BOX-RPT-2",
        product_name="Report Box Low",
        category_id=cat["id"],
        supplier_id=sup["id"],
        purchase_price=30.0,
        selling_price=60.0,
        opening_stock=3,
        low_stock_threshold=5,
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
    orders = OrderService(db, auth)
    orders.add_to_cart(p1["id"], 2)
    ord1 = orders.place_order(
        recipient_name="Priya Mehta",
        contact_number="+91 98300 41290",
        delivery_address="42 Park Street, Kolkata 700016",
    )
    orders.add_to_cart(p2["id"], 1)
    ord2 = orders.place_order(
        recipient_name="Priya Mehta",
        contact_number="+91 98300 41290",
        delivery_address="42 Park Street, Kolkata 700016",
    )
    auth.logout()

    auth.login("admin", "AdminPassword123")
    approved = orders.approve_order(ord1["id"])
    orders.reject_order(ord2["id"], "Test rejection")

    shipping = ShippingService(db, auth)
    ship_id = approved["shipment"]["id"]
    shipping.update_shipment_status(ship_id, "Packed", "Packed")
    shipping.update_shipment_status(ship_id, "Shipped", "Shipped")
    shipping.update_shipment_status(ship_id, "Out for Delivery", "Out")
    shipping.update_shipment_status(ship_id, "Delivered", "Delivered to Priya")

    reports = ReportService(db, auth)
    pdf = PdfExportService(auth, reports)
    backup = BackupService(db, auth, backups_dir=backups_dir)
    return db, auth, inv, orders, shipping, reports, pdf, backup, cat["id"]


def test_reports_accuracy_filtering_and_purchase_price_privacy(tmp_path: Path) -> None:
    db, auth, _inv, _orders, _shipping, reports, _pdf, _backup, cat_id = _bootstrap_phase7(tmp_path)

    # 1. Inventory Report accuracy (Admin sees purchase price & cost valuation)
    inv_rep = reports.get_inventory_report()
    s = inv_rep["summary"]
    assert s["total_skus"] == 2
    assert s["total_units"] == 21  # (20 - 2) + 3
    assert s["low_stock_count"] == 1
    assert s["include_cost_data"] is True
    assert s["total_cost_valuation"] == round(18 * 50.0 + 3 * 30.0, 2)
    assert s["total_selling_valuation"] == round(18 * 100.0 + 3 * 60.0, 2)

    low_only = reports.get_inventory_report(category_id=cat_id, stock_status="low_stock")
    assert len(low_only["rows"]) == 1
    assert low_only["rows"][0]["sku"] == "BOX-RPT-2"

    # 2. Orders Report accuracy & filtering
    ord_rep = reports.get_orders_report()
    assert ord_rep["summary"]["total_orders"] == 2
    assert ord_rep["summary"]["approved_or_completed_count"] == 1
    assert ord_rep["summary"]["rejected_or_cancelled_count"] == 1
    assert ord_rep["summary"]["confirmed_revenue"] == 200.0
    assert ord_rep["rows"][1]["products_summary"] == "BOX-RPT-1 x2"

    completed_only = reports.get_orders_report(status_filter="Completed")
    assert len(completed_only["rows"]) == 1

    with pytest.raises(ValidationError):
        reports.get_orders_report(date_from="2026-12-10", date_to="2026-12-01")

    # 3. Shipping Report accuracy
    shp_rep = reports.get_shipping_report(status_filter="Delivered")
    assert shp_rep["summary"]["total_shipments"] == 1
    assert shp_rep["summary"]["delivered_count"] == 1
    assert shp_rep["rows"][0]["delivered_at"] is not None

    # 4. Purchase price privacy: grant Shipping Staff reports.view (without products.manage)
    staff_data = auth.list_staff_management_data()
    ship_role_id = next(r["id"] for r in staff_data["roles"] if r["role_name"] == ROLE_SHIPPING_STAFF)
    auth.update_role_permissions(ship_role_id, ["dashboard.view", "orders.view", "shipping.view", "reports.view"])

    auth.login("arjun.ship", "StaffPassword123")
    staff_inv_rep = reports.get_inventory_report()
    assert staff_inv_rep["summary"]["include_cost_data"] is False
    assert "total_cost_valuation" not in staff_inv_rep["summary"]
    assert "purchase_price" not in staff_inv_rep["rows"][0]
    assert "cost_valuation" not in staff_inv_rep["rows"][0]

    # Customer cannot view reports
    auth.login("priya.m", "CustomerPassword123")
    with pytest.raises(AuthorizationError):
        reports.get_inventory_report()


def test_pdf_export_single_and_multipage(tmp_path: Path) -> None:
    _db, _auth, inv, _orders, _shipping, _reports, pdf, _backup, cat_id = _bootstrap_phase7(tmp_path)

    # Export Orders & Shipping PDFs
    ord_pdf = pdf.export_report_pdf(
        report_type="orders",
        output_path=tmp_path / "orders_sample.pdf",
    )
    shp_pdf = pdf.export_report_pdf(
        report_type="shipping",
        output_path=tmp_path / "shipping_sample.pdf",
    )
    assert Path(ord_pdf["file_path"]).read_bytes().startswith(b"%PDF-")
    assert Path(shp_pdf["file_path"]).read_bytes().startswith(b"%PDF-")

    # Multi-page Inventory PDF (seed 65 products so ReportLab spans >= 2 pages)
    for idx in range(65):
        inv.create_product(
            sku=f"MULTI-{idx:03d}",
            product_name=f"Multi-Page Test Product {idx:03d}",
            category_id=cat_id,
            purchase_price=10.0 + idx,
            selling_price=20.0 + idx,
            opening_stock=5,
        )

    inv_pdf = pdf.export_report_pdf(
        report_type="inventory",
        output_path=tmp_path / "inventory_multipage.pdf",
    )
    pdf_bytes = Path(inv_pdf["file_path"]).read_bytes()
    assert pdf_bytes.startswith(b"%PDF-")
    # Count PDF page objects (/Type /Page excluding /Pages)
    page_count = len(re.findall(rb"/Type\s*/Page\b", pdf_bytes))
    assert page_count >= 2


def test_audit_logs_filtering_and_privacy(tmp_path: Path) -> None:
    _db, auth, _inv, _orders, _shipping, reports, _pdf, _backup, _cat_id = _bootstrap_phase7(tmp_path)

    audit_all = reports.list_audit_logs()
    assert len(audit_all["logs"]) >= 5
    serialized = json.dumps(audit_all)
    assert "$argon2" not in serialized
    assert "password_hash" not in serialized

    approved_only = reports.list_audit_logs(action="ORDER_APPROVED", actor="Ankan")
    assert len(approved_only["logs"]) == 1
    assert approved_only["logs"][0]["action"] == "ORDER_APPROVED"

    # Unauthorized roles rejected
    auth.login("priya.m", "CustomerPassword123")
    with pytest.raises(AuthorizationError):
        reports.list_audit_logs()


def test_backup_integrity_restore_validation_and_rollback(tmp_path: Path) -> None:
    db, auth, inv, _orders, _shipping, _reports, _pdf, backup, cat_id = _bootstrap_phase7(tmp_path)

    # 1. Create verified backup
    bk = backup.create_backup()
    bk_path = Path(bk["file_path"])
    assert bk_path.is_file()
    assert bk["schema_version"] == 4

    # 2. Mutate live DB after backup
    p_after = inv.create_product(
        sku="AFTER-BK",
        product_name="Created After Backup",
        category_id=cat_id,
        purchase_price=10.0,
        selling_price=25.0,
        opening_stock=10,
    )
    assert len(inv.list_products(search="AFTER-BK")) == 1

    # 3. Reject corrupt / non-SQLite / unsupported databases without touching live DB
    corrupt_file = tmp_path / "corrupt.db"
    corrupt_file.write_bytes(b"NOT A SQLITE DATABASE AT ALL")
    with pytest.raises(ValidationError):
        backup.restore_from_backup(corrupt_file)

    empty_db = tmp_path / "wrong_schema.db"
    c = sqlite3.connect(str(empty_db))
    c.execute("CREATE TABLE unrelated (id INTEGER PRIMARY KEY);")
    c.commit()
    c.close()
    with pytest.raises(ValidationError, match="Unsupported database"):
        backup.restore_from_backup(empty_db)

    # Live DB still intact
    assert len(inv.list_products(search="AFTER-BK")) == 1

    # 4. Simulated swap failure triggers rollback and preserves live DB
    with pytest.raises(BackupError, match="rolled back"):
        backup.restore_from_backup(bk_path, simulate_swap_error=True)
    assert len(inv.list_products(search="AFTER-BK")) == 1

    # 5. Real restore creates automatic pre-restore backup & reverts AFTER-BK
    restore_res = backup.restore_from_backup(bk_path)
    assert Path(restore_res["pre_restore_backup"]).is_file()
    assert inv.list_products(search="AFTER-BK") == []
    assert len(inv.list_products()) == 2
    backups_list = backup.list_backups()
    assert any(b["filename"].startswith("isms_pre_restore_") for b in backups_list)

    # Suppress unused variable warning
    assert p_after["sku"] == "AFTER-BK"


def test_desktop_window_persistence_reports_audit_and_backup_ui(tmp_path: Path) -> None:
    app = _get_qapp()
    prefs_file = tmp_path / "ui_prefs.json"
    db_file = tmp_path / "ui_phase7.db"
    bk_dir = tmp_path / "ui_backups"

    win1 = MainWindow(preferences_path=prefs_file, db_path=db_file, backups_dir=bk_dir)
    win1.show()

    try:
        assert _wait_for_condition(lambda: win1.is_loaded, timeout_ms=10000)
        assert _wait_for_condition(
            lambda: bool(_eval_js(win1.web_page, "Boolean(window.__ismsUiReady)")),
            timeout_ms=10000,
        )

        # Setup Admin & data via Python services
        auth = win1.bridge.auth_service
        auth.setup_initial_admin(full_name="Ankan Sen", username="admin", password="AdminSecret123")
        inv = win1.bridge.inventory_service
        cat = inv.create_category(category_name="Boxes")
        inv.create_product(
            sku="PERSIST-1",
            product_name="Persistent Box",
            category_id=cat["id"],
            purchase_price=20.0,
            selling_price=50.0,
            opening_stock=12,
        )
        auth.logout()

        # Login via UI, visit Reports -> Inventory Report + Audit Logs
        _eval_js(
            win1.web_page,
            """
            document.querySelector('[data-auth-tab="login"]').click();
            document.getElementById('login-username').value = 'admin';
            document.getElementById('login-password').value = 'AdminSecret123';
            document.getElementById('btn-login-submit').click();
            true;
            """,
        )
        assert _wait_for_condition(
            lambda: bool(_eval_js(win1.web_page, "window.ISMSApp.getState().isAuthenticated")),
            timeout_ms=5000,
        )

        _eval_js(win1.web_page, "window.ISMSApp.navigate('reports'); true;")
        assert _wait_for_condition(
            lambda: "PERSIST-1" in (_eval_js(win1.web_page, "document.getElementById('page-content').textContent") or ""),
            timeout_ms=5000,
        )

        _eval_js(win1.web_page, "document.querySelector('[data-rep-tab=\"audit\"]').click(); true;")
        assert _wait_for_condition(
            lambda: "PRODUCT_CREATED" in (_eval_js(win1.web_page, "document.getElementById('page-content').textContent") or ""),
            timeout_ms=5000,
        )

        # Visit Settings & create backup via UI button
        _eval_js(win1.web_page, "window.ISMSApp.navigate('settings'); true;")
        assert _wait_for_condition(
            lambda: bool(_eval_js(win1.web_page, "Boolean(document.getElementById('btn-create-backup'))")),
            timeout_ms=5000,
        )
        _eval_js(win1.web_page, "document.getElementById('btn-create-backup').click(); true;")
        assert _wait_for_condition(
            lambda: "isms_backup_" in (_eval_js(win1.web_page, "document.getElementById('page-content').textContent") or ""),
            timeout_ms=5000,
        )
    finally:
        win1.close()
        app.processEvents()

    # Restart window and confirm DB records persist
    win2 = MainWindow(preferences_path=prefs_file, db_path=db_file, backups_dir=bk_dir)
    win2.show()
    try:
        assert _wait_for_condition(lambda: win2.is_loaded, timeout_ms=10000)
        assert _wait_for_condition(
            lambda: bool(_eval_js(win2.web_page, "Boolean(window.__ismsUiReady)")),
            timeout_ms=10000,
        )
        assert _eval_js(win2.web_page, "window.ISMSApp.getState().needsAdminSetup") is False
        win2.bridge.auth_service.login("admin", "AdminSecret123")
        assert len(win2.bridge.inventory_service.list_products(search="PERSIST-1")) == 1
    finally:
        win2.close()
        app.processEvents()
