from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from app.core.pagination import CursorError, decode_cursor, encode_cursor


def test_cursor_round_trip() -> None:
    created_at = datetime(2026, 1, 2, 3, 4, 5, tzinfo=UTC)
    cursor_id = uuid4()

    cursor = decode_cursor(encode_cursor(created_at, cursor_id))

    assert cursor.created_at == created_at
    assert cursor.id == cursor_id


def test_cursor_preserves_microseconds_and_offset() -> None:
    created_at = datetime(2026, 5, 6, 7, 8, 9, 123456, tzinfo=UTC)
    cursor = decode_cursor(encode_cursor(created_at, uuid4()))
    assert cursor.created_at.microsecond == 123456


def test_encode_rejects_naive_timestamp() -> None:
    with pytest.raises(CursorError):
        encode_cursor(datetime(2026, 1, 1), uuid4())


@pytest.mark.parametrize("value", ["", "not-base64!", "e30", "eyJpZCI6ICJ4In0"])
def test_decode_rejects_malformed_cursors(value: str) -> None:
    with pytest.raises(CursorError):
        decode_cursor(value)


def test_decode_rejects_naive_timestamp_payload() -> None:
    import base64
    import json

    payload = json.dumps({"created_at": "2026-01-01T00:00:00", "id": str(uuid4())})
    encoded = base64.urlsafe_b64encode(payload.encode()).decode().rstrip("=")

    with pytest.raises(CursorError):
        decode_cursor(encoded)


def test_cursor_is_url_safe_and_not_readable() -> None:
    encoded = encode_cursor(datetime.now(UTC) - timedelta(seconds=1), uuid4())

    assert "created_at" not in encoded
    assert "+" not in encoded
    assert "/" not in encoded
    assert "=" not in encoded
