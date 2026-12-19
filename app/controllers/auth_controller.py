"""Controller layer mediating bridge calls to AuthService with structured responses."""

from __future__ import annotations

import logging
from typing import Any

from app.core.validators import ValidationError
from app.services.auth_service import (
    AuthService,
    AuthenticationError,
    AuthorizationError,
    ConflictError,
)

logger = logging.getLogger("isms.controllers.auth")


def _ok(data: Any = None) -> dict[str, Any]:
    return {"success": True, "data": data, "error": None}


def _err(message: str) -> dict[str, Any]:
    return {"success": False, "data": None, "error": message}


class AuthController:
    """Validates input shapes and handles AuthService calls for the WebView bridge."""

    def __init__(self, auth_service: AuthService) -> None:
        self._auth = auth_service

    def get_auth_state(self) -> dict[str, Any]:
        try:
            needs_setup = not self._auth.has_admin_account()
            session = self._auth.current_session
            return _ok(
                {
                    "needs_admin_setup": needs_setup,
                    "authenticated": session is not None,
                    "user": session.to_safe_dict() if session is not None else None,
                }
            )
        except Exception:
            logger.exception("Failed to read auth state")
            return _err("Unable to determine authentication state.")

    def setup_initial_admin(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(payload, dict):
            return _err("Invalid setup payload.")
        try:
            session = self._auth.setup_initial_admin(
                full_name=payload.get("full_name", ""),
                username=payload.get("username", ""),
                password=payload.get("password", ""),
            )
            return _ok(
                {
                    "needs_admin_setup": False,
                    "authenticated": True,
                    "user": session.to_safe_dict(),
                }
            )
        except (ValidationError, ConflictError) as exc:
            return _err(str(exc))
        except Exception:
            logger.exception("Initial Admin setup failed")
            return _err("Unable to create initial Admin account.")

    def register_customer(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(payload, dict):
            return _err("Invalid registration payload.")
        try:
            session = self._auth.register_customer(
                full_name=payload.get("full_name", ""),
                username=payload.get("username", ""),
                password=payload.get("password", ""),
                phone=payload.get("phone", ""),
                email=payload.get("email", ""),
                address=payload.get("address", ""),
            )
            return _ok(
                {
                    "needs_admin_setup": False,
                    "authenticated": True,
                    "user": session.to_safe_dict(),
                }
            )
        except (ValidationError, ConflictError) as exc:
            return _err(str(exc))
        except Exception:
            logger.exception("Customer registration failed")
            return _err("Unable to register customer account.")

    def login(self, username: str, password: str) -> dict[str, Any]:
        try:
            session = self._auth.login(username, password)
            return _ok(
                {
                    "needs_admin_setup": False,
                    "authenticated": True,
                    "user": session.to_safe_dict(),
                }
            )
        except (ValidationError, AuthenticationError) as exc:
            return _err(str(exc))
        except Exception:
            logger.exception("Login failed unexpectedly")
            return _err("Sign-in failed due to an internal error.")

    def logout(self) -> dict[str, Any]:
        try:
            self._auth.logout()
            return _ok(
                {
                    "needs_admin_setup": not self._auth.has_admin_account(),
                    "authenticated": False,
                    "user": None,
                }
            )
        except Exception:
            logger.exception("Logout failed")
            return _err("Unable to sign out cleanly.")

    def list_staff_management_data(self) -> dict[str, Any]:
        try:
            return _ok(self._auth.list_staff_management_data())
        except (AuthenticationError, AuthorizationError) as exc:
            return _err(str(exc))
        except Exception:
            logger.exception("Failed to list staff management data")
            return _err("Unable to load staff and role records.")

    def create_staff_user(self, payload: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(payload, dict):
            return _err("Invalid staff payload.")
        try:
            created = self._auth.create_staff_account(
                full_name=payload.get("full_name", ""),
                username=payload.get("username", ""),
                password=payload.get("password", ""),
                role_name=payload.get("role_name", ""),
            )
            return _ok(created)
        except (
            ValidationError,
            ConflictError,
            AuthenticationError,
            AuthorizationError,
        ) as exc:
            return _err(str(exc))
        except Exception:
            logger.exception("Failed to create staff account")
            return _err("Unable to create staff account.")

    def set_user_active(self, user_id: int, is_active: bool) -> dict[str, Any]:
        try:
            if not isinstance(user_id, int) or user_id <= 0:
                return _err("Invalid user ID.")
            return _ok(self._auth.set_user_active(user_id, bool(is_active)))
        except (ValidationError, AuthenticationError, AuthorizationError) as exc:
            return _err(str(exc))
        except Exception:
            logger.exception("Failed to update user status")
            return _err("Unable to update user status.")

    def update_role_permissions(
        self, role_id: int, permission_keys: list[str]
    ) -> dict[str, Any]:
        try:
            if not isinstance(role_id, int) or role_id <= 0:
                return _err("Invalid role ID.")
            if not isinstance(permission_keys, list) or not all(
                isinstance(k, str) for k in permission_keys
            ):
                return _err("Invalid permission keys list.")
            return _ok(self._auth.update_role_permissions(role_id, permission_keys))
        except (ValidationError, AuthenticationError, AuthorizationError) as exc:
            return _err(str(exc))
        except Exception:
            logger.exception("Failed to update role permissions")
            return _err("Unable to update role permissions.")

    def list_customers(self) -> dict[str, Any]:
        try:
            return _ok(self._auth.list_customers())
        except (AuthenticationError, AuthorizationError) as exc:
            return _err(str(exc))
        except Exception:
            logger.exception("Failed to list customers")
            return _err("Unable to load customers.")
