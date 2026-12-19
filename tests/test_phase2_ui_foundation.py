"""Phase 2 UI Foundation verification tests."""

from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtWidgets import QApplication

from app.core.preferences import load_ui_preferences, save_ui_preferences
from app.desktop.bridge import AppBridge
from app.desktop.main_window import MainWindow
from tests.test_phase1_foundation import _eval_js, _get_qapp, _wait_for_condition


def _wait_for_ui_ready(window: MainWindow) -> None:
    assert _wait_for_condition(lambda: window.is_loaded, timeout_ms=10000), "WebView did not load"
    assert _wait_for_condition(
        lambda: bool(_eval_js(window.web_page, "Boolean(window.__ismsUiReady)")),
        timeout_ms=10000,
    ), "UI preferences and bridge did not finish initializing"


def test_preferences_storage_and_bridge_validation(tmp_path: Path) -> None:
    prefs_file = tmp_path / "ui_preferences.json"

    defaults = load_ui_preferences(prefs_file)
    assert defaults == {"theme": "light", "sidebar_collapsed": False}

    bridge = AppBridge(preferences_path=prefs_file)
    res_dark = json.loads(bridge.set_theme("dark"))
    assert res_dark["success"] is True
    assert res_dark["data"]["theme"] == "dark"

    res_invalid = json.loads(bridge.set_theme("neon"))
    assert res_invalid["success"] is False
    assert "light" in res_invalid["error"].lower()

    res_sidebar = json.loads(bridge.set_sidebar_collapsed(True))
    assert res_sidebar["success"] is True
    assert res_sidebar["data"]["sidebar_collapsed"] is True

    reloaded = json.loads(bridge.get_ui_preferences())
    assert reloaded["success"] is True
    assert reloaded["data"] == {"theme": "dark", "sidebar_collapsed": True}

    save_ui_preferences({"theme": "light"}, prefs_file)
    assert load_ui_preferences(prefs_file)["theme"] == "light"


def test_theme_persists_across_window_restart(tmp_path: Path) -> None:
    app = _get_qapp()
    prefs_file = tmp_path / "restart_prefs.json"

    win1 = MainWindow(preferences_path=prefs_file)
    win1.show()
    try:
        _wait_for_ui_ready(win1)
        assert _eval_js(win1.web_page, "document.documentElement.getAttribute('data-theme')") == "light"

        _eval_js(win1.web_page, "document.getElementById('auth-theme-toggle').click(); true;")
        assert _wait_for_condition(
            lambda: (
                _eval_js(win1.web_page, "document.documentElement.getAttribute('data-theme')") == "dark"
                and load_ui_preferences(prefs_file)["theme"] == "dark"
            ),
            timeout_ms=5000,
        ), "Theme toggle did not update DOM and persist dark mode"
    finally:
        win1.close()
        app.processEvents()

    # Re-create MainWindow to verify persistence after restart
    win2 = MainWindow(preferences_path=prefs_file)
    win2.show()
    try:
        _wait_for_ui_ready(win2)
        assert _eval_js(win2.web_page, "document.documentElement.getAttribute('data-theme')") == "dark"
        assert _eval_js(win2.web_page, "window.ISMSApp.getState().theme") == "dark"
    finally:
        win2.close()
        app.processEvents()


def test_role_navigation_shells_and_customer_screens(tmp_path: Path) -> None:
    app = _get_qapp()
    prefs_file = tmp_path / "nav_prefs.json"
    window = MainWindow(preferences_path=prefs_file)
    window.show()

    try:
        _wait_for_ui_ready(window)

        # 1. Auth tabs & inline validation
        _eval_js(window.web_page, "document.querySelector('[data-auth-tab=\"register\"]').click(); true;")
        assert "Customer Self-Registration" in (_eval_js(window.web_page, "document.getElementById('auth-tab-body').textContent") or "")
        _eval_js(window.web_page, "document.querySelector('#register-form button[type=\"submit\"]').click(); true;")
        assert _eval_js(window.web_page, "document.getElementById('err-reg-name').textContent") == "Full name is required."

        _eval_js(window.web_page, "document.querySelector('[data-auth-tab=\"setup\"]').click(); true;")
        assert "First-Run Admin Setup" in (_eval_js(window.web_page, "document.getElementById('auth-tab-body').textContent") or "")

        # 2. Admin shell: all 11 modules navigable
        _eval_js(window.web_page, "window.ISMSApp.enterRolePreview('admin'); true;")
        admin_routes = json.loads(
            _eval_js(
                window.web_page,
                "JSON.stringify(Array.from(document.querySelectorAll('[data-route]')).map(el => el.getAttribute('data-route')))",
            )
        )
        assert admin_routes == [
            "dashboard",
            "products",
            "categories",
            "inventory",
            "suppliers",
            "orders",
            "shipping",
            "customers",
            "staff",
            "reports",
            "settings",
        ]
        for route in ("products", "inventory", "orders", "shipping", "staff", "reports", "settings"):
            _eval_js(window.web_page, f"window.ISMSApp.navigate('{route}'); true;")
            assert _eval_js(window.web_page, "window.ISMSApp.getState().activeRoute") == route

        # 3. Inventory Staff shell: restricted navigation & blocked admin-only navigation
        _eval_js(window.web_page, "window.ISMSApp.enterRolePreview('inventory_staff'); true;")
        inv_routes = json.loads(
            _eval_js(
                window.web_page,
                "JSON.stringify(Array.from(document.querySelectorAll('[data-route]')).map(el => el.getAttribute('data-route')))",
            )
        )
        assert inv_routes == ["dashboard", "products", "categories", "inventory", "suppliers"]
        _eval_js(window.web_page, "window.ISMSApp.navigate('staff'); true;")
        assert _eval_js(window.web_page, "window.ISMSApp.getState().activeRoute") == "dashboard"

        # 4. Shipping Staff shell: restricted navigation
        _eval_js(window.web_page, "window.ISMSApp.enterRolePreview('shipping_staff'); true;")
        ship_routes = json.loads(
            _eval_js(
                window.web_page,
                "JSON.stringify(Array.from(document.querySelectorAll('[data-route]')).map(el => el.getAttribute('data-route')))",
            )
        )
        assert ship_routes == ["dashboard", "orders", "shipping"]

        # 5. Customer shell: navigation, active-only catalogue, cart, and tracking timeline
        _eval_js(window.web_page, "window.ISMSApp.enterRolePreview('customer'); true;")
        cust_routes = json.loads(
            _eval_js(
                window.web_page,
                "JSON.stringify(Array.from(document.querySelectorAll('[data-route]')).map(el => el.getAttribute('data-route')))",
            )
        )
        assert cust_routes == [
            "customer_home",
            "customer_cart",
            "customer_orders",
            "customer_track",
            "customer_profile",
        ]
        catalogue_text = _eval_js(window.web_page, "document.getElementById('page-content').textContent") or ""
        assert "BOX-COR-M12" in catalogue_text
        assert "BOX-OLD-S06" not in catalogue_text  # Inactive product excluded

        _eval_js(window.web_page, "window.ISMSApp.navigate('customer_track'); true;")
        track_text = _eval_js(window.web_page, "document.getElementById('page-content').textContent") or ""
        assert "TRK-2026-88412" in track_text
        assert "Out for Delivery" in track_text

        # 6. Minimum window size responsiveness check (1040x680)
        window.resize(1040, 680)
        app.processEvents()
        overflow = _eval_js(
            window.web_page,
            "document.documentElement.scrollWidth > window.innerWidth",
        )
        assert overflow is False
    finally:
        window.close()
        app.processEvents()
