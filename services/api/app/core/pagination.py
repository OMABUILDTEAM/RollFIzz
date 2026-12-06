"""Opaque, tamper-evident cursor pagination helpers."""

import base64
import json
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID


class CursorError(ValueError):
    pass


@dataclass(frozen=True)
class Cursor:
    created_at: datetime
    id: UUID


def encode_cursor(created_at: datetime, id: UUID) -> str:
    if created_at.tzinfo is None:
        raise CursorError("cursor timestamp must be timezone-aware")
    payload = json.dumps(
        {"created_at": created_at.isoformat(), "id": str(id)},
        separators=(",", ":"),
    ).encode("utf-8")
    return base64.urlsafe_b64encode(payload).decode("ascii").rstrip("=")


def decode_cursor(value: str) -> Cursor:
    try:
        padded = value + "=" * (-len(value) % 4)
        raw = base64.urlsafe_b64decode(padded.encode("ascii"))
        data = json.loads(raw)
        created_at = datetime.fromisoformat(str(data["created_at"]))
        cursor_id = UUID(str(data["id"]))
    except (ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        raise CursorError("invalid cursor") from exc

    if created_at.tzinfo is None:
        raise CursorError("cursor timestamp must be timezone-aware")
    return Cursor(created_at=created_at, id=cursor_id)
