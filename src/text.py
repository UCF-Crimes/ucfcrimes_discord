"""Title casing, emojis and dates for posts."""

from __future__ import annotations

import json
import re
from datetime import datetime
from functools import lru_cache
from pathlib import Path

DATA = Path(__file__).parent / "data"


@lru_cache(maxsize=None)
def _json(name: str) -> dict:
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def titlize(text: str | None) -> str:
    """Title Case, keeping words listed in title_exceptions.json as written there (UCF, LLC, ...)."""
    exceptions = _json("title_exceptions.json")
    return " ".join(exceptions.get(word, word.title()) for word in (text or "").split())


def emojis_for(title: str) -> str:
    found = []
    for pattern, emojis in _json("emojis.json").items():
        if re.search(pattern, title, re.IGNORECASE):
            found.extend(e for e in emojis if e not in found)
    return "".join(found)


def known_locations() -> dict[str, str]:
    """Address -> place name, for /locations and searching."""
    return _json("locations.json")


def case_time(value: str | None) -> str:
    """'2026-12-09T22:15:00Z' -> '12/09/26 10:15 PM'. The crime log's times are local despite the Z."""
    try:
        return datetime.strptime(value or "", "%Y-%m-%dT%H:%M:%SZ").strftime("%m/%d/%y %I:%M %p")
    except ValueError:
        return value or "unknown"


def call_time(value: str | None) -> str:
    """'12/10/2026 09:05' or '12/10/2026 09:05:00' -> '09:05'."""
    _, _, clock = (value or "").partition(" ")
    return clock[:5] or "--:--"


def parse_search_date(text: str) -> datetime | None:
    for fmt in ("%m/%d/%y", "%m/%d/%Y"):
        try:
            return datetime.strptime(text, fmt)
        except ValueError:
            pass
    return None
