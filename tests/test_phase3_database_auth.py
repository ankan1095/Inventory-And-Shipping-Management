"""Phase 3 Database, Authentication, and RBAC verification tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.core.security import verify_password
from app.core.validators import ValidationError
from app.database.connection import DatabaseManager
from app.database.migrations import MIGRATIONS, apply_migrations, get_schema_version
from app.database.seed import (
    ROLE_ADMIN,
    ROLE_CUSTOMER,
    ROLE_INVENTORY_STAFF,
    ROLE_SHIPPING_STAFF,
    seed_initial_data,
)
from app.desktop.bridge import AppBridge
from app.desktop.main_window import MainWindow
from app.services.auth_service import (
    AuthService,
    AuthenticationError,
    AuthorizationError,
    ConflictError,
)
from tests.test_phase1_foundation import _eval_js, _get_qapp, _wait_for_condition


def _setup_db(tmp_path: Path) -> DatabaseManager:
    db = DatabaseManager(db_path=tmp_path / "phase3_test.db")
    apply_migrations(db)
    seed_initial_data(db)
    return db


def test_schema_migrations_foreign_keys_and_idempotent_seed(tmp_path: Path) -> None:
    db = _setup_db(tmp_path)
    assert get_schema_version(db) == MIGRATIONS[-1].version

    # Re-applying migrations and seed must be idempotent
    assert apply_migrations(db) == []
    seed_initial_data(db)

    expected_tables = {
        "schema_migrations",
        "roles",
        "permissions",
        "role_permissions",
        "users",
        "categories",
        "suppliers",
        "products",
        "stock_movements",
        "customers",
        "orders",
        "order_items",
        "shipments",
        "shipment_events",
        "audit_logs",
        "app_settings",
    }

    with db.connection() as conn:
        fk_status = conn.execute("PRAGMA foreign_keys;").fetchone()[0]
        assert fk_status == 1

        tables = {
            r["name"]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }
        assert expected_tables.issubset(tables)

        role_names = {
            r["role_name"] for r in conn.execute("SELECT role_name FROM roles").fetchall()
        }
        assert role_names == {
            ROLE_ADMIN,
            ROLE_INVENTORY_STAFF,
            ROLE_SHIPPING_STAFF,
            ROLE_CUSTOMER,
        }

        user_count = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        assert user_count == 0  # No hardcoded users seeded

        settings = {
            r["setting_key"]: r["setting_value"]
            for r in conn.execute("SELECT setting_key, setting_value FROM app_settings").fetchall()
        }
        assert settings["default_shipping_charge"] == "0.00"
        assert settings["default_low_stock_threshold"] == "10"


def test_first_run_admin_setup_hashing_and_single_setup_guard(tmp_path: Path) -> None:
    db = _setup_db(tmp_path)
    auth = AuthService(db)

    assert auth.has_admin_account() is False

    # Customer self-registration blocked until initial Admin exists
    with pytest.raises(ConflictError):
        auth.register_customer(
            full_name="Priya Mehta",
            username="priya.m",
            password="StrongPassword123",
            phone="+91 98300 41290",
            email="priya@example.com",
            address="42 Park Street, Kolkata",
        )

    admin_session = auth.setup_initial_admin(
        full_name="Ankan Sen",
        username="admin",
        password="AdminStrongPassword!",
    )
    assert admin_session.role_name == ROLE_ADMIN
    assert auth.has_admin_account() is True
    assert "staff" in admin_session.allowed_routes

    with db.connection() as conn:
        row = conn.execute(
            "SELECT password_hash FROM users WHERE username = ?", ("admin",)
        ).fetchone()
        assert row is not None
        assert row["password_hash"].startswith("$argon2")
        assert verify_password(row["password_hash"], "AdminStrongPassword!")
        assert not verify_password(row["password_hash"], "wrong")

    # Second setup attempt must be blocked
    with pytest.raises(ConflictError):
        auth.setup_initial_admin(
            full_name="Attacker",
            username="admin2",
            password="AnotherPassword123",
        )


def test_customer_registration_login_inactive_and_rbac_enforcement(tmp_path: Path) -> None:
    db = _setup_db(tmp_path)
    auth = AuthService(db)
    auth.setup_initial_admin(
        full_name="Ankan Sen",
        username="admin",
        password="AdminPassword123",
    )

    # Admin creates Inventory Staff and Shipping Staff
    inv_user = auth.create_staff_account(
        full_name="Riya Das",
        username="riya.inv",
        password="StaffPassword123",
        role_name=ROLE_INVENTORY_STAFF,
    )
    assert inv_user["role_name"] == ROLE_INVENTORY_STAFF

    ship_user = auth.create_staff_account(
        full_name="Arjun Roy",
        username="arjun.ship",
        password="StaffPassword123",
        role_name=ROLE_SHIPPING_STAFF,
    )
    assert ship_user["role_name"] == ROLE_SHIPPING_STAFF

    # Admin cannot create Admin or Customer via create_staff_account
    with pytest.raises(ValidationError):
        auth.create_staff_account(
            full_name="Fake Admin",
            username="fakeadmin",
            password="Password1234",
            role_name=ROLE_ADMIN,
        )

    # Admin cannot deactivate own account
    with pytest.raises(ValidationError):
        auth.set_user_active(auth.current_session.user_id, False)

    # Logout clears session
    auth.logout()
    assert auth.current_session is None
    with pytest.raises(AuthenticationError):
        auth.list_staff_management_data()

    # Customer self-registration ignores role escalation via bridge JSON
    bridge = AppBridge(
        preferences_path=tmp_path / "prefs.json",
        db_path=tmp_path / "phase3_test.db",
    )
    reg_res = json.loads(
        bridge.register_customer(
            json.dumps(
                {
                    "full_name": "Priya Mehta",
                    "username": "priya.mehta",
                    "password": "CustomerPassword123",
                    "phone": "+91 98300 41290",
                    "email": "priya@example.com",
                    "address": "42 Park Street, Kolkata 700016",
                    "role": "Admin",
                    "role_name": "Admin",
                }
            )
        )
    )
    assert reg_res["success"] is True
    assert reg_res["data"]["user"]["role_name"] == ROLE_CUSTOMER
    assert "password_hash" not in json.dumps(reg_res)

    # Customer is blocked in Python from Admin/Staff endpoints
    for forbidden in (
        bridge.list_staff_management_data(),
        bridge.create_staff_user(
            json.dumps(
                {
                    "full_name": "Bypass",
                    "username": "bypass.staff",
                    "password": "Password123",
                    "role_name": ROLE_INVENTORY_STAFF,
                }
            )
        ),
        bridge.list_customers(),
        bridge.set_user_active(inv_user["id"], False),
    ):
        parsed = json.loads(forbidden)
        assert parsed["success"] is False
        assert "permission" in parsed["error"].lower()

    # Inventory Staff login & RBAC
    staff_login = json.loads(bridge.login("riya.inv", "StaffPassword123"))
    assert staff_login["success"] is True
    assert staff_login["data"]["user"]["allowed_routes"] == [
        "dashboard",
        "products",
        "categories",
        "inventory",
        "suppliers",
    ]
    assert json.loads(bridge.list_staff_management_data())["success"] is False

    # Wrong password fails
    assert json.loads(bridge.login("riya.inv", "WrongPass"))["success"] is False

    # Admin deactivates Inventory Staff -> login blocked
    assert json.loads(bridge.login("admin", "AdminPassword123"))["success"] is True
    assert json.loads(bridge.set_user_active(inv_user["id"], False))["success"] is True
    blocked_login = json.loads(bridge.login("riya.inv", "StaffPassword123"))
    assert blocked_login["success"] is False
    assert "inactive" in blocked_login["error"].lower()

    # Admin updates Shipping Staff permissions (and cannot grant staff.manage)
    roles_data = json.loads(bridge.list_staff_management_data())["data"]["roles"]
    ship_role_id = next(r["id"] for r in roles_data if r["role_name"] == ROLE_SHIPPING_STAFF)
    assert (
        json.loads(
            bridge.update_role_permissions(ship_role_id, json.dumps(["dashboard.view", "staff.manage"]))
        )["success"]
        is False
    )
    ok_perm = json.loads(
        bridge.update_role_permissions(
            ship_role_id,
            json.dumps(["dashboard.view", "orders.view", "shipping.view", "shipping.update", "reports.view"]),
        )
    )
    assert ok_perm["success"] is True
    ship_login = json.loads(bridge.login("arjun.ship", "StaffPassword123"))
    assert "reports" in ship_login["data"]["user"]["allowed_routes"]

    # Restart simulation: fresh AppBridge starts unauthenticated
    fresh_bridge = AppBridge(
        preferences_path=tmp_path / "prefs.json",
        db_path=tmp_path / "phase3_test.db",
    )
    state = json.loads(fresh_bridge.get_auth_state())["data"]
    assert state["needs_admin_setup"] is False
    assert state["authenticated"] is False


def test_desktop_window_first_run_setup_login_and_rbac_ui(tmp_path: Path) -> None:
    app = _get_qapp()
    prefs_file = tmp_path / "ui_prefs.json"
    db_file = tmp_path / "ui_phase3.db"
    window = MainWindow(preferences_path=prefs_file, db_path=db_file)
    window.show()

    try:
        assert _wait_for_condition(lambda: window.is_loaded, timeout_ms=10000)
        assert _wait_for_condition(
            lambda: bool(_eval_js(window.web_page, "Boolean(window.__ismsUiReady)")),
            timeout_ms=10000,
        )

        # Fresh DB must land on First-Run Admin Setup tab
        assert _eval_js(window.web_page, "window.ISMSApp.getState().needsAdminSetup") is True
        assert "Create Initial Admin Account" in (
            _eval_js(window.web_page, "document.getElementById('auth-tab-body').textContent") or ""
        )

        # Submit First-Run Admin Setup via DOM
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
        assert _eval_js(window.web_page, "document.getElementById('topbar-role-select') === null") is True

        # Navigate to Staff & Roles and verify Admin is loaded from SQLite
        _eval_js(window.web_page, "window.ISMSApp.navigate('staff'); true;")
        assert _wait_for_condition(
            lambda: "Ankan Sen" in (_eval_js(window.web_page, "document.getElementById('page-content').textContent") or ""),
            timeout_ms=5000,
        )

        # Create Staff account via modal UI
        _eval_js(window.web_page, "document.getElementById('btn-add-staff').click(); true;")
        _eval_js(
            window.web_page,
            """
            document.getElementById('st-name').value = 'Riya Das';
            document.getElementById('st-user').value = 'riya.inv';
            document.getElementById('st-role').value = 'Inventory Staff';
            document.getElementById('st-pass').value = 'StaffSecret123';
            document.getElementById('st-save').click();
            true;
            """,
        )
        assert _wait_for_condition(
            lambda: "riya.inv" in (_eval_js(window.web_page, "document.getElementById('page-content').textContent") or ""),
            timeout_ms=5000,
        )

        # Logout and sign in as Inventory Staff
        _eval_js(window.web_page, "window.ISMSApp.logout(); true;")
        assert _wait_for_condition(
            lambda: not _eval_js(window.web_page, "window.ISMSApp.getState().isAuthenticated"),
            timeout_ms=5000,
        )
        _eval_js(
            window.web_page,
            """
            document.getElementById('login-username').value = 'riya.inv';
            document.getElementById('login-password').value = 'StaffSecret123';
            document.getElementById('btn-login-submit').click();
            true;
            """,
        )
        assert _wait_for_condition(
            lambda: bool(_eval_js(window.web_page, "window.ISMSApp.getState().isAuthenticated")),
            timeout_ms=5000,
        )
        staff_routes = json.loads(
            _eval_js(
                window.web_page,
                "JSON.stringify(Array.from(document.querySelectorAll('[data-route]')).map(el => el.getAttribute('data-route')))",
            )
        )
        assert staff_routes == ["dashboard", "products", "categories", "inventory", "suppliers"]

        # Logout and self-register a Customer via UI
        _eval_js(window.web_page, "window.ISMSApp.logout(); true;")
        assert _wait_for_condition(
            lambda: not _eval_js(window.web_page, "window.ISMSApp.getState().isAuthenticated"),
            timeout_ms=5000,
        )
        _eval_js(window.web_page, "document.querySelector('[data-auth-tab=\"register\"]').click(); true;")
        _eval_js(
            window.web_page,
            """
            document.getElementById('reg-name').value = 'Priya Mehta';
            document.getElementById('reg-user').value = 'priya.m';
            document.getElementById('reg-phone').value = '+91 98300 41290';
            document.getElementById('reg-email').value = 'priya@example.com';
            document.getElementById('reg-addr').value = '42 Park Street, Kolkata';
            document.getElementById('reg-pass').value = 'CustomerSecret123';
            document.getElementById('reg-pass2').value = 'CustomerSecret123';
            document.getElementById('btn-register-submit').click();
            true;
            """,
        )
        assert _wait_for_condition(
            lambda: _eval_js(window.web_page, "window.ISMSApp.getState().activeRole") == "customer",
            timeout_ms=5000,
        )
    finally:
        window.close()
        app.processEvents()
