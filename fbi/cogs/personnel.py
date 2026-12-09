"""Ranks, roster, divisions, certifications, agent profiles."""
import discord
from discord import app_commands
from discord.ext import commands, tasks

from .. import blueprint as bp
from ..core import (DB, apply_rank, audit, channel, embed, fmt_dur, is_boss, level, now, rank_of,
                    require_rank, role, upsert_panel)

RANK_CHOICES = [app_commands.Choice(name=f"{bp.RANK[k]['abbr']} — {bp.RANK[k]['name']}", value=k) for k in bp.RANK_KEYS]
DIV_CHOICES = [app_commands.Choice(name=f"{d['short']} — {d['name']}", value=k) for k, d in bp.DIVISION.items()]
CERT_CHOICES = [app_commands.Choice(name=n, value=k) for k, n in bp.CERTS]


async def can_set(actor: discord.Member, target: discord.Member, new_key):
    """Returns an error string, or None if actor may move target to new_key."""
    if target.bot:
        return "Bots don't hold rank."
    if is_boss(actor):
        return None
    if actor.id == target.id:
        return "You can't change your own rank."
    mine, theirs = level(await rank_of(actor)), level(await rank_of(target))
    if mine < level("sac"):
        return "Only **Special Agent in Charge** and above can change ranks."
    if theirs >= mine:
        return "You can only manage agents below your own rank."
    if new_key and level(new_key) >= mine:
        return "You can only promote up to one rank below your own."
    return None


async def change_rank(inter, member, new_key, reason, verb):
    err = await can_set(inter.user, member, new_key)
    if err:
        return await inter.response.send_message(embed=embed("Not allowed", err, "danger"), ephemeral=True)
    await inter.response.defer(ephemeral=True)
    old = await rank_of(member)
    await apply_rank(member, new_key)
    await DB.run("INSERT INTO rank_log(target_id,by_id,old,new,reason,ts) VALUES(?,?,?,?,?,?)",
                 member.id, inter.user.id, old, new_key, reason, now())
    old_n = bp.RANK[old]["name"] if old else "—"
    new_n = bp.RANK[new_key]["name"] if new_key else "Removed from the Bureau"
    color = "success" if level(new_key) > level(old) else "warning"
    e = embed(f"{verb}", f"{member.mention}\n**{old_n}** ➜ **{new_n}**", color)
    if new_key:
        e.add_field(name="Pay grade", value=bp.RANK[new_key]["grade"])
    e.add_field(name="Authorized by", value=inter.user.mention)
    e.add_field(name="Reason", value=reason or "—", inline=False)
    e.set_thumbnail(url=member.display_avatar.url)
    ch = await channel(inter.guild, "promotions")
    if ch:
        await ch.send(content=member.mention, embed=e)
    try:
        await member.send(embed=e)
    except discord.HTTPException:
        pass
    await inter.followup.send(embed=embed("Done", f"{member.mention} is now **{new_n}**.", "success"), ephemeral=True)
    cog = inter.client.get_cog("Personnel")
    if cog:
        await cog.refresh_roster(inter.guild)


class Personnel(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.roster_loop.start()

    def cog_unload(self):
        self.roster_loop.cancel()

    rank = app_commands.Group(name="rank", description="Bureau rank tools")

    @rank.command(name="set", description="Set an agent to any rank (SAC+).")
    @app_commands.choices(rank=RANK_CHOICES)
    async def rank_set(self, inter, member: discord.Member, rank: app_commands.Choice[str], reason: str = ""):
        await change_rank(inter, member, rank.value, reason, "Rank Change")

    @rank.command(name="promote", description="Promote an agent one rank (SAC+).")
    async def promote(self, inter, member: discord.Member, reason: str = ""):
        cur = await rank_of(member)
        if cur == bp.RANK_KEYS[-1]:
            return await inter.response.send_message("They're already the Director.", ephemeral=True)
        await change_rank(inter, member, bp.RANK_KEYS[level(cur) + 1], reason, "Promotion")

    @rank.command(name="demote", description="Demote an agent one rank (SAC+).")
    async def demote(self, inter, member: discord.Member, reason: str):
        cur = await rank_of(member)
        if cur is None or cur == bp.RANK_KEYS[0]:
            return await inter.response.send_message("They have no rank to demote. Use `/rank remove`.", ephemeral=True)
        await change_rank(inter, member, bp.RANK_KEYS[level(cur) - 1], reason, "Demotion")

    @rank.command(name="remove", description="Remove an agent from the Bureau (SAC+).")
    async def remove(self, inter, member: discord.Member, reason: str):
        await change_rank(inter, member, None, reason, "Removed from the Bureau")

    @rank.command(name="history", description="See an agent's rank history.")
    async def history(self, inter, member: discord.Member):
        rows = await DB.all("SELECT * FROM rank_log WHERE target_id=? ORDER BY ts DESC LIMIT 15", member.id)
        lines = [f"<t:{int(r['ts'])}:d> {bp.RANK[r['old']]['abbr'] if r['old'] else '—'} ➜ "
                 f"**{bp.RANK[r['new']]['abbr'] if r['new'] else 'removed'}** by <@{r['by_id']}>" for r in rows]
        await inter.response.send_message(embed=embed(f"Rank history — {member.display_name}",
                                                      "\n".join(lines) or "No changes yet."), ephemeral=True)

    @app_commands.command(name="roster", description="Show the chain of command.")
    async def roster(self, inter):
        await inter.response.send_message(embeds=await self.roster_embeds(inter.guild), ephemeral=True)

    @app_commands.command(name="profile", description="An agent's Bureau file.")
    async def profile(self, inter, member: discord.Member | None = None):
        m = member or inter.user
        k = await rank_of(m)
        e = embed(f"Personnel File — {m.display_name}", None, "dark")
        e.set_thumbnail(url=m.display_avatar.url)
        e.add_field(name="Rank", value=f"{bp.RANK[k]['name']} ({bp.RANK[k]['abbr']})" if k else "Not Bureau personnel")
        if k:
            e.add_field(name="Pay grade", value=bp.RANK[k]["grade"])
        ids = await DB.get("roles", {})
        mine = {r.id for r in m.roles}
        divs = [d["short"] for key, d in bp.DIVISION.items() if ids.get(f"div_{key}") in mine]
        certs = [n for key, n in bp.CERTS if ids.get(f"cert_{key}") in mine]
        e.add_field(name="Divisions", value=", ".join(divs) or "—", inline=False)
        e.add_field(name="Certifications", value=", ".join(certs) or "—", inline=False)
        week = now() - 7 * 86400
        rows = await DB.all("SELECT start,end,break_total FROM shifts WHERE user_id=? AND start>?", m.id, week)
        secs = sum(((r["end"] or now()) - r["start"] - (r["break_total"] or 0)) for r in rows)
        e.add_field(name="Duty (7 days)", value=fmt_dur(secs))
        d = await DB.one("SELECT COUNT(*) c FROM discipline WHERE target_id=? AND active=1", m.id)
        e.add_field(name="Active discipline", value=str(d["c"]))
        await inter.response.send_message(embed=e, ephemeral=True)

    division = app_commands.Group(name="division", description="Division / unit assignments (SSA+)")

    @division.command(name="assign", description="Assign an agent to a division.")
    @app_commands.choices(division=DIV_CHOICES)
    @require_rank("ssa")
    async def div_assign(self, inter, member: discord.Member, division: app_commands.Choice[str]):
        await self._toggle(inter, member, f"div_{division.value}", True, bp.DIVISION[division.value]["name"])

    @division.command(name="remove", description="Remove an agent from a division.")
    @app_commands.choices(division=DIV_CHOICES)
    @require_rank("ssa")
    async def div_remove(self, inter, member: discord.Member, division: app_commands.Choice[str]):
        await self._toggle(inter, member, f"div_{division.value}", False, bp.DIVISION[division.value]["name"])

    cert = app_commands.Group(name="cert", description="Certifications (SSA+)")

    @cert.command(name="grant", description="Grant a certification.")
    @app_commands.choices(cert=CERT_CHOICES)
    @require_rank("ssa")
    async def cert_grant(self, inter, member: discord.Member, cert: app_commands.Choice[str]):
        if cert.value == "ts" and not await self._exec_ok(inter):
            return
        await self._toggle(inter, member, f"cert_{cert.value}", True, cert.name)

    @cert.command(name="revoke", description="Revoke a certification.")
    @app_commands.choices(cert=CERT_CHOICES)
    @require_rank("ssa")
    async def cert_revoke(self, inter, member: discord.Member, cert: app_commands.Choice[str]):
        if cert.value == "ts" and not await self._exec_ok(inter):
            return
        await self._toggle(inter, member, f"cert_{cert.value}", False, cert.name)

    async def _exec_ok(self, inter):
        if is_boss(inter.user) or level(await rank_of(inter.user)) >= level("ead"):
            return True
        await inter.response.send_message("Only Executive staff can grant TS/SCI clearance.", ephemeral=True)
        return False

    async def _toggle(self, inter, member, key, on, label):
        r = await role(inter.guild, key)
        if r is None:
            return await inter.response.send_message("Run `/setup` first.", ephemeral=True)
        if on:
            await member.add_roles(r, reason=f"by {inter.user}")
        else:
            await member.remove_roles(r, reason=f"by {inter.user}")
        verb = "added to" if on else "removed from"
        await audit(inter.guild, "Assignment", f"{member.mention} {verb} **{label}** by {inter.user.mention}")
        await inter.response.send_message(embed=embed("Updated", f"{member.mention} {verb} **{label}**.", "success"),
                                          ephemeral=True)

    # ── live chain of command ────────────────────────────────────────────
    async def roster_embeds(self, guild):
        ids = await DB.get("roles", {})
        e = embed("Chain of Command", f"**{bp.DEPT}** — {bp.CITY} Field Office", "gold")
        seen = set()
        total = 0
        for k in reversed(bp.RANK_KEYS):
            r = guild.get_role(ids.get(k, 0))
            people = [m for m in (r.members if r else []) if m.id not in seen and not m.bot]
            seen.update(m.id for m in people)
            total += len(people)
            val = ", ".join(m.mention for m in people)[:1000] if people else "*Vacant*"
            e.add_field(name=f"{bp.RANK[k]['abbr']} • {bp.RANK[k]['name']} ({len(people)})", value=val, inline=False)
        e.description += f"\n**{total}** sworn personnel"
        return [e]

    async def refresh_roster(self, guild, force=False):
        ch = await channel(guild, "chain")
        if not ch:
            return
        embeds = await self.roster_embeds(guild)
        sig = str([f.value for f in embeds[0].fields])
        if not force and sig == await DB.get("roster_sig"):
            return
        await upsert_panel(ch, "roster", embeds=embeds)
        await DB.set("roster_sig", sig)

    @tasks.loop(minutes=10)
    async def roster_loop(self):
        g = self.bot.guild()
        if g:
            await self.refresh_roster(g)

    @roster_loop.before_loop
    async def _wait(self):
        await self.bot.wait_until_ready()


async def setup(bot):
    await bot.add_cog(Personnel(bot))
