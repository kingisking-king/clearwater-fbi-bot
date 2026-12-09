"""Runs /setup from the terminal:  python -m fbi.setup_cli"""
import asyncio
import os

import discord

from .core import DB, load_env
from .cogs.setup import build, post_panels


async def main():
    load_env()
    await DB.open()
    client = discord.Client(intents=discord.Intents.default())
    client.get_cog = lambda name: None

    @client.event
    async def on_ready():
        try:
            g = client.get_guild(int(os.environ["GUILD_ID"]))
            report = []
            await build(g, report)
            await post_panels(client, g)
            print("\n".join(report) or "updated in place")
        finally:
            await client.close()

    await client.start(os.environ["BOT_TOKEN"])
    await DB.close()


if __name__ == "__main__":
    asyncio.run(main())
