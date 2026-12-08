"""Structured security audit logging for authentication, authorization, rate limits, and file access."""

from datetime import datetime, timezone
import hashlib
import json
import logging
import sys
from typing import Any, Optional

from fastapi import Request

security_logger = logging.getLogger("krishiai.security")
if not security_logger.handlers:
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter("%(message)s"))
    security_logger.addHandler(handler)
    security_logger.setLevel(logging.INFO)
    security_logger.propagate = False


def hash_identifier(value: str) -> str:
    """Return a non-reversible short SHA-256 prefix for correlating emails without logging PII."""
    return hashlib.sha256(value.strip().lower().encode("utf-8")).hexdigest()[:12]


def log_security_event(
    event: str,
    *,
    level: int = logging.INFO,
    request: Optional[Request] = None,
    status_code: Optional[int] = None,
    user_id: Optional[int | str] = None,
    email: Optional[str] = None,
    reason: Optional[str] = None,
    request_id: Optional[str] = None,
    extra: Optional[dict[str, Any]] = None,
) -> None:
    """Emit a structured JSON security log line without secrets, passwords, or raw tokens."""
    payload: dict[str, Any] = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "category": "security",
        "event": event,
    }
    if status_code is not None:
        payload["status_code"] = status_code
    if request is not None:
        payload["method"] = request.method
        payload["path"] = request.url.path
        payload["client_ip"] = request.client.host if request.client else "unknown"
    if user_id is not None:
        payload["user_id"] = str(user_id)
    if email:
        payload["email_hash"] = hash_identifier(email)
    if reason:
        payload["reason"] = reason
    if request_id:
        payload["request_id"] = request_id
    if extra:
        payload.update(extra)

    security_logger.log(level, json.dumps(payload, separators=(",", ":")))
