"""Structured request logging (method, path, status, duration only)."""

from __future__ import annotations

import logging
import time

from fastapi import Request, Response

logger = logging.getLogger("famdrive.request")


async def log_requests(request: Request, call_next) -> Response:
    started = time.perf_counter()
    status_code = 500
    try:
        response = await call_next(request)
        status_code = response.status_code
        return response
    finally:
        duration_ms = (time.perf_counter() - started) * 1000
        # Deliberately omit headers, bodies, query strings and credentials.
        logger.info(
            "method=%s path=%s status=%s duration_ms=%.2f",
            request.method,
            request.url.path,
            status_code,
            duration_ms,
        )
