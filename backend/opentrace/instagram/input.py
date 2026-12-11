"""Bounded loose-JSON input boundary for supported Instagram files."""

from __future__ import annotations

import json
from typing import Any

MAX_SOURCE_BYTES = 16 * 1024 * 1024


class InputRejected(ValueError):
    """Safe, payload-free input rejection suitable for API responses."""


def _unique_object(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        if key in result:
            raise InputRejected("duplicate_json_key")
        result[key] = value
    return result


def decode_json(data: bytes) -> Any:
    """Decode one bounded UTF-8 JSON document and reject ambiguous syntax."""
    if len(data) > MAX_SOURCE_BYTES:
        raise InputRejected("file_too_large")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise InputRejected("invalid_encoding") from error
    try:
        return json.loads(
            text,
            object_pairs_hook=_unique_object,
            parse_constant=lambda _value: (_ for _ in ()).throw(InputRejected("invalid_json")),
        )
    except InputRejected:
        raise
    except (json.JSONDecodeError, RecursionError) as error:
        raise InputRejected("invalid_json") from error
