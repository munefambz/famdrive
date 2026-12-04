"""Single-string error shaping for every error response."""

from __future__ import annotations

from typing import Any


def flatten_detail(detail: Any) -> str:
    """Turn any FastAPI/Pydantic error detail into one human-readable string."""
    if isinstance(detail, str):
        return detail or "Request failed"
    if isinstance(detail, (list, tuple)):
        parts: list[str] = []
        for item in detail:
            text = flatten_detail(item)
            if text and text not in parts:
                parts.append(text)
        return "; ".join(parts) if parts else "Request failed"
    if isinstance(detail, dict):
        return "; ".join(f"{key}: {flatten_detail(value)}" for key, value in detail.items())
    return str(detail)


def validation_error_string(errors: list[dict[str, Any]]) -> str:
    """Flatten a Pydantic RequestValidationError into a single string."""
    messages: list[str] = []
    for error in errors:
        location = ".".join(str(part) for part in error.get("loc", ()) if part not in {"body", "query", "path"})
        message = str(error.get("msg", "Invalid value"))
        messages.append(f"{location}: {message}" if location else message)
    return flatten_detail(messages)
