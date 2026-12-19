"""Backend input validation rules enforced in Python services/controllers."""

from __future__ import annotations

import re


class ValidationError(ValueError):
    """Raised when user-supplied input fails backend validation."""


_USERNAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{2,31}$")
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_PHONE_RE = re.compile(r"^[0-9+\-\s()]{7,20}$")
_SKU_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{1,39}$")


def validate_username(username: object) -> str:
    if not isinstance(username, str):
        raise ValidationError("Username is required.")
    cleaned = username.strip()
    if not _USERNAME_RE.match(cleaned):
        raise ValidationError(
            "Username must be 3-32 characters using letters, numbers, '.', '_', or '-'."
        )
    return cleaned.lower()


def validate_password(password: object, min_length: int = 8) -> str:
    if not isinstance(password, str) or len(password) < min_length:
        raise ValidationError(f"Password must be at least {min_length} characters long.")
    if len(password) > 128:
        raise ValidationError("Password must not exceed 128 characters.")
    return password


def validate_full_name(full_name: object) -> str:
    if not isinstance(full_name, str):
        raise ValidationError("Full name is required.")
    cleaned = " ".join(full_name.strip().split())
    if len(cleaned) < 2 or len(cleaned) > 100:
        raise ValidationError("Full name must be between 2 and 100 characters.")
    return cleaned


def validate_phone(phone: object) -> str:
    if not isinstance(phone, str):
        raise ValidationError("Phone number is required.")
    cleaned = phone.strip()
    if not _PHONE_RE.match(cleaned):
        raise ValidationError("Enter a valid contact phone number (7-20 characters).")
    return cleaned


def validate_email(email: object, required: bool = False) -> str:
    if email is None or (isinstance(email, str) and not email.strip()):
        if required:
            raise ValidationError("Email address is required.")
        return ""
    if not isinstance(email, str):
        raise ValidationError("Invalid email address.")
    cleaned = email.strip().lower()
    if not _EMAIL_RE.match(cleaned):
        raise ValidationError("Enter a valid email address.")
    return cleaned


def validate_address(address: object) -> str:
    if not isinstance(address, str):
        raise ValidationError("Delivery address is required.")
    cleaned = " ".join(address.strip().split())
    if len(cleaned) < 5 or len(cleaned) > 300:
        raise ValidationError("Delivery address must be between 5 and 300 characters.")
    return cleaned


def validate_required_text(
    value: object,
    field_label: str,
    min_length: int = 2,
    max_length: int = 120,
) -> str:
    if not isinstance(value, str):
        raise ValidationError(f"{field_label} is required.")
    cleaned = " ".join(value.strip().split())
    if len(cleaned) < min_length or len(cleaned) > max_length:
        raise ValidationError(
            f"{field_label} must be between {min_length} and {max_length} characters."
        )
    return cleaned


def validate_optional_text(
    value: object,
    field_label: str,
    max_length: int = 500,
) -> str:
    if value is None:
        return ""
    if not isinstance(value, str):
        raise ValidationError(f"{field_label} must be text.")
    cleaned = " ".join(value.strip().split())
    if len(cleaned) > max_length:
        raise ValidationError(f"{field_label} must not exceed {max_length} characters.")
    return cleaned


def validate_sku(sku: object) -> str:
    if not isinstance(sku, str):
        raise ValidationError("SKU is required.")
    cleaned = sku.strip().upper()
    if not _SKU_RE.match(cleaned):
        raise ValidationError(
            "SKU must be 2-40 characters using letters, numbers, '-' or '_'."
        )
    return cleaned


def validate_non_negative_price(value: object, field_label: str) -> float:
    if isinstance(value, bool) or value is None or value == "":
        raise ValidationError(f"{field_label} is required.")
    try:
        parsed = float(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"{field_label} must be a valid number.") from exc
    if parsed < 0 or parsed != parsed:  # rejects negative and NaN
        raise ValidationError(f"{field_label} cannot be negative.")
    return round(parsed, 2)


def validate_int_value(
    value: object,
    field_label: str,
    *,
    min_value: int | None = None,
    allow_zero: bool = True,
) -> int:
    if isinstance(value, bool) or value is None or value == "":
        raise ValidationError(f"{field_label} is required.")
    if isinstance(value, float) and not value.is_integer():
        raise ValidationError(f"{field_label} must be a whole number.")
    try:
        parsed = int(value)
    except (TypeError, ValueError) as exc:
        raise ValidationError(f"{field_label} must be a whole number.") from exc
    if not allow_zero and parsed == 0:
        raise ValidationError(f"{field_label} cannot be zero.")
    if min_value is not None and parsed < min_value:
        raise ValidationError(f"{field_label} must be at least {min_value}.")
    return parsed


def validate_optional_phone(phone: object) -> str:
    if phone is None or (isinstance(phone, str) and not phone.strip()):
        return ""
    return validate_phone(phone)
