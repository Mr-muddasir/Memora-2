"""Password validation rules (FR-M1-05, PRD §2).

Enforces minimum length (configurable, default 8) and rejects commonly breached
passwords (case-insensitive check against a bundled set of common passwords).
"""

from __future__ import annotations

from app.domain.errors import ValidationFailedError

# High-frequency breached passwords rejected regardless of length.
_COMMON_PASSWORDS: frozenset[str] = frozenset(
    {
        "password",
        "password1",
        "password123",
        "12345678",
        "123456789",
        "1234567890",
        "qwerty123",
        "qwertyuiop",
        "letmein1",
        "welcome1",
        "admin123",
        "iloveyou",
        "sunshine",
        "princess",
        "football",
        "baseball",
        "dragon12",
        "monkey12",
        "abc12345",
        "11111111",
        "00000000",
        "88888888",
        "passw0rd",
        "p@ssword",
        "p@ssw0rd",
        "trustno1",
        "starwars",
        "master12",
        "shadow12",
        "ashley12",
        "michael1",
        "jennifer",
        "superman",
        "computer",
        "internet",
        "changeme",
        "memora123",
        "memora12",
        "doctor12",
        "patient1",
        "caretaker",
        "password!",
        "1234qwer",
        "qwer1234",
        "asdfghjk",
        "zxcvbnm1",
        "aa123456",
        "abcd1234",
    }
)


_MAX_PASSWORD_LENGTH = 128


def validate_password(password: str, *, min_length: int = 8) -> None:
    """Raise `ValidationFailedError` if `password` is too short or too common."""
    if len(password) < min_length:
        raise ValidationFailedError(f"Password must be at least {min_length} characters long.")
    if len(password) > _MAX_PASSWORD_LENGTH:
        raise ValidationFailedError(
            f"Password must be at most {_MAX_PASSWORD_LENGTH} characters long."
        )
    if password.strip().lower() in _COMMON_PASSWORDS:
        raise ValidationFailedError(
            "This password is too common. Please choose a stronger password."
        )
