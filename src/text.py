"""Title casing and dates for posts."""

from __future__ import annotations

import re
from datetime import datetime

# Words title casing must not change (UCFPD, McCulloch), from the database's title_words table.
# The bot loads them at startup and refreshes them; see set_title_words.
_title_words: dict[str, str] = {}


def set_title_words(words: dict[str, str]) -> None:
    global _title_words
    _title_words = dict(words)


def current_title_words() -> dict[str, str]:
    return dict(_title_words)


def titlize(text: str | None) -> str:
    """Title Case, keeping words from title_words as written there (UCF, UCFPD, ...)."""
    return " ".join(_title_words.get(word.upper(), word.title()) for word in (text or "").split())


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
