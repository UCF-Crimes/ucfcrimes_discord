"""The UCF Crimes Discord bot: slash commands and the scheduled posts."""

from __future__ import annotations

import asyncio
import io
import logging
from datetime import datetime, time, timedelta
from typing import Literal

import discord
from discord import app_commands
from discord.ext import tasks

import maps
import posts
import text
from config import Settings
from db import Reader
from text import parse_search_date

logger = logging.getLogger("bot")


def previous_hour(now: datetime) -> tuple[str, str]:
    """(prefix matching the call tables' time text, label for posts) for the hour before now."""
    hour = now - timedelta(hours=1)
    return hour.strftime("%-m/%d/%Y %H"), hour.strftime("%-I %p, %a %b %-d").replace("AM", "a.m.").replace("PM", "p.m.")


class WrongChannel(app_commands.CheckFailure):
    """Raised by in_crime_channel; its message is shown to the user."""


def _file(png: bytes, name: str) -> discord.File:
    return discord.File(io.BytesIO(png), filename=name)


class CrimeBot(discord.Client):
    def __init__(self, settings: Settings) -> None:
        super().__init__(intents=discord.Intents.default())  # slash commands only: no message content
        self.settings = settings
        self.db = Reader(settings.database)
        self.tiles = maps.tile_provider(settings.carto_api_key)
        self.tree = app_commands.CommandTree(self)
        self.tree.on_error = self.on_command_error
        tz = settings.timezone
        self.daily_post = tasks.loop(time=settings.daily_post)(self.post_yesterday)
        self.hourly_post = tasks.loop(time=[time(h, settings.hourly_minute, tzinfo=tz) for h in range(24)])(self.post_last_hour)
        self.title_words_refresh = tasks.loop(minutes=10)(self.load_title_words)
        _register_commands(self)

    async def setup_hook(self) -> None:
        if not self.settings.carto_api_key:
            logger.warning("No CARTO_API_KEY; map tiles will be watermarked")
        await self.load_title_words()
        synced = await self.tree.sync()
        logger.info("Synced %d slash commands", len(synced))
        self.daily_post.start()
        self.hourly_post.start()
        self.title_words_refresh.start()

    async def load_title_words(self) -> None:
        """Reload the title-casing exceptions, so edits to title_words apply without a restart."""
        try:
            words = await self.db.title_words()
        except Exception:
            logger.warning("Could not load title_words; keeping the previous list", exc_info=True)
            return
        if words != text.current_title_words():
            text.set_title_words(words)
            logger.info("Loaded %d title words", len(words))

    async def on_ready(self) -> None:  # also runs after every reconnect
        logger.info("Logged in as %s, in %d servers", self.user, len(self.guilds))

    async def channel(self, channel_id: int) -> discord.abc.Messageable:
        return self.get_channel(channel_id) or await self.fetch_channel(channel_id)

    # ---- scheduled posts. An exception escaping a tasks.loop would stop it for good. ----

    async def post_yesterday(self) -> None:
        await self.wait_until_ready()
        day = datetime.now(self.settings.timezone).date() - timedelta(days=1)
        try:
            channel = await self.channel(self.settings.crime_channel_id)
            cases = await self.db.cases_reported_on(day)
            await channel.send(posts.day_heading(day, len(cases)))
            await self.send_cases(channel, cases)
            logger.info("Posted %d UCF reports for %s", len(cases), day)
        except Exception:
            logger.exception("Daily UCF post for %s failed", day)

    async def post_last_hour(self) -> None:
        await self.wait_until_ready()
        prefix, label = previous_hour(datetime.now(self.settings.timezone))
        for source, channel_id in (("orlando", self.settings.orlando_channel_id),
                                   ("orange", self.settings.orange_channel_id)):
            try:
                await self.post_hour(source, await self.channel(channel_id), prefix, label)
            except Exception:
                logger.exception("Hourly %s post for %s failed", source, label)

    async def post_hour(self, source: str, channel: discord.abc.Messageable, prefix: str, label: str) -> None:
        calls = await self.db.regional_calls(source, prefix)
        for embed in posts.hourly_embeds(source, label, calls):
            await channel.send(embed=embed)
        points = [(c["lat"], c["lng"]) for c in calls if c["lat"] is not None]
        if points:
            zoom = maps.hourly_zoom(source, points)
            png = await asyncio.to_thread(maps.heat_map, points, maps.HOURLY_CENTER, zoom, self.tiles)
            await channel.send(file=_file(png, f"{source}-heatmap.png"))
        logger.info("Posted %s hour %s: %d calls, %d mapped", source, label, len(calls), len(points))

    async def send_cases(self, channel: discord.abc.Messageable, cases: list[dict]) -> None:
        """Each case with its map, then an overview map of them all."""
        for case in cases:
            embed = posts.case_embed(case)
            if case["lat"] is None:
                await channel.send(embed=embed)
                continue
            png = await asyncio.to_thread(maps.case_map, case["lat"], case["lng"], self.tiles)
            embed.set_image(url="attachment://case.png")
            await channel.send(embed=embed, file=_file(png, "case.png"))
        points = [(c["lat"], c["lng"]) for c in cases if c["lat"] is not None]
        if len(points) > 1:
            png = await asyncio.to_thread(maps.cases_map, points, self.tiles)
            await channel.send(file=_file(png, "all-cases.png"))

    # ---- errors ----

    async def on_command_error(self, interaction: discord.Interaction, error: app_commands.AppCommandError) -> None:
        name = interaction.command.qualified_name if interaction.command else "unknown command"
        if isinstance(error, WrongChannel):
            message = str(error)
        elif isinstance(error, app_commands.CheckFailure):
            logger.warning("/%s refused for %s: %s", name, interaction.user, error)
            message = "You don't have permission to use this command."
        else:
            logger.error("/%s failed for %s", name, interaction.user, exc_info=getattr(error, "original", error))
            message = "Something went wrong running that command."
        try:
            if interaction.response.is_done():
                await interaction.followup.send(message, ephemeral=True)
            else:
                await interaction.response.send_message(message, ephemeral=True)
        except discord.HTTPException:
            logger.warning("Couldn't tell %s that /%s failed", interaction.user, name)

    async def on_app_command_completion(self, interaction: discord.Interaction, command) -> None:
        logger.info("/%s run by %s in %s", command.qualified_name, interaction.user,
                    interaction.guild.name if interaction.guild else "DMs")


def _register_commands(bot: CrimeBot) -> None:
    tree = bot.tree

    def in_crime_channel():
        async def predicate(interaction: discord.Interaction) -> bool:
            if interaction.channel_id == bot.settings.crime_channel_id:
                return True
            raise WrongChannel(f"Please use this command in <#{bot.settings.crime_channel_id}>.")
        return app_commands.check(predicate)

    @tree.command(description="Check the bot is up.")
    async def ping(interaction: discord.Interaction):
        await interaction.response.send_message(f"Pong! {round(bot.latency * 1000)} ms", ephemeral=True)

    @tree.command(name="help", description="What the bot's commands do.")
    async def help_command(interaction: discord.Interaction):
        await interaction.response.send_message(embed=posts.help_embed(), ephemeral=True)

    @tree.command(description="Find UCF crime reports by date, crime type, status, address or place.")
    @app_commands.describe(search="A date like 12/9/26, a crime type, a status, an address or a place; 'all' lists crime types")
    @in_crime_channel()
    async def crimes(interaction: discord.Interaction, search: str):
        search = search.strip()
        if search.lower() == "all":
            await interaction.response.defer()
            for embed in posts.title_count_embeds(await bot.db.title_counts()):
                await interaction.followup.send(embed=embed)
            return

        await interaction.response.defer()
        if (when := parse_search_date(search)) is not None:
            cases = await bot.db.cases_reported_on(when.date())
            heading = posts.day_heading(when.date(), len(cases))
        else:
            cases, heading = [], None
            for column in ("title", "disposition", "address", "place"):
                if cases := await bot.db.cases_where(column, search):
                    noun = {"title": "", "disposition": "with status ", "address": "at ", "place": "at "}[column]
                    heading = f"{len(cases)} report{'s' if len(cases) != 1 else ''} {noun}{search.title()}:"
                    break
            if not cases:
                await interaction.followup.send("No reports match that. Try a date (12/9/26), a crime type, "
                                                "a status, an address or a place from /locations.")
                return
        await interaction.followup.send(heading)
        await bot.send_cases(interaction.channel, cases)

    @tree.command(description="Known places and their addresses.")
    @in_crime_channel()
    async def locations(interaction: discord.Interaction):
        embeds = posts.location_embeds(await bot.db.named_places())
        await interaction.response.send_message(embed=embeds[0])
        for embed in embeds[1:]:
            await interaction.followup.send(embed=embed)

    @tree.command(description="Heatmap of every report on a UCF campus.")
    async def heatmap(interaction: discord.Interaction, campus: Literal["Main", "Downtown", "Rosen"]):
        await interaction.response.defer(thinking=True)
        points = await bot.db.campus_points()
        png = await asyncio.to_thread(maps.heat_map, points, maps.CAMPUSES[campus], maps.CAMPUS_ZOOM, bot.tiles)
        await interaction.followup.send(f"Reports around the {campus} campus", file=_file(png, f"{campus.lower()}-heatmap.png"))

    @tree.command(description="List the servers the bot is in (admins only).")
    @app_commands.default_permissions(administrator=True)
    @app_commands.checks.has_permissions(administrator=True)
    async def servers(interaction: discord.Interaction):
        names = "\n".join(sorted(guild.name for guild in bot.guilds)) or "None"
        await interaction.response.send_message(names[:2000], ephemeral=True)
