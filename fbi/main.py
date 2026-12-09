"""Runs the FBI department bot.   python -m fbi.main"""
import asyncio
import importlib
import logging
import os
import traceback

import discord
from discord import app_commands
from discord.ext import commands, tasks

from .core import BRAND, DB, embed, load_env

log = logging.getLogger("fbi")
COGS = ["setup", "personnel", "duty", "discipline", "loa", "applications", "operations"]


class BureauBot(commands.Bot):
    def __init__(self, members=True):
        intents = discord.Intents.default()
        intents.members = members
        super().__init__(command_prefix=commands.when_mentioned, intents=intents, help_command=None)

    @property
    def guild_id(self):
        return int(os.environ.get("GUILD_ID", "0") or 0)

    def guild(self):
        return self.get_guild(self.guild_id) if self.guild_id else (self.guilds[0] if self.guilds else None)

    async def setup_hook(self):
        for name in COGS:
            await importlib.import_module(f"fbi.cogs.{name}").setup(self)
        self.tree.on_error = self.on_app_error
        import hashlib, json
        sig = hashlib.sha1(json.dumps([c.to_dict(self.tree) for c in self.tree.get_commands()], sort_keys=True,
                                      default=str).encode()).hexdigest() + str(self.guild_id)
        if sig == await DB.get("cmd_sig"):
            log.info("commands unchanged, skipping sync")
        elif self.guild_id:
            g = discord.Object(self.guild_id)
            self.tree.copy_global_to(guild=g)
            synced = await self.tree.sync(guild=g)
            self.tree.clear_commands(guild=None)
            await self.tree.sync()
            await DB.set("cmd_sig", sig)
            log.info("synced %d commands to the server", len(synced))
        else:
            await self.tree.sync()
            await DB.set("cmd_sig", sig)
        self.presence_loop.start()

    async def on_ready(self):
        g = self.guild()
        BRAND["icon"] = g.icon.url if g and g.icon else self.user.display_avatar.url
        log.info("online as %s in %s", self.user, g)

    @tasks.loop(minutes=5)
    async def presence_loop(self):
        n = await DB.one("SELECT COUNT(*) c FROM shifts WHERE end IS NULL")
        txt = f"{n['c']} agent{'s' if n['c'] != 1 else ''} on duty • Clearwater"
        await self.change_presence(activity=discord.Activity(type=discord.ActivityType.watching, name=txt))

    @presence_loop.before_loop
    async def _wait(self):
        await self.wait_until_ready()

    async def on_app_error(self, inter: discord.Interaction, error):
        if isinstance(error, app_commands.CheckFailure):
            return
        traceback.print_exception(error)
        msg = embed("Something went wrong", f"```{str(getattr(error, 'original', error))[:900]}```", "danger")
        try:
            if inter.response.is_done():
                await inter.followup.send(embed=msg, ephemeral=True)
            else:
                await inter.response.send_message(embed=msg, ephemeral=True)
        except discord.HTTPException:
            pass


async def members_intent_on(token):
    """Ask Discord whether Server Members Intent is enabled, so we don't loop on a rejected login."""
    c = discord.Client(intents=discord.Intents.none())
    try:
        await c.login(token)
        f = (await c.application_info()).flags
        on = f.gateway_server_members or f.gateway_server_members_limited
    except Exception:
        on = True
    finally:
        await c.close()
    if not on:
        log.error("Server Members Intent is OFF (Developer Portal > Bot). Limited mode until you turn it on.")
    return on


async def amain():
    load_env()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    token = os.environ.get("BOT_TOKEN")
    if not token:
        raise SystemExit("No BOT_TOKEN in .env — copy .env.example to .env and paste your bot token.")
    await DB.open()
    bot = BureauBot()
    try:
        await bot.start(token)
    except discord.PrivilegedIntentsRequired:
        log.error("Server Members Intent is OFF in the Developer Portal (Bot tab). Running in limited mode: "
                  "roster, welcome messages and activity checks won't see members until you turn it on.")
        await bot.close()
        bot = BureauBot(members=False)
        await bot.start(token)
    finally:
        await bot.close()
        await DB.close()


if __name__ == "__main__":
    try:
        asyncio.run(amain())
    except KeyboardInterrupt:
        pass
