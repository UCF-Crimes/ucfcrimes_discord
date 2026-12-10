"""Read-only queries. Coordinates come from the geocoder's *_locations tables."""

from __future__ import annotations

from datetime import date

import psycopg
from psycopg.rows import dict_row

from config import Database

# Coordinates and place names from the geocoder (ucf_locations). Until the geocoder places every
# campus lot and building, cases it couldn't place fall back to the coordinates stored on crimes.
_UCF_CASES = """
    SELECT c.case_id, c.title, c.disposition, c.campus, c.address, c.report_dt, c.start_dt, c.end_dt,
           COALESCE(l.place, c.place) AS place, l.display,
           COALESCE(l.lat, c.lat) AS lat, COALESCE(l.lng, c.lng) AS lng
    FROM crimes c
    LEFT JOIN ucf_locations l ON l.location = c.address
"""

_REGIONAL_CALLS = {
    "orlando": """
        SELECT r.incident, r.description, r.date AS time, r.location, l.display, l.lat, l.lng
        FROM orlando_crimes r LEFT JOIN orlando_locations l ON l.location = r.location
        WHERE r.date LIKE %s ORDER BY r.date
    """,
    "orange": """
        SELECT r.incident, r.description, r.entrytime AS time, r.location, l.display, l.lat, l.lng
        FROM orange_crimes r LEFT JOIN orange_locations l ON l.location = r.location
        WHERE r.entrytime LIKE %s ORDER BY r.entrytime
    """,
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
        return await self._fetch(_UCF_CASES + " WHERE c.report_dt::date = %s ORDER BY c.report_dt", (day,))

    async def cases_where(self, column: str, value: str) -> list[dict]:
        """Cases whose title, disposition, address or place equals value (case-insensitive)."""
        expression = {"title": "c.title", "disposition": "c.disposition", "address": "c.address",
                      "place": "COALESCE(l.place, c.place)"}[column]
        return await self._fetch(_UCF_CASES + f" WHERE upper({expression}) = upper(%s) ORDER BY c.report_dt", (value,))

    async def title_counts(self) -> list[dict]:
        return await self._fetch("SELECT COALESCE(title, '(no title)') AS title, count(*) AS total "
                                 "FROM crimes GROUP BY 1 ORDER BY 1")

    async def campus_points(self) -> list[tuple[float, float]]:
        rows = await self._fetch(
            "SELECT COALESCE(l.lat, c.lat) AS lat, COALESCE(l.lng, c.lng) AS lng FROM crimes c "
            "LEFT JOIN ucf_locations l ON l.location = c.address WHERE c.address <> %s", (CAMPUS_WIDE_ADDRESS,))
        return [(row["lat"], row["lng"]) for row in rows if row["lat"] is not None and row["lng"] is not None]

    async def regional_calls(self, source: str, hour_prefix: str) -> list[dict]:
        """Calls whose time text starts with hour_prefix, e.g. '12/10/2026 09'."""
        return await self._fetch(_REGIONAL_CALLS[source], (hour_prefix + "%",))
