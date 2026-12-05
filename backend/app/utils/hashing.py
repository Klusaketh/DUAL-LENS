"""Hashing helpers. The same data must always give the same hash."""

import hashlib
import json
from decimal import Decimal
from typing import Any


def canonical_json(data: Any) -> str:
    """JSON text with sorted keys and no extra spaces, so equal data gives equal text."""
    return json.dumps(data, sort_keys=True, separators=(",", ":"), ensure_ascii=False, default=str)


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def sha256_bytes(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def decimal_text(value: Decimal) -> str:
    """Write 20, 20.0 and 20.00 the same way ("20.00") before hashing."""
    return f"{value:.2f}"
