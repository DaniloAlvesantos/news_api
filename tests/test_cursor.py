import uuid
from datetime import datetime, timezone

import pytest

from src.repositories.news_repository import (
    InvalidCursorError,
    decode_cursor,
    encode_cursor,
)


def test_cursor_round_trip():
    now = datetime(2026, 12, 18, 15, 30, 0, tzinfo=timezone.utc)
    article_id = uuid.uuid4()

    token = encode_cursor(now, article_id)
    decoded_dt, decoded_id = decode_cursor(token)

    assert decoded_dt == now
    assert decoded_id == article_id


@pytest.mark.parametrize(
    "bad_cursor",
    [
        "not-base64!!!",
        "e30=",  # {}
        "WzEsMl0=",  # [1,2]
        "eyJwdWJsaXNoZWRfYXQiOiAiYmFkIiwgImlkIjogIjEyMyJ9",
    ],
)
def test_decode_invalid_cursor_raises(bad_cursor: str):
    with pytest.raises(InvalidCursorError):
        decode_cursor(bad_cursor)
