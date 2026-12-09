"""/setup — builds every role, channel and panel. Safe to run again: it updates in place."""
import logging

import discord
from discord import app_commands
from discord.ext import commands

from .. import blueprint as bp
from ..core import DB, asset, embed, is_boss, upsert_panel

log = logging.getLogger("fbi.setup")


def overwrites(guild, me, view, post, roles):
    def get(k):
        return roles.get(k)

    ow = {guild.default_role: discord.PermissionOverwrite(view_channel=(view == "all"), send_messages=False,
                                                          connect=(view == "all"), speak=False,
                                                          create_public_threads=False, create_private_threads=False)}
    for k in bp.access_roles(view):
        r = get(k)
        if r:
            can = post == view
            ow[r] = discord.PermissionOverwrite(view_channel=True, send_messages=can, connect=True, speak=can,
                                                send_messages_in_threads=True, create_public_threads=False,
                                                add_reactions=True, read_message_history=True)
    if post not in ("none", view):
        for k in bp.access_roles(post):
            r = get(k)
            if r:
                ow[r] = discord.PermissionOverwrite(view_channel=True, send_messages=True, connect=True, speak=True,
                                                    send_messages_in_threads=True)
    if post != "none" and roles.get("suspended"):
        ow[roles["suspended"]] = discord.PermissionOverwrite(send_messages=False, speak=False,
                                                             send_messages_in_threads=False)
    ow[me] = discord.PermissionOverwrite(view_channel=True, send_messages=True, embed_links=True, attach_files=True,
                                         manage_messages=True, manage_threads=True, create_public_threads=True,
                                         send_messages_in_threads=True, connect=True, read_message_history=True)
    return ow


async def build(guild: discord.Guild, report):
    me = guild.me
    # 1. roles
    ids = await DB.get("roles", {})
    roles = {}
    for spec in bp.ROLES:
        colour = discord.Colour(int(spec["color"].lstrip("#"), 16))
        kw = dict(name=spec["name"], colour=colour, hoist=spec.get("hoist", False), mentionable=spec["kind"] in ("rank", "division", "group"))
        r = guild.get_role(ids.get(spec["key"], 0)) or discord.utils.get(guild.roles, name=spec["name"])
        if r is None:
            r = await guild.create_role(reason="FBI setup", **kw)
            report.append(f"+ role {spec['name']}")
        elif r < me.top_role and (r.name, r.colour, r.hoist) != (kw["name"], colour, kw["hoist"]):
            await r.edit(reason="FBI setup", **kw)
        roles[spec["key"]] = r
    await DB.set("roles", {k: r.id for k, r in roles.items()})

    # stack our roles directly under the bot's own role, in blueprint order
    top = me.top_role.position
    movable = [roles[s["key"]] for s in bp.ROLES if roles[s["key"]] < me.top_role]
    try:
        await guild.edit_role_positions({r: max(1, top - 1 - i) for i, r in enumerate(movable)}, reason="FBI setup order")
    except discord.HTTPException as e:
        report.append(f"! couldn't reorder roles ({e.text}) — drag the bot's role to the top and run again")

    # bots get the systems role
    for m in guild.members:
        if m.bot and roles["bots"] not in m.roles and roles["bots"] < me.top_role:
            await m.add_roles(roles["bots"], reason="Bot")

    # 2. categories + channels
    chans = await DB.get("channels", {})
    for ckey, cname, items in bp.CATEGORIES:
        cat = guild.get_channel(chans.get(ckey, 0)) or discord.utils.get(guild.categories, name=cname)
        cat_view = items[0][2] if all(i[2] == items[0][2] for i in items) else "all"
        cat_ow = overwrites(guild, me, cat_view if not cat_view.startswith("div:") else "personnel", "none", roles)
        if cat is None:
            cat = await guild.create_category(cname, overwrites=cat_ow, reason="FBI setup")
            report.append(f"+ category {cname}")
        else:
            await cat.edit(name=cname, overwrites=cat_ow)
        chans[ckey] = cat.id
        for key, name, view, post in items:
            ow = overwrites(guild, me, view, post, roles)
            voice = key in bp.VOICE_KEYS
            ch = guild.get_channel(chans.get(key, 0))
            if ch is None:
                pool = guild.voice_channels if voice else guild.text_channels
                ch = discord.utils.get(pool, name=name)
            if ch is None:
                make = guild.create_voice_channel if voice else guild.create_text_channel
                ch = await make(name, category=cat, overwrites=ow, reason="FBI setup")
                report.append(f"+ #{name}")
            else:
                await ch.edit(name=name, category=cat, overwrites=ow)
            chans[key] = ch.id
    await DB.set("channels", chans)
    return roles, chans


async def post_panels(bot, guild: discord.Guild):
    from .applications import JoinView
    from .duty import DutyView
    from .loa import LoaPanel
    chans = await DB.get("channels", {})

    def ch(k):
        return guild.get_channel(chans.get(k, 0))

    f, url = asset("banner_welcome")
    e = embed(f"Welcome to the {bp.DEPT}", (
        f"**{bp.CITY} Field Office** • *{bp.MOTTO}*\n\n"
        "The Bureau investigates the crimes that are too big for anyone else in Clearwater: "
        "bank heists, kidnappings, organized crime, terrorism and cyber attacks.\n\n"
        f"Read {ch('handbook').mention}\nSee the {ch('chain').mention}\nApply in {ch('join').mention}"), "dark")
    if url:
        e.set_image(url=url)
    await upsert_panel(ch("welcome"), "welcome", embeds=[e], file=f)

    hb = embed("Bureau Handbook", "Every agent is expected to know this.", "primary")
    for title, body in bp.HANDBOOK:
        hb.add_field(name=title, value=body, inline=False)
    ranks = embed("Rank Structure", "Modeled on the real FBI special-agent career ladder.", "gold")
    for tier in reversed(bp.TIER_ORDER):
        lines = [f"`{bp.RANK[k]['abbr']:>4}` **{bp.RANK[k]['name']}** — {bp.RANK[k]['grade']}"
                 for k in reversed(bp.RANK_KEYS) if bp.RANK[k]["tier"] == tier]
        ranks.add_field(name=bp.TIER_TITLE[tier], value="\n".join(lines), inline=False)
    divs = embed("Divisions & Units", "\n".join(f"**{d['short']}** — {d['name']}" for d in bp.DIVISION.values()), "primary")
    await upsert_panel(ch("handbook"), "handbook", embeds=[hb, ranks, divs])

    f, url = asset("banner_join")
    e = embed("Join the Bureau", (
        "Think you have what it takes? Every agent starts at the **FBI Academy** as a "
        "**New Agent Trainee** and earns their badge.\n\n"
        "**Requirements**\n• Mature, active and respectful\n• Knows Clearwater RP rules\n• Microphone preferred\n\n"
        "Press **Apply** below. Command staff will review it."), "gold")
    if url:
        e.set_image(url=url)
    await upsert_panel(ch("join"), "join", embeds=[e], view=JoinView(), file=f)

    await upsert_panel(ch("duty"), "duty", embeds=[embed("Duty Clock", (
        "**Clock In** when you go on scene, **Break** to pause, **Clock Out** when you're done.\n"
        "Clocked-in agents get the On Duty role. Weekly hours are tracked for activity checks."), "primary")],
        view=DutyView())
    await upsert_panel(ch("loa"), "loa", embeds=[embed("Leave of Absence", (
        "Going to be inactive? Press the button and fill in your dates. A supervisor will approve or deny it."), "primary")],
        view=LoaPanel())
    roster = bot.get_cog("Personnel")
    if roster:
        await roster.refresh_roster(guild, force=True)


class Setup(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @app_commands.command(name="setup", description="Build or update every FBI role, channel and panel (owner/admin).")
    @app_commands.default_permissions(administrator=True)
    async def setup_cmd(self, inter: discord.Interaction):
        if not is_boss(inter.user):
            return await inter.response.send_message("Server owner or admins only.", ephemeral=True)
        await inter.response.send_message(embed=embed("Building the Bureau…", "Roles, channels, then panels. ~30 s.", "gold"),
                                          ephemeral=True)
        report = []
        await build(inter.guild, report)
        await post_panels(self.bot, inter.guild)
        new = "\n".join(report[:40]) or "Nothing new — everything updated in place."
        await inter.edit_original_response(embed=embed("Bureau ready", f"```diff\n{new}\n```", "success"))
        log.info("setup by %s: %d changes", inter.user, len(report))


async def setup(bot):
    await bot.add_cog(Setup(bot))
