"""Run the UCF Crimes Discord bot:  uv run src [--config config.ini]"""

import argparse
import logging

import config
from bot import CrimeBot
from logging_setup import setup_logging


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", default="config.ini")
    options = parser.parse_args()
    setup_logging()
    settings = config.load(options.config)
    logging.getLogger("bot").info("Starting; daily UCF post at %s, Orlando PD / OCSO posts at :%02d",
                                  settings.daily_post.strftime("%H:%M"), settings.hourly_minute)
    # log_handler=None: discord.py logs through the handler setup_logging() configured.
    CrimeBot(settings).run(settings.token, log_handler=None)


if __name__ == "__main__":
    main()
