"""Authentication, role, permission, and session domain models."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class UserRecord:
    id: int
    username: str
    password_hash: str
    full_name: str
    role_id: int
    role_name: str
    is_active: bool
    created_at: str
    updated_at: str


@dataclass(frozen=True)
class CustomerProfile:
    id: int
    user_id: int
    phone: str
    email: str
    address: str
    created_at: str


@dataclass(frozen=True)
class SessionUser:
    user_id: int
    username: str
    full_name: str
    role_id: int
    role_name: str
    permissions: frozenset[str]
    customer_id: int | None
    allowed_routes: tuple[str, ...]
    customer_profile: CustomerProfile | None = None

    def has_permission(self, permission_key: str) -> bool:
        return permission_key in self.permissions

    def to_safe_dict(self) -> dict[str, Any]:
        """Return safe display/session metadata (never includes password hashes)."""
        initials = "".join(part[0].upper() for part in self.full_name.split()[:2] if part) or "U"
        data: dict[str, Any] = {
            "user_id": self.user_id,
            "username": self.username,
            "full_name": self.full_name,
            "initials": initials,
            "role_id": self.role_id,
            "role_name": self.role_name,
            "permissions": sorted(self.permissions),
            "allowed_routes": list(self.allowed_routes),
            "customer_id": self.customer_id,
        }
        if self.customer_profile is not None:
            data["phone"] = self.customer_profile.phone
            data["email"] = self.customer_profile.email
            data["address"] = self.customer_profile.address
        return data
