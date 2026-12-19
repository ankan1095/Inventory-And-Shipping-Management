"""Phase 1 Foundation verification tests."""

from __future__ import annotations

import importlib.metadata
import json
import re
import sys
from pathlib import Path

import pytest
from PySide6.QtCore import QEventLoop, QTimer, QUrl
from PySide6.QtWebEngineCore import QWebEnginePage
from PySide6.QtWidgets import QApplication

from app.core.config import (
    APP_DIR,
    BACKUPS_DIR,
    BUNDLE_ROOT,
    DATA_DIR,
    WEBVIEW_DIR,
    WEBVIEW_INDEX_PATH,
    ensure_runtime_directories,
)
from app.desktop.bridge import AppBridge
from app.desktop.main_window import MainWindow, OfflineWebEnginePage


def _get_qapp() -> QApplication:
    app = QApplication.instance()
    if app is None:
        app = QApplication(sys.argv)
    return app


def _wait_for_condition(predicate, timeout_ms: int = 10000) -> bool:
    """Process Qt events until predicate() returns True or timeout expires."""
    loop = QEventLoop()
    result = {"ok": False}

    def check() -> None:
        if predicate():
            result["ok"] = True
            loop.quit()

    poll_timer = QTimer()
    poll_timer.setInterval(50)
    poll_timer.timeout.connect(check)

    timeout_timer = QTimer()
    timeout_timer.setSingleShot(True)
    timeout_timer.timeout.connect(loop.quit)

    poll_timer.start()
    timeout_timer.start(timeout_ms)
    check()
    if not result["ok"]:
        loop.exec()
    poll_timer.stop()
    timeout_timer.stop()
    return result["ok"]


def _eval_js(page: QWebEnginePage, script: str, timeout_ms: int = 5000):
    """Run JavaScript synchronously inside the test event loop and return its result."""
    loop = QEventLoop()
    holder = {"done": False, "value": None}

    def callback(val) -> None:
        holder["value"] = val
        holder["done"] = True
        loop.quit()

    page.runJavaScript(script, callback)
    timer = QTimer()
    timer.setSingleShot(True)
    timer.timeout.connect(loop.quit)
    timer.start(timeout_ms)
    if not holder["done"]:
        loop.exec()
    timer.stop()
    return holder["value"]


def test_required_project_structure_and_docs_exist() -> None:
    expected_dirs = [
        APP_DIR / "core",
        APP_DIR / "database",
        APP_DIR / "models",
        APP_DIR / "repositories",
        APP_DIR / "services",
        APP_DIR / "controllers",
        APP_DIR / "desktop",
        APP_DIR / "webview",
        APP_DIR / "webview" / "assets" / "css",
        APP_DIR / "webview" / "assets" / "js",
        APP_DIR / "webview" / "assets" / "icons",
        APP_DIR / "webview" / "assets" / "images",
        APP_DIR / "webview" / "pages",
        APP_DIR / "utils",
        BUNDLE_ROOT / "tests",
    ]
    for path in expected_dirs:
        assert path.is_dir(), f"Missing directory: {path}"

    assert WEBVIEW_INDEX_PATH.is_file()
    ensure_runtime_directories()
    assert DATA_DIR.is_dir()
    assert BACKUPS_DIR.is_dir()


def test_required_packages_import_cleanly() -> None:
    import PySide6
    import PySide6.QtWebChannel
    import PySide6.QtWebEngineWidgets
    import argon2
    import reportlab

    assert PySide6.__version__
    assert importlib.metadata.version("argon2-cffi")
    assert argon2.PasswordHasher() is not None
    assert reportlab.Version


def test_webview_assets_are_strictly_offline() -> None:
    url_pattern = re.compile(r"https?://", re.IGNORECASE)
    asset_files = [
        p
        for p in WEBVIEW_DIR.rglob("*")
        if p.is_file() and p.suffix.lower() in {".html", ".css", ".js"}
    ]
    assert asset_files, "Expected local WebView HTML/CSS/JS files"
    for asset in asset_files:
        content = asset.read_text(encoding="utf-8")
        assert not url_pattern.search(content), f"External URL found in {asset}"


def test_bridge_returns_structured_responses() -> None:
    bridge = AppBridge()
    ping_data = json.loads(bridge.ping())
    assert ping_data["success"] is True
    assert ping_data["error"] is None
    assert ping_data["data"]["status"] == "connected"
    assert ping_data["data"]["offline_only"] is True

    info_data = json.loads(bridge.get_app_info())
    assert info_data["success"] is True
    assert info_data["data"]["offline_mode"] is True


def test_offline_page_blocks_remote_urls() -> None:
    _get_qapp()
    page = OfflineWebEnginePage()
    nav_type = QWebEnginePage.NavigationType.NavigationTypeLinkClicked

    assert page.acceptNavigationRequest(QUrl.fromLocalFile(str(WEBVIEW_INDEX_PATH)), nav_type, True)
    assert page.acceptNavigationRequest(QUrl("qrc:///qtwebchannel/qwebchannel.js"), nav_type, False)
    assert not page.acceptNavigationRequest(QUrl("https://example.com"), nav_type, True)
    assert not page.acceptNavigationRequest(QUrl("http://localhost:8000"), nav_type, True)
    page.deleteLater()


def test_desktop_window_launches_and_renders_webview_bridge() -> None:
    app = _get_qapp()
    window = MainWindow()
    window.show()

    try:
        assert _wait_for_condition(lambda: window.is_loaded, timeout_ms=10000), (
            "WebView did not finish loading local HTML"
        )
        assert _wait_for_condition(
            lambda: bool(
                _eval_js(
                    window.web_page,
                    "Boolean(window.__ismsBridgeReady) && "
                    "document.getElementById('bridge-badge-text')?.textContent === 'Python Bridge Connected'",
                )
            ),
            timeout_ms=10000,
        ), "WebView did not connect to AppBridge and update UI status"

        rendered_raw = _eval_js(
            window.web_page,
            """JSON.stringify({
                title: document.getElementById('app-title')?.textContent?.trim(),
                python: document.getElementById('python-version')?.textContent?.trim(),
                qt: document.getElementById('qt-version')?.textContent?.trim(),
                offline: document.getElementById('offline-status')?.textContent?.trim(),
                arch: document.getElementById('architecture-value')?.textContent?.trim(),
            })""",
        )
        assert isinstance(rendered_raw, str), f"Expected JSON string, got {rendered_raw!r}"
        rendered = json.loads(rendered_raw)

        assert rendered["title"] == "Inventory & Shipping Management System"
        assert rendered["python"].startswith("Python ")
        assert rendered["qt"].startswith("Qt ")
        assert rendered["offline"] == "Offline Local Only"
        assert "PySide6" in rendered["arch"]

        # Verify interactive recheck button actually invokes the bridge again
        _eval_js(window.web_page, "document.getElementById('recheck-btn').click(); true;")
        assert _wait_for_condition(
            lambda: _eval_js(
                window.web_page,
                "document.getElementById('bridge-badge-text')?.textContent === 'Python Bridge Connected' && "
                "!document.getElementById('recheck-btn')?.disabled",
            ),
            timeout_ms=5000,
        )
    finally:
        window.close()
        app.processEvents()
