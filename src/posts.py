"""Discord embeds for cases, calls and lists. No I/O, so it's all testable."""

from __future__ import annotations

from datetime import date
from typing import Iterable

import discord

from text import call_time, case_time, titlize

# Discord's limits: 25 fields and 6000 characters per embed, 256 per field name, 1024 per value.
MAX_FIELDS = 25
MAX_EMBED_CHARS = 5800  # some room for the title and footer

SOURCE_TITLES = {
    "orlando": ("Orlando PD calls", discord.Color.blue()),
    "orange": ("Orange County Sheriff's Office calls", discord.Color.orange()),
}


def _clip(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[: limit - 1] + "…"


def case_location(case: dict) -> str:
    # Names from the places table are already cased; a raw address from the crime log isn't.
    where = _location_text(case.get("place"))
    campus = titlize(case.get("campus"))
    return f"{where}, {campus}" if campus else where


def _location_text(text: str | None) -> str:
    return (titlize(text) if text and text.isupper() else text) or "Unknown location"


def case_embed(case: dict) -> discord.Embed:
    title = titlize(case.get("title")) or "Untitled report"
    description = "\n".join([
        f"**Where:** {case_location(case)}",
        f"**Case:** {case.get('case_id')}",
        f"**Reported:** {case_time(case.get('report_dt'))}",
        f"**Occurred:** {case_time(case.get('start_dt'))} – {case_time(case.get('end_dt'))}",
        f"**Status:** {(case.get('disposition') or 'unknown').title()}",
    ])
    embed = discord.Embed(title=_clip(f"{title} {case.get('emojis') or ''}".rstrip(), 256), description=description,
                          color=discord.Color.red())
    if case.get("lat") is None:
        embed.set_footer(text="Location not mapped")
    return embed


def day_heading(day: date, count: int) -> str:
    when = day.strftime("%A, %B %-d, %Y")
    if count == 0:
        return f"No crimes reported on {when}."
    return f"{count} crime{'s' if count != 1 else ''} reported on {when}:"


def paged_fields(title: str, color: discord.Color, fields: Iterable[tuple[str, str]],
                 empty: str = "Nothing to show.", footer: str | None = None) -> list[discord.Embed]:
    """Fields spread over as many embeds as Discord's limits need. Page numbers once there's more than one."""
    pages: list[list[tuple[str, str]]] = [[]]
    size = 0
    for name, value in fields:
        name, value = _clip(name or "-", 256), _clip(value or "-", 1024)
        if len(pages[-1]) == MAX_FIELDS or size + len(name) + len(value) > MAX_EMBED_CHARS:
            pages.append([])
            size = 0
        pages[-1].append((name, value))
        size += len(name) + len(value)

    embeds = []
    for number, page in enumerate(pages, 1):
        heading = title if len(pages) == 1 else f"{title} ({number}/{len(pages)})"
        embed = discord.Embed(title=heading, color=color, description=None if page else empty)
        for name, value in page:
            embed.add_field(name=name, value=value, inline=False)
        if footer and number == len(pages):
            embed.set_footer(text=footer)
        embeds.append(embed)
    return embeds


def hourly_embeds(source: str, hour_label: str, calls: list[dict]) -> list[discord.Embed]:
    name, color = SOURCE_TITLES[source]
    mapped = sum(call.get("lat") is not None for call in calls)
    fields = ((titlize(call.get("description")),
               f"{call_time(call.get('time'))} · {_location_text(call.get('place'))}")
              for call in calls)
    footer = f"{len(calls)} call{'s' if len(calls) != 1 else ''}, {mapped} on the map" if calls else None
    return paged_fields(f"{name}, {hour_label}", color, fields, empty="No calls this hour.", footer=footer)


def title_count_embeds(rows: list[dict]) -> list[discord.Embed]:
    return paged_fields("Crime types in the database", discord.Color.blue(),
                        ((titlize(r["title"]), f"{r['total']} report{'s' if r['total'] != 1 else ''}") for r in rows))


def location_embeds(places: list[dict]) -> list[discord.Embed]:
    return paged_fields("Known locations", discord.Color.blue(),
                        ((p["name"], titlize(p["pattern"])) for p in places))


def help_embed() -> discord.Embed:
    return discord.Embed(title="UCF Crimes commands", color=discord.Color.red(), description="\n".join([
        "**/crimes** `search` — reports for a date (`12/9/26`), crime type (`Theft`), status (`Closed`),",
        "address or place (`Garage A`). `all` lists every crime type.",
        "**/heatmap** `campus` — every report on the Main, Downtown or Rosen campus.",
        "**/locations** — known places and their addresses.",
        "**/ping** — check the bot is up.",
    ]))
