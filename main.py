"""Application entry point for the Inventory and Shipping Management System."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from app.core.config import APP_NAME, configure_logging, ensure_runtime_directories
from app.desktop.main_window import MainWindow


def main() -> int:
    """Initialize runtime directories, logging, and launch the desktop shell."""
    ensure_runtime_directories()
    logger = configure_logging()
    logger.info("Starting %s", APP_NAME)

    app = QApplication(sys.argv)
    app.setApplicationName(APP_NAME)
    app.setQuitOnLastWindowClosed(True)

    window = MainWindow()
    window.show()

    exit_code = app.exec()
    logger.info("Application exited with code %d", exit_code)
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
