"""Shared identity and timestamps for domain entities."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from uuid import uuid4


def new_id() -> str:
    """Generate an id in the application so every backend stores the same kind of key."""
    return str(uuid4())


def utc_now() -> datetime:
    """Current UTC time at millisecond precision, the finest that MongoDB can store."""
    now = datetime.now(UTC)
    return now.replace(microsecond=now.microsecond // 1000 * 1000)


@dataclass(frozen=True, kw_only=True)
class Entity:
    id: str
    created_at: datetime
    updated_at: datetime
