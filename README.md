# ucfcrimes_discord

The UCF Crimes Discord bot. It posts UCF Police crime reports and hourly Orlando PD / Orange County
Sheriff's Office call heatmaps, and answers slash commands. It only reads the database: the crime log
loader, regional importer and geocoder fill it.

Formerly part of the [UCF-Crimes](https://github.com/UCF-Crimes/UCF-Crimes) monolith, whose history
covers this code from 2023 on.

## What it posts

| When | Where | What |
|---|---|---|
| Daily, `UCF_HOUR:UCF_MINUTE` | crime channel | yesterday's UCF reports, each with a map, then a map of them all |
| Hourly, at `ORLANDO_MINUTE` | Orlando PD channel | the past hour's Orlando PD calls and a heatmap |
| Hourly, at `ORLANDO_MINUTE` | OCSO channel | the past hour's OCSO calls and a heatmap |

Times are in `TIMEZONE` (default `America/New_York`).

## Commands

| Command | What it does |
|---|---|
| `/crimes search` | reports for a date (`12/9/26`), crime type, status, address or place; `all` lists crime types. Crime channel only |
| `/heatmap campus` | heatmap of every report on the Main, Downtown or Rosen campus |
| `/locations` | known places and their addresses. Crime channel only |
| `/help`, `/ping` | |
| `/servers` | servers the bot is in; administrators only |

## Where the data comes from

| Table | Written by | Used for |
|---|---|---|
| `crimes` | the crime log loader | crime types for `/crimes all` |
| `ucf_crimes_geo`, `orlando_calls_geo`, `orange_calls_geo` (views) | [central-florida-geocoder](https://github.com/UCF-Crimes/central-florida-geocoder) | each record with its coordinates and location text |
| `places` | central-florida-geocoder | place names for `/locations` |
| `crime_emojis`, `emojis_for()` | [ucfcrimes_db](https://github.com/UCF-Crimes/ucfcrimes_db) | emojis after each crime title |
| `title_words` | ucfcrimes_db | words title casing keeps as written (UCFPD, McCulloch); reloaded every 10 minutes |

The bot never geocodes and has no location rules of its own: it reads the geocoder's views, which
decide the coordinates and the text to show (a place name, else the address). Renaming a place in
`places` shows in the bot's next post.

## Running it

```sh
cp config.example.ini config.ini     # Discord token, channel ids, database, CARTO key
uv sync
uv run src                           # or: uv run src --config /path/to/config.ini
uv run pytest
```

The database account only needs `SELECT` on `crimes`, the three views, `places`, `crime_emojis` and `title_words`. Logs go to stderr, at journal
priorities when run under systemd; `LOG_LEVEL=DEBUG` for more.

Map tiles are CARTO Voyager. Without `CARTO_API_KEY` they're stamped "API KEY REQUIRED".

## Layout

```
src/__main__.py   start-up
src/bot.py        commands and scheduled posts
src/db.py         the read-only queries
src/posts.py      embeds (no I/O)
src/maps.py       map images, rendered in memory
src/heatmap.py    heat layer for py-staticmaps (shared with the monolith; keep identical)
src/text.py       title casing, dates
src/logging_setup.py  shared across UCF Crimes repos; keep identical
```
