"""Parameterized SQLite repository for users, roles, permissions, customers, and audit logs."""

from __future__ import annotations

import sqlite3
from typing import Any

from app.core.security import utc_now_iso
from app.models.auth import CustomerProfile, UserRecord


class UserRepository:
    """Data access methods for authentication, RBAC, and user management."""

    @staticmethod
    def _row_to_user(row: sqlite3.Row) -> UserRecord:
        return UserRecord(
            id=int(row["id"]),
            username=str(row["username"]),
            password_hash=str(row["password_hash"]),
            full_name=str(row["full_name"]),
            role_id=int(row["role_id"]),
            role_name=str(row["role_name"]),
            is_active=bool(row["is_active"]),
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
        )

    def count_users_by_role(self, conn: sqlite3.Connection, role_name: str) -> int:
        row = conn.execute(
            """
            SELECT COUNT(*) AS cnt
            FROM users u
            JOIN roles r ON r.id = u.role_id
            WHERE r.role_name = ?
            """,
            (role_name,),
        ).fetchone()
        return int(row["cnt"])

    def get_role_by_name(self, conn: sqlite3.Connection, role_name: str) -> dict[str, Any] | None:
        row = conn.execute(
            "SELECT id, role_name FROM roles WHERE role_name = ?",
            (role_name,),
        ).fetchone()
        return dict(row) if row is not None else None

    def get_role_by_id(self, conn: sqlite3.Connection, role_id: int) -> dict[str, Any] | None:
        row = conn.execute(
            "SELECT id, role_name FROM roles WHERE id = ?",
            (role_id,),
        ).fetchone()
        return dict(row) if row is not None else None

    def get_user_by_username(self, conn: sqlite3.Connection, username: str) -> UserRecord | None:
        row = conn.execute(
            """
            SELECT u.*, r.role_name
            FROM users u
            JOIN roles r ON r.id = u.role_id
            WHERE u.username = ?
            """,
            (username.strip().lower(),),
        ).fetchone()
        return self._row_to_user(row) if row is not None else None

    def get_user_by_id(self, conn: sqlite3.Connection, user_id: int) -> UserRecord | None:
        row = conn.execute(
            """
            SELECT u.*, r.role_name
            FROM users u
            JOIN roles r ON r.id = u.role_id
            WHERE u.id = ?
            """,
            (user_id,),
        ).fetchone()
        return self._row_to_user(row) if row is not None else None

    def get_role_permissions(self, conn: sqlite3.Connection, role_id: int) -> frozenset[str]:
        rows = conn.execute(
            """
            SELECT p.permission_key
            FROM role_permissions rp
            JOIN permissions p ON p.id = rp.permission_id
            WHERE rp.role_id = ?
            """,
            (role_id,),
        ).fetchall()
        return frozenset(str(r["permission_key"]) for r in rows)

    def get_customer_by_user_id(
        self, conn: sqlite3.Connection, user_id: int
    ) -> CustomerProfile | None:
        row = conn.execute(
            "SELECT * FROM customers WHERE user_id = ?",
            (user_id,),
        ).fetchone()
        if row is None:
            return None
        return CustomerProfile(
            id=int(row["id"]),
            user_id=int(row["user_id"]),
            phone=str(row["phone"]),
            email=str(row["email"]),
            address=str(row["address"]),
            created_at=str(row["created_at"]),
        )

    def create_user(
        self,
        conn: sqlite3.Connection,
        *,
        username: str,
        password_hash: str,
        full_name: str,
        role_id: int,
        is_active: bool = True,
    ) -> int:
        now = utc_now_iso()
        cur = conn.execute(
            """
            INSERT INTO users (username, password_hash, full_name, role_id, is_active, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (username, password_hash, full_name, role_id, 1 if is_active else 0, now, now),
        )
        return int(cur.lastrowid)

    def create_customer_profile(
        self,
        conn: sqlite3.Connection,
        *,
        user_id: int,
        phone: str,
        email: str,
        address: str,
    ) -> int:
        now = utc_now_iso()
        cur = conn.execute(
            """
            INSERT INTO customers (user_id, phone, email, address, created_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (user_id, phone, email, address, now),
        )
        return int(cur.lastrowid)

    def update_password_hash(
        self, conn: sqlite3.Connection, user_id: int, new_hash: str
    ) -> None:
        conn.execute(
            "UPDATE users SET password_hash = ?, updated_at = ? WHERE id = ?",
            (new_hash, utc_now_iso(), user_id),
        )

    def set_user_active(
        self, conn: sqlite3.Connection, user_id: int, is_active: bool
    ) -> None:
        conn.execute(
            "UPDATE users SET is_active = ?, updated_at = ? WHERE id = ?",
            (1 if is_active else 0, utc_now_iso(), user_id),
        )

    def update_user_role(
        self, conn: sqlite3.Connection, user_id: int, role_id: int
    ) -> None:
        conn.execute(
            "UPDATE users SET role_id = ?, updated_at = ? WHERE id = ?",
            (role_id, utc_now_iso(), user_id),
        )

    def list_internal_users(self, conn: sqlite3.Connection) -> list[dict[str, Any]]:
        rows = conn.execute(
            """
            SELECT u.id, u.username, u.full_name, u.role_id, r.role_name, u.is_active, u.created_at
            FROM users u
            JOIN roles r ON r.id = u.role_id
            WHERE r.role_name != 'Customer'
            ORDER BY u.id ASC
            """
        ).fetchall()
        results: list[dict[str, Any]] = []
        for row in rows:
            perms = sorted(self.get_role_permissions(conn, int(row["role_id"])))
            results.append(
                {
                    "id": int(row["id"]),
                    "username": str(row["username"]),
                    "full_name": str(row["full_name"]),
                    "role_id": int(row["role_id"]),
                    "role_name": str(row["role_name"]),
                    "is_active": bool(row["is_active"]),
                    "created_at": str(row["created_at"]),
                    "permissions": perms,
                }
            )
        return results

    def list_roles_with_permissions(self, conn: sqlite3.Connection) -> list[dict[str, Any]]:
        roles = conn.execute("SELECT id, role_name FROM roles ORDER BY id ASC").fetchall()
        out: list[dict[str, Any]] = []
        for r in roles:
            role_id = int(r["id"])
            perms = sorted(self.get_role_permissions(conn, role_id))
            out.append(
                {
                    "id": role_id,
                    "role_name": str(r["role_name"]),
                    "permissions": perms,
                }
            )
        return out

    def list_all_permissions(self, conn: sqlite3.Connection) -> list[dict[str, Any]]:
        rows = conn.execute(
            "SELECT id, permission_key, description FROM permissions ORDER BY id ASC"
        ).fetchall()
        return [
            {
                "id": int(r["id"]),
                "permission_key": str(r["permission_key"]),
                "description": str(r["description"]),
            }
            for r in rows
        ]

    def replace_role_permissions(
        self, conn: sqlite3.Connection, role_id: int, permission_keys: list[str]
    ) -> list[str]:
        valid_rows = conn.execute(
            "SELECT id, permission_key FROM permissions"
        ).fetchall()
        key_to_id = {str(r["permission_key"]): int(r["id"]) for r in valid_rows}

        unknown = [k for k in permission_keys if k not in key_to_id]
        if unknown:
            raise ValueError(f"Unknown permission key(s): {', '.join(unknown)}")

        conn.execute("DELETE FROM role_permissions WHERE role_id = ?", (role_id,))
        deduped = sorted(set(permission_keys))
        for key in deduped:
            conn.execute(
                "INSERT INTO role_permissions (role_id, permission_id) VALUES (?, ?)",
                (role_id, key_to_id[key]),
            )
        return deduped

    def list_customers(self, conn: sqlite3.Connection) -> list[dict[str, Any]]:
        rows = conn.execute(
            """
            SELECT c.id AS customer_id, u.id AS user_id, u.username, u.full_name,
                   u.is_active, c.phone, c.email, c.address, c.created_at
            FROM customers c
            JOIN users u ON u.id = c.user_id
            ORDER BY c.id DESC
            """
        ).fetchall()
        return [
            {
                "customer_id": int(r["customer_id"]),
                "user_id": int(r["user_id"]),
                "username": str(r["username"]),
                "full_name": str(r["full_name"]),
                "is_active": bool(r["is_active"]),
                "phone": str(r["phone"]),
                "email": str(r["email"]),
                "address": str(r["address"]),
                "created_at": str(r["created_at"]),
            }
            for r in rows
        ]

    def record_audit_log(
        self,
        conn: sqlite3.Connection,
        *,
        user_id: int | None,
        action: str,
        entity_type: str,
        entity_id: int | None = None,
        details: str = "",
    ) -> None:
        conn.execute(
            """
            INSERT INTO audit_logs (user_id, action, entity_type, entity_id, details, created_at)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (user_id, action, entity_type, entity_id, details, utc_now_iso()),
        )
