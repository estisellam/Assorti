"""Password hashing and JWT utilities."""

from datetime import datetime, timedelta, timezone
from uuid import UUID

import bcrypt
from jose import JWTError, jwt

from app.config.settings import settings

BCRYPT_ROUNDS = 12


def hash_password(password: str) -> str:
    """Hash a plain-text password using bcrypt."""
    password_bytes = password.encode("utf-8")
    salt = bcrypt.gensalt(rounds=BCRYPT_ROUNDS)
    hashed = bcrypt.hashpw(password_bytes, salt)
    return hashed.decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a plain-text password against a bcrypt hash."""
    if len(plain_password.encode("utf-8")) > 72:
        return False
    return bcrypt.checkpw(
        plain_password.encode("utf-8"),
        hashed_password.encode("utf-8"),
    )


def create_access_token(subject: UUID, expires_delta: timedelta | None = None) -> str:
    """Create a signed JWT access token for the given subject."""
    expire = datetime.now(timezone.utc) + (
        expires_delta
        if expires_delta is not None
        else timedelta(minutes=settings.access_token_expire_minutes)
    )
    payload = {
        "sub": str(subject),
        "exp": expire,
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def decode_access_token(token: str) -> dict[str, str]:
    """Decode and validate a JWT access token."""
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[settings.jwt_algorithm],
        )
    except JWTError as exc:
        raise ValueError("Invalid token") from exc

    # Scoped tokens (image URLs) must not authenticate account routes.
    if payload.get("scope"):
        raise ValueError("Invalid token scope")

    subject = payload.get("sub")
    if not isinstance(subject, str) or not subject:
        raise ValueError("Invalid token subject")

    return {"sub": subject}


IMAGE_TOKEN_SCOPE = "image"


def create_image_access_token(subject: UUID, expires_delta: timedelta | None = None) -> str:
    """Create a short-lived, narrowly-scoped token for authenticating <img> requests.

    Browser <img> tags cannot send an Authorization header, so uploads are authenticated
    by this scoped query-string token instead of the primary bearer access token: a leaked
    image URL only exposes read access to that user's own stored files, not full account access.
    """
    expire = datetime.now(timezone.utc) + (
        expires_delta
        if expires_delta is not None
        else timedelta(minutes=settings.image_token_expire_minutes)
    )
    payload = {
        "sub": str(subject),
        "scope": IMAGE_TOKEN_SCOPE,
        "exp": expire,
    }
    return jwt.encode(payload, settings.secret_key, algorithm=settings.jwt_algorithm)


def decode_image_access_token(token: str) -> dict[str, str]:
    """Decode and validate a scoped image-access token."""
    try:
        payload = jwt.decode(
            token,
            settings.secret_key,
            algorithms=[settings.jwt_algorithm],
        )
    except JWTError as exc:
        raise ValueError("Invalid token") from exc

    if payload.get("scope") != IMAGE_TOKEN_SCOPE:
        raise ValueError("Invalid token scope")

    subject = payload.get("sub")
    if not isinstance(subject, str) or not subject:
        raise ValueError("Invalid token subject")

    return {"sub": subject}
