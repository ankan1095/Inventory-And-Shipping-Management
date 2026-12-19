"""Authentication, session management, and RBAC enforcement service."""

from __future__ import annotations

import logging
from typing import Any

from app.core.security import hash_password, needs_rehash, verify_password
from app.core.validators import (
    ValidationError,
    validate_address,
    validate_email,
    validate_full_name,
    validate_password,
    validate_phone,
    validate_username,
)
from app.database.connection import DatabaseManager
from app.database.seed import (
    ROLE_ADMIN,
    ROLE_CUSTOMER,
    ROLE_INVENTORY_STAFF,
    ROLE_SHIPPING_STAFF,
)
from app.models.auth import CustomerProfile, SessionUser
from app.repositories.user_repository import UserRepository

logger = logging.getLogger("isms.auth")

STAFF_CREATABLE_ROLES = {ROLE_INVENTORY_STAFF, ROLE_SHIPPING_STAFF}

_ADMIN_ROUTE_PERMISSION_MAP: tuple[tuple[str, str], ...] = (
    ("dashboard", "dashboard.view"),
    ("products", "products.view"),
    ("categories", "categories.view"),
    ("inventory", "inventory.view"),
    ("suppliers", "suppliers.view"),
    ("orders", "orders.view"),
    ("shipping", "shipping.view"),
    ("customers", "customers.view"),
    ("staff", "staff.manage"),
    ("reports", "reports.view"),
    ("settings", "settings.manage"),
)


class AuthenticationError(Exception):
    """Raised when login fails or no authenticated session is active."""


class AuthorizationError(Exception):
    """Raised when an authenticated user lacks required permissions or role."""


class ConflictError(Exception):
    """Raised on duplicate unique identifiers or invalid setup state."""


def compute_allowed_routes(role_name: str, permissions: frozenset[str]) -> tuple[str, ...]:
    """Derive UI navigation routes strictly from backend role and permissions."""
    if role_name == ROLE_CUSTOMER:
        routes: list[str] = []
        if "customer.shop" in permissions:
            routes.extend(["customer_home", "customer_cart"])
        if "customer.orders" in permissions:
            routes.append("customer_orders")
        if "customer.track" in permissions:
            routes.append("customer_track")
        routes.append("customer_profile")
        return tuple(routes)

    return tuple(
        route
        for route, perm_key in _ADMIN_ROUTE_PERMISSION_MAP
        if perm_key in permissions
    )


class AuthService:
    """Handles authentication, First-Run Admin Setup, registration, sessions, and RBAC."""

    def __init__(
        self,
        db: DatabaseManager,
        user_repo: UserRepository | None = None,
    ) -> None:
        self._db = db
        self._repo = user_repo or UserRepository()
        self._current_session: SessionUser | None = None

    @property
    def current_session(self) -> SessionUser | None:
        return self._current_session

    def get_session_or_raise(self) -> SessionUser:
        if self._current_session is None:
            raise AuthenticationError("Authentication required. Please sign in.")
        return self._current_session

    def require_permission(self, permission_key: str) -> SessionUser:
        session = self.get_session_or_raise()
        if not session.has_permission(permission_key):
            logger.warning(
                "Permission denied: user=%s role=%s missing=%s",
                session.username,
                session.role_name,
                permission_key,
            )
            raise AuthorizationError("You do not have permission to perform this action.")
        return session

    def require_role(self, *allowed_roles: str) -> SessionUser:
        session = self.get_session_or_raise()
        if session.role_name not in allowed_roles:
            logger.warning(
                "Role denied: user=%s role=%s expected=%s",
                session.username,
                session.role_name,
                allowed_roles,
            )
            raise AuthorizationError("Your role is not authorized for this action.")
        return session

    def require_customer_id(self) -> int:
        session = self.require_role(ROLE_CUSTOMER)
        if session.customer_id is None:
            raise AuthorizationError("Customer profile not linked to this account.")
        return session.customer_id

    def has_admin_account(self) -> bool:
        with self._db.connection() as conn:
            return self._repo.count_users_by_role(conn, ROLE_ADMIN) > 0

    def _build_session(
        self,
        user_id: int,
        username: str,
        full_name: str,
        role_id: int,
        role_name: str,
        permissions: frozenset[str],
        customer_profile: CustomerProfile | None,
    ) -> SessionUser:
        return SessionUser(
            user_id=user_id,
            username=username,
            full_name=full_name,
            role_id=role_id,
            role_name=role_name,
            permissions=permissions,
            customer_id=customer_profile.id if customer_profile is not None else None,
            allowed_routes=compute_allowed_routes(role_name, permissions),
            customer_profile=customer_profile,
        )

    def setup_initial_admin(
        self,
        *,
        full_name: str,
        username: str,
        password: str,
    ) -> SessionUser:
        """Create the first Admin account on first launch when none exists."""
        clean_name = validate_full_name(full_name)
        clean_username = validate_username(username)
        clean_password = validate_password(password)
        pwd_hash = hash_password(clean_password)

        with self._db.transaction() as conn:
            if self._repo.count_users_by_role(conn, ROLE_ADMIN) > 0:
                raise ConflictError("Initial Admin account has already been configured.")

            if self._repo.get_user_by_username(conn, clean_username) is not None:
                raise ConflictError("Username is already taken.")

            admin_role = self._repo.get_role_by_name(conn, ROLE_ADMIN)
            if admin_role is None:
                raise RuntimeError("Admin role is not seeded in the database.")

            role_id = int(admin_role["id"])
            user_id = self._repo.create_user(
                conn,
                username=clean_username,
                password_hash=pwd_hash,
                full_name=clean_name,
                role_id=role_id,
                is_active=True,
            )
            self._repo.record_audit_log(
                conn,
                user_id=user_id,
                action="INITIAL_ADMIN_CREATED",
                entity_type="user",
                entity_id=user_id,
                details=f"Initial Admin '{clean_username}' configured via First-Run Setup.",
            )
            perms = self._repo.get_role_permissions(conn, role_id)

        session = self._build_session(
            user_id=user_id,
            username=clean_username,
            full_name=clean_name,
            role_id=role_id,
            role_name=ROLE_ADMIN,
            permissions=perms,
            customer_profile=None,
        )
        self._current_session = session
        logger.info("Initial Admin account created and signed in: %s", clean_username)
        return session

    def register_customer(
        self,
        *,
        full_name: str,
        username: str,
        password: str,
        phone: str,
        email: str = "",
        address: str,
    ) -> SessionUser:
        """Self-register a Customer account. Always assigns the Customer role."""
        clean_name = validate_full_name(full_name)
        clean_username = validate_username(username)
        clean_password = validate_password(password)
        clean_phone = validate_phone(phone)
        clean_email = validate_email(email, required=False)
        clean_address = validate_address(address)
        pwd_hash = hash_password(clean_password)

        with self._db.transaction() as conn:
            if self._repo.count_users_by_role(conn, ROLE_ADMIN) == 0:
                raise ConflictError(
                    "Complete First-Run Admin Setup before registering customer accounts."
                )

            if self._repo.get_user_by_username(conn, clean_username) is not None:
                raise ConflictError("Username is already taken.")

            customer_role = self._repo.get_role_by_name(conn, ROLE_CUSTOMER)
            if customer_role is None:
                raise RuntimeError("Customer role is not seeded in the database.")

            role_id = int(customer_role["id"])
            user_id = self._repo.create_user(
                conn,
                username=clean_username,
                password_hash=pwd_hash,
                full_name=clean_name,
                role_id=role_id,
                is_active=True,
            )
            self._repo.create_customer_profile(
                conn,
                user_id=user_id,
                phone=clean_phone,
                email=clean_email,
                address=clean_address,
            )
            self._repo.record_audit_log(
                conn,
                user_id=user_id,
                action="CUSTOMER_REGISTERED",
                entity_type="user",
                entity_id=user_id,
                details=f"Customer '{clean_username}' self-registered.",
            )
            perms = self._repo.get_role_permissions(conn, role_id)
            profile = self._repo.get_customer_by_user_id(conn, user_id)

        session = self._build_session(
            user_id=user_id,
            username=clean_username,
            full_name=clean_name,
            role_id=role_id,
            role_name=ROLE_CUSTOMER,
            permissions=perms,
            customer_profile=profile,
        )
        self._current_session = session
        logger.info("Customer self-registered and signed in: %s", clean_username)
        return session

    def login(self, username: str, password: str) -> SessionUser:
        """Authenticate an active user and store their session in Python."""
        if not isinstance(username, str) or not username.strip():
            raise ValidationError("Username is required.")
        if not isinstance(password, str) or not password:
            raise ValidationError("Password is required.")

        clean_username = username.strip().lower()
        with self._db.transaction() as conn:
            user = self._repo.get_user_by_username(conn, clean_username)
            if user is None or not verify_password(user.password_hash, password):
                self._repo.record_audit_log(
                    conn,
                    user_id=user.id if user is not None else None,
                    action="LOGIN_FAILED",
                    entity_type="user",
                    entity_id=user.id if user is not None else None,
                    details=f"Failed login attempt for '{clean_username}'.",
                )
                raise AuthenticationError("Invalid username or password.")

            if not user.is_active:
                self._repo.record_audit_log(
                    conn,
                    user_id=user.id,
                    action="LOGIN_BLOCKED_INACTIVE",
                    entity_type="user",
                    entity_id=user.id,
                    details=f"Blocked login for inactive user '{clean_username}'.",
                )
                raise AuthenticationError(
                    "This account is inactive. Please contact an administrator."
                )

            if needs_rehash(user.password_hash):
                self._repo.update_password_hash(conn, user.id, hash_password(password))

            perms = self._repo.get_role_permissions(conn, user.role_id)
            profile = (
                self._repo.get_customer_by_user_id(conn, user.id)
                if user.role_name == ROLE_CUSTOMER
                else None
            )
            self._repo.record_audit_log(
                conn,
                user_id=user.id,
                action="LOGIN_SUCCESS",
                entity_type="user",
                entity_id=user.id,
                details=f"Signed in as {user.role_name}.",
            )

        session = self._build_session(
            user_id=user.id,
            username=user.username,
            full_name=user.full_name,
            role_id=user.role_id,
            role_name=user.role_name,
            permissions=perms,
            customer_profile=profile,
        )
        self._current_session = session
        logger.info("User signed in: %s (%s)", user.username, user.role_name)
        return session

    def logout(self) -> None:
        """Clear the active Python session."""
        if self._current_session is not None:
            user_id = self._current_session.user_id
            username = self._current_session.username
            with self._db.transaction() as conn:
                self._repo.record_audit_log(
                    conn,
                    user_id=user_id,
                    action="LOGOUT",
                    entity_type="user",
                    entity_id=user_id,
                    details=f"User '{username}' signed out.",
                )
            logger.info("User signed out: %s", username)
        self._current_session = None

    def create_staff_account(
        self,
        *,
        full_name: str,
        username: str,
        password: str,
        role_name: str,
    ) -> dict[str, Any]:
        """Admin-only creation of Staff accounts."""
        actor = self.require_permission("staff.manage")
        clean_name = validate_full_name(full_name)
        clean_username = validate_username(username)
        clean_password = validate_password(password)

        if role_name not in STAFF_CREATABLE_ROLES:
            raise ValidationError(
                f"Staff role must be one of: {', '.join(sorted(STAFF_CREATABLE_ROLES))}."
            )

        pwd_hash = hash_password(clean_password)
        with self._db.transaction() as conn:
            if self._repo.get_user_by_username(conn, clean_username) is not None:
                raise ConflictError("Username is already taken.")

            role = self._repo.get_role_by_name(conn, role_name)
            if role is None:
                raise ValidationError("Selected staff role does not exist.")

            role_id = int(role["id"])
            user_id = self._repo.create_user(
                conn,
                username=clean_username,
                password_hash=pwd_hash,
                full_name=clean_name,
                role_id=role_id,
                is_active=True,
            )
            self._repo.record_audit_log(
                conn,
                user_id=actor.user_id,
                action="STAFF_ACCOUNT_CREATED",
                entity_type="user",
                entity_id=user_id,
                details=f"Created {role_name} account '{clean_username}'.",
            )
            perms = sorted(self._repo.get_role_permissions(conn, role_id))

        return {
            "id": user_id,
            "username": clean_username,
            "full_name": clean_name,
            "role_id": role_id,
            "role_name": role_name,
            "is_active": True,
            "permissions": perms,
        }

    def list_staff_management_data(self) -> dict[str, Any]:
        """Return internal users, editable roles, and permissions for Admin."""
        self.require_permission("staff.manage")
        with self._db.connection() as conn:
            return {
                "users": self._repo.list_internal_users(conn),
                "roles": self._repo.list_roles_with_permissions(conn),
                "permissions": [
                    p
                    for p in self._repo.list_all_permissions(conn)
                    if not p["permission_key"].startswith("customer.")
                ],
                "staff_role_options": sorted(STAFF_CREATABLE_ROLES),
            }

    def set_user_active(self, user_id: int, is_active: bool) -> dict[str, Any]:
        """Activate or deactivate a non-self user account (Admin-only)."""
        actor = self.require_permission("staff.manage")
        if user_id == actor.user_id and not is_active:
            raise ValidationError("You cannot deactivate your own active Admin account.")

        with self._db.transaction() as conn:
            target = self._repo.get_user_by_id(conn, user_id)
            if target is None:
                raise ValidationError("User account not found.")
            if target.role_name == ROLE_ADMIN and not is_active:
                raise AuthorizationError("Admin accounts cannot be deactivated here.")

            self._repo.set_user_active(conn, user_id, is_active)
            self._repo.record_audit_log(
                conn,
                user_id=actor.user_id,
                action="USER_STATUS_CHANGED",
                entity_type="user",
                entity_id=user_id,
                details=f"Set '{target.username}' active={bool(is_active)}.",
            )
            return {
                "id": target.id,
                "username": target.username,
                "is_active": bool(is_active),
            }

    def update_role_permissions(
        self, role_id: int, permission_keys: list[str]
    ) -> dict[str, Any]:
        """Update permissions for a Staff role (Admin-only; never alters Admin/Customer)."""
        actor = self.require_permission("staff.manage")
        with self._db.transaction() as conn:
            role = self._repo.get_role_by_id(conn, role_id)
            if role is None:
                raise ValidationError("Role not found.")
            role_name = str(role["role_name"])
            if role_name in {ROLE_ADMIN, ROLE_CUSTOMER}:
                raise AuthorizationError(
                    "System permissions for Admin and Customer cannot be modified."
                )
            if "staff.manage" in permission_keys:
                raise AuthorizationError(
                    "Staff roles cannot be granted 'staff.manage' permission."
                )
            if any(k.startswith("customer.") for k in permission_keys):
                raise ValidationError("Customer-only permissions cannot be assigned to Staff.")

            updated = self._repo.replace_role_permissions(conn, role_id, permission_keys)
            self._repo.record_audit_log(
                conn,
                user_id=actor.user_id,
                action="ROLE_PERMISSIONS_UPDATED",
                entity_type="role",
                entity_id=role_id,
                details=f"Updated permissions for '{role_name}': {', '.join(updated)}",
            )
            return {
                "role_id": role_id,
                "role_name": role_name,
                "permissions": updated,
            }

    def list_customers(self) -> list[dict[str, Any]]:
        """List registered customers (Admin / permitted Staff only)."""
        self.require_permission("customers.view")
        with self._db.connection() as conn:
            return self._repo.list_customers(conn)
