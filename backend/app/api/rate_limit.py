"""IP-keyed rate limiting for public authentication endpoints."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any, TypeVar

from slowapi import Limiter
from slowapi.util import get_remote_address

from app.config import settings

F = TypeVar("F", bound=Callable[..., Any])

limiter = Limiter(
    key_func=get_remote_address,
    enabled=settings.RATE_LIMIT_ENABLED,
    default_limits=[],
    headers_enabled=False,
)


def rate_limit(limit: str) -> Callable[[F], F]:
    """Apply a limit only when rate limiting is enabled in configuration."""
    if not settings.RATE_LIMIT_ENABLED:
        return lambda func: func
    return limiter.limit(limit)
