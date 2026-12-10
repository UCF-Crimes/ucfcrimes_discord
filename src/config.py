"""Settings from config.ini."""

from __future__ import annotations

import os
from configparser import ConfigParser
from dataclasses import dataclass
from datetime import time
from zoneinfo import ZoneInfo


@dataclass(frozen=True)
class Database:
    host: str
    port: int
    dbname: str
    user: str
    password: str

    def connect_kwargs(self) -> dict:
        return {"host": self.host, "port": self.port, "dbname": self.dbname, "user": self.user,
                "password": self.password, "connect_timeout": 10}


@dataclass(frozen=True)
class Settings:
    token: str
    crime_channel_id: int
    orlando_channel_id: int
    orange_channel_id: int
    daily_post: time          # when yesterday's UCF reports are posted
    hourly_minute: int        # minute past each hour for the Orlando PD / OCSO posts
    timezone: ZoneInfo
    database: Database
    carto_api_key: str


def load(path: str) -> Settings:
    config = ConfigParser(interpolation=None)
    if not config.read(path):
        raise FileNotFoundError(f"No config file at {path}")
    discord = config["DISCORD"]
    db = config["POSTGRESQL"]
    tz = ZoneInfo(discord.get("TIMEZONE", "America/New_York"))

    host = db.get("host", "127.0.0.1")
    port = db.getint("port", 5432)
    if ":" in host:  # "127.0.0.1:5436", as the other UCF Crimes jobs write it
        host, _, port_text = host.rpartition(":")
        port = int(port_text)

    return Settings(
        token=discord["TOKEN"],
        crime_channel_id=discord.getint("CRIME_CHANNEL_ID"),
        orlando_channel_id=discord.getint("ORLANDO_CHANNEL_ID"),
        orange_channel_id=discord.getint("ORANGE_CHANNEL_ID"),
        daily_post=time(discord.getint("UCF_HOUR", 0), discord.getint("UCF_MINUTE", 15), tzinfo=tz),
        hourly_minute=discord.getint("ORLANDO_MINUTE", 0),
        timezone=tz,
        database=Database(host=host, port=port, dbname=db["database"], user=db["user"], password=db.get("password", "")),
        carto_api_key=(os.environ.get("CARTO_API_KEY") or config.get("CARTO", "CARTO_API_KEY", fallback="")).strip(),
    )
