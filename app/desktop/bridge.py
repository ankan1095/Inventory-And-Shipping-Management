"""Controlled Python-to-WebView bridge exposed via QWebChannel."""

from __future__ import annotations

import json
import logging
import platform
from pathlib import Path
from typing import Any

from PySide6.QtCore import QObject, QSysInfo, Slot, qVersion
from PySide6.QtWidgets import QFileDialog, QWidget

from app.controllers.auth_controller import AuthController
from app.controllers.inventory_controller import InventoryController
from app.controllers.order_controller import OrderController
from app.controllers.report_controller import ReportController
from app.controllers.shipping_controller import ShippingController
from app.core.config import APP_NAME, APP_VERSION, BACKUPS_DIR, REPORTS_DIR, ensure_runtime_directories
from app.core.preferences import load_ui_preferences, save_ui_preferences
from app.database.connection import DatabaseManager
from app.database.migrations import apply_migrations
from app.database.seed import seed_initial_data
from app.services.auth_service import AuthService
from app.services.backup_service import BackupService
from app.services.inventory_service import InventoryService
from app.services.order_service import OrderService
from app.services.pdf_export_service import PdfExportService
from app.services.report_service import ReportService
from app.services.shipping_service import ShippingService

logger = logging.getLogger("isms.bridge")


def build_response(
    success: bool,
    data: Any = None,
    error: str | None = None,
) -> str:
    """Serialize a structured bridge response as JSON."""
    return json.dumps(
        {
            "success": success,
            "data": data,
            "error": error,
        }
    )


class AppBridge(QObject):
    """Controlled Python bridge for desktop runtime, preferences, database, and auth."""

    def __init__(
        self,
        parent: QObject | None = None,
        preferences_path: Path | None = None,
        db_path: Path | None = None,
        backups_dir: Path | None = None,
    ) -> None:
        super().__init__(parent)
        self._preferences_path = preferences_path
        self._db = DatabaseManager(db_path=db_path)
        apply_migrations(self._db)
        seed_initial_data(self._db)

        self.auth_service = AuthService(self._db)
        self.auth_controller = AuthController(self.auth_service)
        self.inventory_service = InventoryService(self._db, self.auth_service)
        self.inventory_controller = InventoryController(self.inventory_service)
        self.order_service = OrderService(self._db, self.auth_service)
        self.order_controller = OrderController(self.order_service)
        self.shipping_service = ShippingService(self._db, self.auth_service)
        self.shipping_controller = ShippingController(self.shipping_service)
        self.report_service = ReportService(self._db, self.auth_service)
        self.pdf_service = PdfExportService(self.auth_service, self.report_service)
        self.backup_service = BackupService(
            self._db, self.auth_service, backups_dir=backups_dir
        )
        self.report_controller = ReportController(
            self.report_service, self.pdf_service, self.backup_service
        )

    @staticmethod
    def _parse_json_arg(raw_json: str, expected_type: type) -> Any:
        try:
            parsed = json.loads(raw_json)
        except (TypeError, ValueError):
            raise ValueError("Invalid JSON request payload.")
        if not isinstance(parsed, expected_type):
            raise ValueError("Unexpected request payload shape.")
        return parsed

    @Slot(result=str)
    def ping(self) -> str:
        """Return runtime status so the WebView can verify Python bridge health."""
        try:
            payload = {
                "status": "connected",
                "app_name": APP_NAME,
                "version": APP_VERSION,
                "python_version": platform.python_version(),
                "qt_version": qVersion(),
                "os": QSysInfo.prettyProductName(),
                "offline_only": True,
                "phase": "Phase 7 - Complete Desktop Release",
            }
            return build_response(True, data=payload)
        except Exception:
            logger.exception("Bridge ping failed")
            return build_response(False, error="Internal application status error.")

    @Slot(result=str)
    def get_app_info(self) -> str:
        """Return safe non-sensitive application metadata for the UI."""
        try:
            payload = {
                "app_name": APP_NAME,
                "version": APP_VERSION,
                "architecture": "PySide6 + Qt WebEngine + SQLite (Local Desktop)",
                "offline_mode": True,
            }
            return build_response(True, data=payload)
        except Exception:
            logger.exception("Failed to read application info")
            return build_response(False, error="Unable to load application info.")

    @Slot(result=str)
    def get_ui_preferences(self) -> str:
        """Return persisted Light/Dark theme and layout preferences."""
        try:
            prefs = load_ui_preferences(self._preferences_path)
            return build_response(True, data=prefs)
        except Exception:
            logger.exception("Failed to load UI preferences")
            return build_response(False, error="Unable to load UI preferences.")

    @Slot(str, result=str)
    def set_theme(self, theme: str) -> str:
        """Validate and persist the user's selected theme ('light' or 'dark')."""
        try:
            normalized = (theme or "").strip().lower()
            updated = save_ui_preferences({"theme": normalized}, self._preferences_path)
            return build_response(True, data=updated)
        except ValueError as exc:
            return build_response(False, error=str(exc))
        except Exception:
            logger.exception("Failed to save theme preference")
            return build_response(False, error="Unable to save theme preference.")

    @Slot(bool, result=str)
    def set_sidebar_collapsed(self, collapsed: bool) -> str:
        """Validate and persist sidebar collapsed preference."""
        try:
            updated = save_ui_preferences(
                {"sidebar_collapsed": bool(collapsed)},
                self._preferences_path,
            )
            return build_response(True, data=updated)
        except ValueError as exc:
            return build_response(False, error=str(exc))
        except Exception:
            logger.exception("Failed to save sidebar preference")
            return build_response(False, error="Unable to save sidebar preference.")

    # --- Phase 3: Authentication, First-Run Setup, Registration, and RBAC ---

    @Slot(result=str)
    def get_auth_state(self) -> str:
        return json.dumps(self.auth_controller.get_auth_state())

    @Slot(str, result=str)
    def setup_initial_admin(self, payload_json: str) -> str:
        try:
            payload = self._parse_json_arg(payload_json, dict)
            return json.dumps(self.auth_controller.setup_initial_admin(payload))
        except ValueError as exc:
            return build_response(False, error=str(exc))

    @Slot(str, result=str)
    def register_customer(self, payload_json: str) -> str:
        try:
            payload = self._parse_json_arg(payload_json, dict)
            return json.dumps(self.auth_controller.register_customer(payload))
        except ValueError as exc:
            return build_response(False, error=str(exc))

    @Slot(str, str, result=str)
    def login(self, username: str, password: str) -> str:
        return json.dumps(self.auth_controller.login(username, password))

    @Slot(result=str)
    def logout(self) -> str:
        return json.dumps(self.auth_controller.logout())

    @Slot(result=str)
    def list_staff_management_data(self) -> str:
        return json.dumps(self.auth_controller.list_staff_management_data())

    @Slot(str, result=str)
    def create_staff_user(self, payload_json: str) -> str:
        try:
            payload = self._parse_json_arg(payload_json, dict)
            return json.dumps(self.auth_controller.create_staff_user(payload))
        except ValueError as exc:
            return build_response(False, error=str(exc))

    @Slot(int, bool, result=str)
    def set_user_active(self, user_id: int, is_active: bool) -> str:
        return json.dumps(self.auth_controller.set_user_active(user_id, is_active))

    @Slot(int, str, result=str)
    def update_role_permissions(self, role_id: int, permission_keys_json: str) -> str:
        try:
            keys = self._parse_json_arg(permission_keys_json, list)
            return json.dumps(self.auth_controller.update_role_permissions(role_id, keys))
        except ValueError as exc:
            return build_response(False, error=str(exc))

    @Slot(result=str)
    def list_customers(self) -> str:
        return json.dumps(self.auth_controller.list_customers())

    # --- Phase 4: Inventory Management ---

    @Slot(bool, str, result=str)
    def list_categories(self, include_inactive: bool = True, search: str = "") -> str:
        return json.dumps(
            self.inventory_controller.list_categories(include_inactive, search)
        )

    @Slot(str, result=str)
    def save_category(self, payload_json: str) -> str:
        try:
            payload = self._parse_json_arg(payload_json, dict)
            return json.dumps(self.inventory_controller.save_category(payload))
        except ValueError as exc:
            return build_response(False, error=str(exc))

    @Slot(int, bool, result=str)
    def set_category_active(self, category_id: int, is_active: bool) -> str:
        return json.dumps(
            self.inventory_controller.set_category_active(category_id, is_active)
        )

    @Slot(bool, str, result=str)
    def list_suppliers(self, include_inactive: bool = True, search: str = "") -> str:
        return json.dumps(
            self.inventory_controller.list_suppliers(include_inactive, search)
        )

    @Slot(str, result=str)
    def save_supplier(self, payload_json: str) -> str:
        try:
            payload = self._parse_json_arg(payload_json, dict)
            return json.dumps(self.inventory_controller.save_supplier(payload))
        except ValueError as exc:
            return build_response(False, error=str(exc))

    @Slot(int, bool, result=str)
    def set_supplier_active(self, supplier_id: int, is_active: bool) -> str:
        return json.dumps(
            self.inventory_controller.set_supplier_active(supplier_id, is_active)
        )

    @Slot(str, result=str)
    def list_products(self, filters_json: str = "{}") -> str:
        try:
            filters = self._parse_json_arg(filters_json or "{}", dict)
            return json.dumps(self.inventory_controller.list_products(filters))
        except ValueError as exc:
            return build_response(False, error=str(exc))

    @Slot(str, result=str)
    def save_product(self, payload_json: str) -> str:
        try:
            payload = self._parse_json_arg(payload_json, dict)
            return json.dumps(self.inventory_controller.save_product(payload))
        except ValueError as exc:
            return build_response(False, error=str(exc))

    @Slot(int, bool, result=str)
    def set_product_active(self, product_id: int, is_active: bool) -> str:
        return json.dumps(
            self.inventory_controller.set_product_active(product_id, is_active)
        )

    @Slot(str, result=str)
    def record_stock_movement(self, payload_json: str) -> str:
        try:
            payload = self._parse_json_arg(payload_json, dict)
            return json.dumps(self.inventory_controller.record_stock_movement(payload))
        except ValueError as exc:
            return build_response(False, error=str(exc))

    @Slot(str, result=str)
    def list_stock_movements(self, filters_json: str = "{}") -> str:
        try:
            filters = self._parse_json_arg(filters_json or "{}", dict)
            return json.dumps(self.inventory_controller.list_stock_movements(filters))
        except ValueError as exc:
            return build_response(False, error=str(exc))

    @Slot(result=str)
    def get_inventory_summary(self) -> str:
        return json.dumps(self.inventory_controller.get_inventory_summary())

    # --- Phase 5: Customer Orders, Cart, and Order Approval ---

    @Slot(str, result=str)
    def list_catalogue(self, filters_json: str = "{}") -> str:
        try:
            filters = self._parse_json_arg(filters_json or "{}", dict)
            return json.dumps(self.order_controller.list_catalogue(filters))
        except ValueError as exc:
            return build_response(False, error=str(exc))

    @Slot(result=str)
    def get_cart(self) -> str:
        return json.dumps(self.order_controller.get_cart())

    @Slot(int, int, result=str)
    def add_to_cart(self, product_id: int, quantity: int = 1) -> str:
        return json.dumps(self.order_controller.add_to_cart(product_id, quantity))

    @Slot(int, int, result=str)
    def update_cart_item(self, product_id: int, quantity: int) -> str:
        return json.dumps(self.order_controller.update_cart_item(product_id, quantity))

    @Slot(int, result=str)
    def remove_from_cart(self, product_id: int) -> str:
        return json.dumps(self.order_controller.remove_from_cart(product_id))

    @Slot(str, result=str)
    def place_order(self, address_json: str) -> str:
        try:
            payload = self._parse_json_arg(address_json, dict)
            return json.dumps(self.order_controller.place_order(payload))
        except ValueError as exc:
            return build_response(False, error=str(exc))

    @Slot(result=str)
    def list_my_orders(self) -> str:
        return json.dumps(self.order_controller.list_my_orders())

    @Slot(int, result=str)
    def get_my_order_details(self, order_id: int) -> str:
        return json.dumps(self.order_controller.get_my_order_details(order_id))

    @Slot(int, result=str)
    def cancel_my_order(self, order_id: int) -> str:
        return json.dumps(self.order_controller.cancel_my_order(order_id))

    @Slot(str, result=str)
    def list_orders(self, filters_json: str = "{}") -> str:
        try:
            filters = self._parse_json_arg(filters_json or "{}", dict)
            return json.dumps(self.order_controller.list_orders(filters))
        except ValueError as exc:
            return build_response(False, error=str(exc))

    @Slot(int, result=str)
    def get_order_details(self, order_id: int) -> str:
        return json.dumps(self.order_controller.get_order_details(order_id))

    @Slot(int, str, str, result=str)
    def review_order(self, order_id: int, decision: str, reason: str = "") -> str:
        return json.dumps(self.order_controller.review_order(order_id, decision, reason))

    @Slot(result=str)
    def get_order_summary(self) -> str:
        return json.dumps(self.order_controller.get_order_summary())

    @Slot(result=str)
    def get_shipping_charge_setting(self) -> str:
        try:
            return build_response(True, data=self.order_service.get_shipping_charge_setting())
        except Exception as exc:
            return build_response(False, error=str(exc))

    @Slot(float, result=str)
    def update_shipping_charge_setting(self, amount: float) -> str:
        try:
            saved = self.order_service.update_shipping_charge_setting(amount)
            return build_response(True, data=saved)
        except Exception as exc:
            return build_response(False, error=str(exc))

    # --- Phase 6: Shipping Management & Customer Tracking ---

    @Slot(str, result=str)
    def list_shipments(self, filters_json: str = "{}") -> str:
        try:
            filters = self._parse_json_arg(filters_json or "{}", dict)
            return json.dumps(self.shipping_controller.list_shipments(filters))
        except ValueError as exc:
            return build_response(False, error=str(exc))

    @Slot(int, result=str)
    def get_shipment_details(self, shipment_id: int) -> str:
        return json.dumps(self.shipping_controller.get_shipment_details(shipment_id))

    @Slot(int, str, str, result=str)
    def update_shipment_status(self, shipment_id: int, status: str, note: str) -> str:
        return json.dumps(
            self.shipping_controller.update_shipment_status(shipment_id, status, note)
        )

    @Slot(result=str)
    def get_shipping_summary(self) -> str:
        return json.dumps(self.shipping_controller.get_shipping_summary())

    @Slot(str, result=str)
    def list_my_shipments(self, search: str = "") -> str:
        return json.dumps(self.shipping_controller.list_my_shipments(search))

    @Slot(int, result=str)
    def get_my_shipment_details(self, shipment_id: int) -> str:
        return json.dumps(
            self.shipping_controller.get_my_shipment_details(shipment_id)
        )

    # --- Phase 7: Reports, PDF Export, Audit Logs, Backup & Restore ---

    @Slot(str, result=str)
    def get_inventory_report(self, filters_json: str = "{}") -> str:
        try:
            filters = self._parse_json_arg(filters_json or "{}", dict)
            return json.dumps(self.report_controller.get_inventory_report(filters))
        except ValueError as exc:
            return build_response(False, error=str(exc))

    @Slot(str, result=str)
    def get_orders_report(self, filters_json: str = "{}") -> str:
        try:
            filters = self._parse_json_arg(filters_json or "{}", dict)
            return json.dumps(self.report_controller.get_orders_report(filters))
        except ValueError as exc:
            return build_response(False, error=str(exc))

    @Slot(str, result=str)
    def get_shipping_report(self, filters_json: str = "{}") -> str:
        try:
            filters = self._parse_json_arg(filters_json or "{}", dict)
            return json.dumps(self.report_controller.get_shipping_report(filters))
        except ValueError as exc:
            return build_response(False, error=str(exc))

    @Slot(str, str, bool, result=str)
    def export_report_pdf(
        self, report_type: str, filters_json: str = "{}", use_save_dialog: bool = False
    ) -> str:
        try:
            filters = self._parse_json_arg(filters_json or "{}", dict)
            chosen_path: Path | None = None
            if use_save_dialog:
                ensure_runtime_directories()
                parent_widget = self.parent() if isinstance(self.parent(), QWidget) else None
                default_name = str(REPORTS_DIR / f"isms_{report_type}_report.pdf")
                selected, _ = QFileDialog.getSaveFileName(
                    parent_widget,
                    "Save Report as PDF",
                    default_name,
                    "PDF Files (*.pdf)",
                )
                if not selected:
                    return build_response(False, data={"cancelled": True}, error="Export cancelled.")
                chosen_path = Path(selected)
            return json.dumps(
                self.report_controller.export_report_pdf(
                    report_type=report_type,
                    filters=filters,
                    output_path=chosen_path,
                )
            )
        except ValueError as exc:
            return build_response(False, error=str(exc))

    @Slot(str, result=str)
    def list_audit_logs(self, filters_json: str = "{}") -> str:
        try:
            filters = self._parse_json_arg(filters_json or "{}", dict)
            return json.dumps(self.report_controller.list_audit_logs(filters))
        except ValueError as exc:
            return build_response(False, error=str(exc))

    @Slot(result=str)
    def create_backup(self) -> str:
        return json.dumps(self.report_controller.create_backup())

    @Slot(result=str)
    def list_backups(self) -> str:
        return json.dumps(self.report_controller.list_backups())

    @Slot(str, result=str)
    def restore_backup(self, backup_path: str) -> str:
        return json.dumps(self.report_controller.restore_backup(backup_path))

    @Slot(result=str)
    def restore_backup_dialog(self) -> str:
        ensure_runtime_directories()
        parent_widget = self.parent() if isinstance(self.parent(), QWidget) else None
        selected, _ = QFileDialog.getOpenFileName(
            parent_widget,
            "Select SQLite Backup File",
            str(BACKUPS_DIR),
            "SQLite Database (*.db)",
        )
        if not selected:
            return build_response(False, data={"cancelled": True}, error="Restore cancelled.")
        return json.dumps(self.report_controller.restore_backup(selected))
