"""Security utilities: JWT auth, PBKDF2 password hashing, sanitization, rate limiting, and Firebase token check."""

from __future__ import annotations

import hashlib
import hmac
import html
import logging
import os
import re
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from config import settings

logger = logging.getLogger("uzhavan_link.security")
bearer_scheme = HTTPBearer(auto_error=False)

_FIREBASE_APP_INITIALIZED = False


def hash_password(password: str) -> str:
    """Hash a password using PBKDF2-HMAC-SHA256 with a random 16-byte salt."""
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
    return f"pbkdf2_sha256${salt.hex()}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored PBKDF2 hash."""
    try:
        algo, salt_hex, hash_hex = stored_hash.split("$", 2)
        if algo != "pbkdf2_sha256":
            return False
        salt = bytes.fromhex(salt_hex)
        dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, 120_000)
        return hmac.compare_digest(dk.hex(), hash_hex)
    except Exception:
        return False


def sanitize_text(value: str | None, max_len: int = 1000) -> str:
    """Strip unsafe HTML/control characters and normalize whitespace."""
    if not value:
        return ""
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", value)
    cleaned = html.escape(cleaned.strip(), quote=False)
    return cleaned[:max_len]


def create_access_token(user_id: int, phone: str, role: str, name: str) -> str:
    """Issue a signed JWT access token."""
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "phone": phone,
        "role": role,
        "name": name,
        "iat": int(now.timestamp()),
        "exp": int((now + timedelta(minutes=settings.JWT_EXPIRE_MINUTES)).timestamp()),
    }
    return jwt.encode(payload, settings.JWT_SECRET, algorithm=settings.JWT_ALGORITHM)


def decode_access_token(token: str) -> dict[str, Any]:
    """Decode and validate a JWT access token."""
    try:
        return jwt.decode(token, settings.JWT_SECRET, algorithms=[settings.JWT_ALGORITHM])
    except jwt.ExpiredSignatureError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Session expired. Please log in again.") from exc
    except jwt.InvalidTokenError as exc:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid authentication token.") from exc


def get_current_user_payload(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict[str, Any]:
    """Require a valid Bearer JWT token on protected endpoints."""
    if not creds or not creds.credentials:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authentication required.")
    return decode_access_token(creds.credentials)


def get_optional_user_payload(
    creds: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> dict[str, Any] | None:
    """Return decoded JWT payload if provided, otherwise None."""
    if not creds or not creds.credentials:
        return None
    try:
        return decode_access_token(creds.credentials)
    except HTTPException:
        return None


def verify_firebase_id_token(id_token: str) -> dict[str, Any]:
    """Verify a real Firebase Phone Auth ID token via firebase-admin when configured."""
    global _FIREBASE_APP_INITIALIZED
    if not settings.firebase_admin_configured:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Firebase Admin credentials not configured. Set GOOGLE_APPLICATION_CREDENTIALS and FIREBASE_* in .env.",
        )
    try:
        import firebase_admin
        from firebase_admin import auth as fb_auth, credentials

        if not _FIREBASE_APP_INITIALIZED:
            if not firebase_admin._apps:
                cred = credentials.Certificate(settings.GOOGLE_APPLICATION_CREDENTIALS)
                firebase_admin.initialize_app(cred)
            _FIREBASE_APP_INITIALIZED = True
        decoded = fb_auth.verify_id_token(id_token)
        return decoded
    except ImportError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="firebase-admin package is not installed. Run: pip install firebase-admin",
        ) from exc
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Firebase token verification failed: {exc}",
        ) from exc


class SlidingWindowLimiter:
    """Simple in-memory sliding-window rate limiter per client IP."""

    def __init__(self, max_requests: int = 120, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, deque[float]] = defaultdict(deque)

    def check(self, request: Request) -> None:
        client_ip = request.client.host if request.client else "local"
        now = time.monotonic()
        q = self._hits[client_ip]
        cutoff = now - self.window_seconds
        while q and q[0] < cutoff:
            q.popleft()
        if len(q) >= self.max_requests:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded. Please retry shortly.",
            )
        q.append(now)


rate_limiter = SlidingWindowLimiter(max_requests=240, window_seconds=60)
