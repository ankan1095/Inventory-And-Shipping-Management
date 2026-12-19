"""Application configuration, path resolution, and logging setup."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

APP_NAME = "Inventory and Shipping Management System"
APP_SHORT_NAME = "ISMS Desktop"
APP_VERSION = "1.0.0"

DEFAULT_WINDOW_WIDTH = 1280
DEFAULT_WINDOW_HEIGHT = 800
MIN_WINDOW_WIDTH = 1040
MIN_WINDOW_HEIGHT = 680


def get_bundle_root() -> Path:
    """Return the root directory for bundled read-only application assets."""
    if getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS"):
        return Path(sys._MEIPASS)
    return Path(__file__).resolve().parents[2]


def get_runtime_root() -> Path:
    """Return the persistent writable root outside any temporary PyInstaller bundle."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


BUNDLE_ROOT = get_bundle_root()
RUNTIME_ROOT = get_runtime_root()

APP_DIR = BUNDLE_ROOT / "app"
WEBVIEW_DIR = APP_DIR / "webview"
WEBVIEW_INDEX_PATH = WEBVIEW_DIR / "index.html"

DATA_DIR = RUNTIME_ROOT / "data"
BACKUPS_DIR = RUNTIME_ROOT / "backups"
LOGS_DIR = DATA_DIR / "logs"
REPORTS_DIR = DATA_DIR / "reports"
DB_PATH = DATA_DIR / "inventory_shipping.db"
UI_PREFERENCES_PATH = DATA_DIR / "ui_preferences.json"


def ensure_runtime_directories() -> None:
    """Ensure writable runtime directories exist outside temporary build folders."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    BACKUPS_DIR.mkdir(parents=True, exist_ok=True)
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    REPORTS_DIR.mkdir(parents=True, exist_ok=True)


def configure_logging(level: int = logging.INFO) -> logging.Logger:
    """Configure file and console logging for the desktop application."""
    ensure_runtime_directories()
    log_file = LOGS_DIR / "app.log"

    root_logger = logging.getLogger("isms")
    if not root_logger.handlers:
        root_logger.setLevel(level)
        formatter = logging.Formatter(
            "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
        )

        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setFormatter(formatter)
        root_logger.addHandler(file_handler)

        stream_handler = logging.StreamHandler(sys.stdout)
        stream_handler.setFormatter(formatter)
        root_logger.addHandler(stream_handler)

    return root_logger
