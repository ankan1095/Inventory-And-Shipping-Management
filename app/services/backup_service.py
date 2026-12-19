"""SQLite backup, integrity verification, and safe rollback-protected restore."""

from __future__ import annotations

import logging
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from app.core.config import BACKUPS_DIR, ensure_runtime_directories
from app.core.validators import ValidationError
from app.database.connection import DatabaseManager
from app.database.migrations import MIGRATIONS, apply_migrations
from app.repositories.user_repository import UserRepository
from app.services.auth_service import AuthService

logger = logging.getLogger("isms.backup")

REQUIRED_CORE_TABLES = {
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


class BackupError(Exception):
    """Raised when backup creation, verification, or restoration fails."""


class BackupService:
    """Handles verified SQLite backups and pre-restore-protected database restoration."""

    def __init__(
        self,
        db: DatabaseManager,
        auth_service: AuthService,
        backups_dir: Path | None = None,
        user_repo: UserRepository | None = None,
    ) -> None:
        self._db = db
        self._auth = auth_service
        self._backups_dir = Path(backups_dir) if backups_dir is not None else BACKUPS_DIR
        self._user_repo = user_repo or UserRepository()

    def _ensure_backups_dir(self) -> Path:
        if self._backups_dir == BACKUPS_DIR:
            ensure_runtime_directories()
        self._backups_dir.mkdir(parents=True, exist_ok=True)
        return self._backups_dir

    @staticmethod
    def verify_database_file(candidate_path: Path) -> dict[str, Any]:
        """Verify SQLite integrity, foreign keys, core tables, and schema version."""
        path = Path(candidate_path)
        if not path.is_file() or path.stat().st_size == 0:
            raise ValidationError("Selected backup file does not exist or is empty.")

        max_supported_version = MIGRATIONS[-1].version
        conn: sqlite3.Connection | None = None
        try:
            conn = sqlite3.connect(str(path), timeout=10.0)
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON;")

            integrity = conn.execute("PRAGMA integrity_check;").fetchone()
            if integrity is None or str(integrity[0]).lower() != "ok":
                raise ValidationError("Backup failed SQLite integrity check.")

            fk_violations = conn.execute("PRAGMA foreign_key_check;").fetchall()
            if fk_violations:
                raise ValidationError("Backup contains foreign-key integrity violations.")

            tables = {
                str(r["name"])
                for r in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table'"
                ).fetchall()
            }
            missing = sorted(REQUIRED_CORE_TABLES - tables)
            if missing:
                raise ValidationError(
                    f"Unsupported database: missing required table(s): {', '.join(missing[:5])}."
                )

            ver_row = conn.execute(
                "SELECT COALESCE(MAX(version), 0) AS v FROM schema_migrations"
            ).fetchone()
            schema_version = int(ver_row["v"]) if ver_row is not None else 0
            if schema_version < 1 or schema_version > max_supported_version:
                raise ValidationError(
                    f"Unsupported schema version ({schema_version}). Expected 1..{max_supported_version}."
                )

            return {
                "valid": True,
                "schema_version": schema_version,
                "size_bytes": path.stat().st_size,
            }
        except sqlite3.DatabaseError as exc:
            raise ValidationError("Selected file is not a valid SQLite database.") from exc
        finally:
            if conn is not None:
                conn.close()

    def create_backup(self, *, prefix: str = "isms_backup") -> dict[str, Any]:
        actor = self._auth.require_permission("settings.manage")
        backups_dir = self._ensure_backups_dir()
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S_%f")
        dest_path = backups_dir / f"{prefix}_{stamp}.db"

        self._db.backup_to(dest_path)
        try:
            info = self.verify_database_file(dest_path)
        except Exception as exc:
            dest_path.unlink(missing_ok=True)
            raise BackupError(f"Backup verification failed: {exc}") from exc

        with self._db.transaction() as conn:
            self._user_repo.record_audit_log(
                conn,
                user_id=actor.user_id,
                action="BACKUP_CREATED",
                entity_type="database",
                details=f"Created verified backup '{dest_path.name}' ({info['size_bytes']} bytes).",
            )

        return {
            "filename": dest_path.name,
            "file_path": str(dest_path),
            "size_bytes": info["size_bytes"],
            "schema_version": info["schema_version"],
            "created_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }

    def list_backups(self) -> list[dict[str, Any]]:
        self._auth.require_permission("settings.manage")
        backups_dir = self._ensure_backups_dir()
        files = sorted(
            (p for p in backups_dir.iterdir() if p.is_file() and p.suffix.lower() == ".db"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        results: list[dict[str, Any]] = []
        for p in files:
            stat = p.stat()
            results.append(
                {
                    "filename": p.name,
                    "file_path": str(p),
                    "size_bytes": stat.st_size,
                    "modified_at": datetime.fromtimestamp(
                        stat.st_mtime, tz=timezone.utc
                    ).strftime("%Y-%m-%dT%H:%M:%SZ"),
                }
            )
        return results

    def restore_from_backup(
        self,
        backup_path: str | Path,
        *,
        simulate_swap_error: bool = False,
    ) -> dict[str, Any]:
        """Validate backup, create automatic pre-restore backup, and safely replace live DB."""
        actor = self._auth.require_permission("settings.manage")
        source_path = Path(backup_path)

        # 1. Validate source backup BEFORE touching live DB
        validation = self.verify_database_file(source_path)

        # 2. Automatic pre-restore backup of current live DB
        pre_restore = self.create_backup(prefix="isms_pre_restore")
        pre_restore_path = Path(pre_restore["file_path"])

        # 3. Stage validated backup into temporary DB and ensure migrations are current
        staging_path = self._db.db_path.with_suffix(".restore_staging.db")
        staging_path.unlink(missing_ok=True)
        try:
            src_conn = sqlite3.connect(str(source_path), timeout=10.0)
            dst_conn = sqlite3.connect(str(staging_path), timeout=10.0)
            try:
                src_conn.backup(dst_conn)
            finally:
                dst_conn.close()
                src_conn.close()

            staged_db = DatabaseManager(db_path=staging_path)
            apply_migrations(staged_db)
            self.verify_database_file(staging_path)

            if simulate_swap_error:
                raise OSError("Simulated atomic swap failure")

            os.replace(str(staging_path), str(self._db.db_path))
        except Exception as exc:
            staging_path.unlink(missing_ok=True)
            # Ensure live DB is intact; if needed, restore from pre-restore backup
            try:
                self.verify_database_file(self._db.db_path)
            except Exception:
                if pre_restore_path.is_file():
                    os.replace(str(pre_restore_path), str(self._db.db_path))
            if isinstance(exc, ValidationError):
                raise
            raise BackupError(
                f"Restore aborted and rolled back safely: {exc}"
            ) from exc

        # 4. Reinitialize/verify live DB and record restore audit event
        with self._db.transaction() as conn:
            actor_exists = conn.execute(
                "SELECT id FROM users WHERE id = ?", (actor.user_id,)
            ).fetchone()
            self._user_repo.record_audit_log(
                conn,
                user_id=actor.user_id if actor_exists is not None else None,
                action="BACKUP_RESTORED",
                entity_type="database",
                details=f"Restored database from '{source_path.name}'. Pre-restore backup: '{pre_restore_path.name}'.",
            )

        logger.info(
            "Database restored from %s (pre-restore backup: %s)",
            source_path,
            pre_restore_path,
        )
        return {
            "restored_from": str(source_path),
            "pre_restore_backup": str(pre_restore_path),
            "schema_version": validation["schema_version"],
        }
