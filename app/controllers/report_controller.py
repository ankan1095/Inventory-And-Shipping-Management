"""Controller layer mediating bridge calls for Reports, PDF Export, Audit Logs, and Backups."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from app.core.validators import ValidationError
from app.services.auth_service import AuthenticationError, AuthorizationError, ConflictError
from app.services.backup_service import BackupError, BackupService
from app.services.pdf_export_service import PdfExportService
from app.services.report_service import ReportService

logger = logging.getLogger("isms.controllers.report")


def _ok(data: Any = None) -> dict[str, Any]:
    return {"success": True, "data": data, "error": None}


def _err(message: str, data: Any = None) -> dict[str, Any]:
    return {"success": False, "data": data, "error": message}


_HANDLED_ERRORS = (
    ValidationError,
    ConflictError,
    AuthenticationError,
    AuthorizationError,
    BackupError,
)


class ReportController:
    """Routes report, PDF export, audit log, and backup/restore requests."""

    def __init__(
        self,
        report_service: ReportService,
        pdf_service: PdfExportService,
        backup_service: BackupService,
    ) -> None:
        self._reports = report_service
        self._pdf = pdf_service
        self._backup = backup_service

    def get_inventory_report(self, filters: dict[str, Any] | None = None) -> dict[str, Any]:
        filters = filters or {}
        if not isinstance(filters, dict):
            return _err("Invalid inventory report filters.")
        try:
            cat_raw = filters.get("category_id")
            cat_id = int(cat_raw) if cat_raw not in (None, "", "all") else None
            return _ok(
                self._reports.get_inventory_report(
                    category_id=cat_id,
                    stock_status=str(filters.get("stock_status", "all")),
                    active_filter=str(filters.get("active_filter", "all")),
                )
            )
        except _HANDLED_ERRORS as exc:
            return _err(str(exc))
        except (TypeError, ValueError):
            return _err("Invalid category filter.")
        except Exception:
            logger.exception("Failed to generate inventory report")
            return _err("Unable to generate inventory report.")

    def get_orders_report(self, filters: dict[str, Any] | None = None) -> dict[str, Any]:
        filters = filters or {}
        if not isinstance(filters, dict):
            return _err("Invalid order report filters.")
        try:
            return _ok(
                self._reports.get_orders_report(
                    date_from=str(filters.get("date_from", "")),
                    date_to=str(filters.get("date_to", "")),
                    status_filter=str(filters.get("status_filter", "all")),
                )
            )
        except _HANDLED_ERRORS as exc:
            return _err(str(exc))
        except Exception:
            logger.exception("Failed to generate orders report")
            return _err("Unable to generate orders report.")

    def get_shipping_report(self, filters: dict[str, Any] | None = None) -> dict[str, Any]:
        filters = filters or {}
        if not isinstance(filters, dict):
            return _err("Invalid shipping report filters.")
        try:
            return _ok(
                self._reports.get_shipping_report(
                    date_from=str(filters.get("date_from", "")),
                    date_to=str(filters.get("date_to", "")),
                    status_filter=str(filters.get("status_filter", "all")),
                )
            )
        except _HANDLED_ERRORS as exc:
            return _err(str(exc))
        except Exception:
            logger.exception("Failed to generate shipping report")
            return _err("Unable to generate shipping report.")

    def export_report_pdf(
        self,
        *,
        report_type: str,
        filters: dict[str, Any] | None = None,
        output_path: Path | None = None,
    ) -> dict[str, Any]:
        try:
            return _ok(
                self._pdf.export_report_pdf(
                    report_type=report_type,
                    filters=filters,
                    output_path=output_path,
                )
            )
        except _HANDLED_ERRORS as exc:
            return _err(str(exc))
        except Exception:
            logger.exception("Failed to export PDF report")
            return _err("Unable to export PDF report.")

    def list_audit_logs(self, filters: dict[str, Any] | None = None) -> dict[str, Any]:
        filters = filters or {}
        if not isinstance(filters, dict):
            return _err("Invalid audit log filters.")
        try:
            return _ok(
                self._reports.list_audit_logs(
                    action=str(filters.get("action", "all")),
                    actor=str(filters.get("actor", "")),
                    date_from=str(filters.get("date_from", "")),
                    date_to=str(filters.get("date_to", "")),
                    limit=int(filters.get("limit", 300)),
                )
            )
        except _HANDLED_ERRORS as exc:
            return _err(str(exc))
        except (TypeError, ValueError):
            return _err("Invalid audit log filter.")
        except Exception:
            logger.exception("Failed to list audit logs")
            return _err("Unable to load audit logs.")

    def create_backup(self) -> dict[str, Any]:
        try:
            return _ok(self._backup.create_backup())
        except _HANDLED_ERRORS as exc:
            return _err(str(exc))
        except Exception:
            logger.exception("Failed to create database backup")
            return _err("Unable to create database backup.")

    def list_backups(self) -> dict[str, Any]:
        try:
            return _ok(self._backup.list_backups())
        except _HANDLED_ERRORS as exc:
            return _err(str(exc))
        except Exception:
            logger.exception("Failed to list backups")
            return _err("Unable to list backups.")

    def restore_backup(self, backup_path: str) -> dict[str, Any]:
        try:
            if not isinstance(backup_path, str) or not backup_path.strip():
                return _err("Backup file path is required.")
            return _ok(self._backup.restore_from_backup(backup_path.strip()))
        except _HANDLED_ERRORS as exc:
            return _err(str(exc))
        except Exception:
            logger.exception("Failed to restore database backup")
            return _err("Unable to restore database backup.")
