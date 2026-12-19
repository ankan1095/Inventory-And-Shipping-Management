"""PySide6 desktop main window hosting the offline Qt WebEngine view."""

from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import QUrl, Signal
from PySide6.QtGui import QCloseEvent, QColor
from PySide6.QtWebChannel import QWebChannel
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineSettings
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QMainWindow

from app.core.config import (
    APP_NAME,
    DEFAULT_WINDOW_HEIGHT,
    DEFAULT_WINDOW_WIDTH,
    MIN_WINDOW_HEIGHT,
    MIN_WINDOW_WIDTH,
    WEBVIEW_INDEX_PATH,
)
from app.core.preferences import load_ui_preferences
from app.desktop.bridge import AppBridge

logger = logging.getLogger("isms.desktop")


class OfflineWebEnginePage(QWebEnginePage):
    """Custom WebEngine page that restricts navigation to local file URLs."""

    def acceptNavigationRequest(
        self,
        url: QUrl,
        nav_type: QWebEnginePage.NavigationType,
        is_main_frame: bool,
    ) -> bool:
        scheme = url.scheme().lower()
        if scheme in {"file", "qrc", "about"}:
            return True
        logger.warning("Blocked non-local navigation attempt: %s", url.toString())
        return False

    def javaScriptConsoleMessage(
        self,
        level: QWebEnginePage.JavaScriptConsoleMessageLevel,
        message: str,
        line_number: int,
        source_id: str,
    ) -> None:
        logger.debug("WebView JS [%s:%d]: %s", source_id, line_number, message)


class MainWindow(QMainWindow):
    """Primary desktop shell window for Inventory and Shipping Management."""

    page_ready = Signal(bool)

    def __init__(
        self,
        index_path: Path | None = None,
        preferences_path: Path | None = None,
        db_path: Path | None = None,
        backups_dir: Path | None = None,
    ) -> None:
        super().__init__()
        self._index_path = (index_path or WEBVIEW_INDEX_PATH).resolve()
        self._preferences_path = preferences_path
        self._db_path = db_path
        self._backups_dir = backups_dir
        self._is_loaded = False

        self.setWindowTitle(APP_NAME)
        self.setMinimumSize(MIN_WINDOW_WIDTH, MIN_WINDOW_HEIGHT)
        self.resize(DEFAULT_WINDOW_WIDTH, DEFAULT_WINDOW_HEIGHT)

        self.web_view = QWebEngineView(self)
        self.web_page = OfflineWebEnginePage(self.web_view)
        self._apply_initial_page_background()
        self.web_view.setPage(self.web_page)
        self._configure_webview_settings()

        self.bridge = AppBridge(
            self,
            preferences_path=self._preferences_path,
            db_path=self._db_path,
            backups_dir=self._backups_dir,
        )
        self.channel = QWebChannel(self.web_page)
        self.channel.registerObject("appBridge", self.bridge)
        self.web_page.setWebChannel(self.channel)

        self.web_view.loadFinished.connect(self._on_load_finished)
        self.setCentralWidget(self.web_view)

        self._load_local_ui()

    def _apply_initial_page_background(self) -> None:
        prefs = load_ui_preferences(self._preferences_path)
        bg = QColor("#0b1120") if prefs.get("theme") == "dark" else QColor("#eef3f9")
        self.web_page.setBackgroundColor(bg)

    def _configure_webview_settings(self) -> None:
        settings = self.web_view.settings()
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessFileUrls, True)
        settings.setAttribute(QWebEngineSettings.WebAttribute.LocalContentCanAccessRemoteUrls, False)
        settings.setAttribute(QWebEngineSettings.WebAttribute.JavascriptEnabled, True)

    def _load_local_ui(self) -> None:
        if not self._index_path.is_file():
            raise FileNotFoundError(f"WebView entry file not found: {self._index_path}")
        local_url = QUrl.fromLocalFile(str(self._index_path))
        logger.info("Loading local WebView UI from %s", local_url.toString())
        self.web_view.load(local_url)

    def _on_load_finished(self, ok: bool) -> None:
        self._is_loaded = ok
        if ok:
            logger.info("Local WebView UI loaded successfully")
        else:
            logger.error("Failed to load local WebView UI")
        self.page_ready.emit(ok)

    @property
    def is_loaded(self) -> bool:
        return self._is_loaded

    def closeEvent(self, event: QCloseEvent) -> None:
        """Perform clean shutdown of WebEngine resources on window close."""
        logger.info("Shutting down desktop main window")
        self.web_page.setWebChannel(None)
        super().closeEvent(event)
