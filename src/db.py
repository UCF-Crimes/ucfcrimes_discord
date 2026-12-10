"""Read-only queries."""

from __future__ import annotations

from datetime import date

import psycopg
from psycopg.rows import dict_row

from config import Database

# Records with their coordinates and the text to show for their location, from the geocoder's
# views (central-florida-geocoder). The views own every fallback rule, so none are repeated here.
_UCF_CASES = """
    SELECT case_id, title, emojis_for(title) AS emojis, disposition, campus, address,
           report_dt, start_dt, end_dt, lat, lng, place
    FROM ucf_crimes_geo
"""

_REGIONAL_CALLS = {
    source: f"SELECT incident, time, description, location, place, lat, lng FROM {source}_calls_geo "
            "WHERE time LIKE %s ORDER BY time"
    for source in ("orlando", "orange")
}

# 4000 Central Florida Blvd is UCF's campus-wide address: it says nothing about where a crime was.
CAMPUS_WIDE_ADDRESS = "4000 CENTRAL FLORIDA BLVD"


class Reader:
    def __init__(self, database: Database) -> None:
        self._kwargs = database.connect_kwargs()

    async def _fetch(self, query: str, params: tuple = ()) -> list[dict]:
        async with await psycopg.AsyncConnection.connect(**self._kwargs, row_factory=dict_row) as conn:
            cursor = await conn.execute(query, params)
            return await cursor.fetchall()

    async def cases_reported_on(self, day: date) -> list[dict]:
        return await self._fetch(_UCF_CASES + " WHERE report_dt::date = %s ORDER BY report_dt", (day,))

    async def cases_where(self, column: str, value: str) -> list[dict]:
        """Cases whose title, disposition, address or place equals value (case-insensitive)."""
        if column not in ("title", "disposition", "address", "place"):
            raise ValueError(column)
        return await self._fetch(_UCF_CASES + f" WHERE upper({column}) = upper(%s) ORDER BY report_dt", (value,))

    async def title_counts(self) -> list[dict]:
        return await self._fetch("SELECT COALESCE(title, '(no title)') AS title, count(*) AS total "
                                 "FROM crimes GROUP BY 1 ORDER BY 1")

    async def campus_points(self) -> list[tuple[float, float]]:
        rows = await self._fetch("SELECT lat, lng FROM ucf_crimes_geo WHERE address <> %s AND lat IS NOT NULL",
                                 (CAMPUS_WIDE_ADDRESS,))
        return [(row["lat"], row["lng"]) for row in rows]

    async def regional_calls(self, source: str, hour_prefix: str) -> list[dict]:
        """Calls whose time text starts with hour_prefix, e.g. '12/10/2026 09'."""
        return await self._fetch(_REGIONAL_CALLS[source], (hour_prefix + "%",))

    async def named_places(self) -> list[dict]:
        """UCF place names and the address each matches, for /locations (the geocoder's places table)."""
        return await self._fetch("SELECT name, pattern FROM places WHERE name IS NOT NULL "
                                 "AND (applies_to IS NULL OR applies_to = 'ucf') ORDER BY name, pattern")

    async def title_words(self) -> dict[str, str]:
        """Words title casing must not change (ucfcrimes_db's title_words table)."""
        return {row["word"]: row["written"] for row in await self._fetch("SELECT word, written FROM title_words")}
