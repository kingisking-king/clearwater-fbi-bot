"""Duty clock: panel buttons + /duty commands, On Duty role, weekly hours."""
import discord
from discord import app_commands
from discord.ext import commands

from ..core import DB, audit, embed, fmt_dur, now, rank_of, require_rank, role


async def open_shift(uid):
    return await DB.one("SELECT * FROM shifts WHERE user_id=? AND end IS NULL", uid)


def worked(s, t=None):
    t = t or now()
    brk = (s["break_total"] or 0) + ((t - s["break_start"]) if s["break_start"] else 0)
    return (s["end"] or t) - s["start"] - brk


async def clock(member: discord.Member, action: str):
    """Returns (title, text, color)."""
    s = await open_shift(member.id)
    on = await role(member.guild, "onduty")
    if action == "in":
        if await rank_of(member) is None:
            return "Not Bureau personnel", "You need an FBI rank to clock in.", "danger"
        susp = await role(member.guild, "suspended")
        if susp and susp in member.roles:
            return "Suspended", "Suspended agents can't go on duty.", "danger"
        if s:
            return "Already on duty", f"Clocked in <t:{int(s['start'])}:R>.", "warning"
        await DB.run("INSERT INTO shifts(user_id,start) VALUES(?,?)", member.id, now())
        if on:
            await member.add_roles(on, reason="Clocked in")
        return "Clocked in", f"{member.mention} is on duty. Stay safe out there.", "success"
    if not s:
        return "Not on duty", "You aren't clocked in.", "warning"
    if action == "break":
        if s["break_start"]:
            await DB.run("UPDATE shifts SET break_total=break_total+?, break_start=NULL WHERE id=?",
                         now() - s["break_start"], s["id"])
            return "Back from break", "Break ended.", "success"
        await DB.run("UPDATE shifts SET break_start=? WHERE id=?", now(), s["id"])
        return "On break", "Press **Break** again when you're back.", "warning"
    t = now()
    if s["break_start"]:
        await DB.run("UPDATE shifts SET break_total=break_total+?, break_start=NULL WHERE id=?", t - s["break_start"], s["id"])
        s = await open_shift(member.id)
    await DB.run("UPDATE shifts SET end=? WHERE id=?", t, s["id"])
    if on:
        await member.remove_roles(on, reason="Clocked out")
    return "Clocked out", f"Shift length: **{fmt_dur(worked(s, t))}**", "primary"


async def week_hours(uid):
    rows = await DB.all("SELECT * FROM shifts WHERE user_id=? AND start>?", uid, now() - 7 * 86400)
    return sum(worked(r) for r in rows)


class DutyView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    async def _do(self, inter, action):
        title, text, color = await clock(inter.user, action)
        await inter.response.send_message(embed=embed(title, text, color), ephemeral=True)

    @discord.ui.button(label="Clock In", style=discord.ButtonStyle.success, emoji="🟢", custom_id="fbi:duty:in")
    async def b_in(self, inter, _):
        await self._do(inter, "in")

    @discord.ui.button(label="Break", style=discord.ButtonStyle.secondary, emoji="⏸️", custom_id="fbi:duty:break")
    async def b_break(self, inter, _):
        await self._do(inter, "break")

    @discord.ui.button(label="Clock Out", style=discord.ButtonStyle.danger, emoji="🔴", custom_id="fbi:duty:out")
    async def b_out(self, inter, _):
        await self._do(inter, "out")

    @discord.ui.button(label="My Hours", style=discord.ButtonStyle.primary, emoji="📊", custom_id="fbi:duty:me")
    async def b_me(self, inter, _):
        s = await open_shift(inter.user.id)
        txt = f"**This week:** {fmt_dur(await week_hours(inter.user.id))}"
        if s:
            txt += f"\n**Current shift:** {fmt_dur(worked(s))}" + (" (on break)" if s["break_start"] else "")
        await inter.response.send_message(embed=embed("Your duty time", txt), ephemeral=True)


class Duty(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        bot.add_view(DutyView())

    duty = app_commands.Group(name="duty", description="Duty clock")

    @duty.command(name="in", description="Clock in.")
    async def d_in(self, inter):
        t, x, c = await clock(inter.user, "in")
        await inter.response.send_message(embed=embed(t, x, c), ephemeral=True)

    @duty.command(name="break", description="Start or end a break.")
    async def d_break(self, inter):
        t, x, c = await clock(inter.user, "break")
        await inter.response.send_message(embed=embed(t, x, c), ephemeral=True)

    @duty.command(name="out", description="Clock out.")
    async def d_out(self, inter):
        t, x, c = await clock(inter.user, "out")
        await inter.response.send_message(embed=embed(t, x, c), ephemeral=True)

    @duty.command(name="active", description="Who's on duty right now.")
    async def active(self, inter):
        rows = await DB.all("SELECT * FROM shifts WHERE end IS NULL ORDER BY start")
        lines = [f"<@{r['user_id']}> — {fmt_dur(worked(r))}{' (break)' if r['break_start'] else ''}" for r in rows]
        await inter.response.send_message(embed=embed(f"On duty ({len(rows)})", "\n".join(lines) or "Nobody."),
                                          ephemeral=True)

    @duty.command(name="leaderboard", description="Most duty time in the last 7 days.")
    async def leaderboard(self, inter):
        rows = await DB.all("SELECT * FROM shifts WHERE start>?", now() - 7 * 86400)
        tot = {}
        for r in rows:
            tot[r["user_id"]] = tot.get(r["user_id"], 0) + worked(r)
        top = sorted(tot.items(), key=lambda x: -x[1])[:15]
        medals = ["🥇", "🥈", "🥉"]
        lines = [f"{medals[i] if i < 3 else f'`{i + 1}.`'} <@{u}> — **{fmt_dur(s)}**" for i, (u, s) in enumerate(top)]
        await inter.response.send_message(embed=embed("Duty leaderboard — 7 days", "\n".join(lines) or "No shifts yet.", "gold"))

    @duty.command(name="activity", description="Agents under a minimum of weekly hours (SSA+).")
    @require_rank("ssa")
    async def activity(self, inter, minimum_hours: float = 2.0):
        await inter.response.defer(ephemeral=True)
        personnel = await role(inter.guild, "personnel")
        loa = await role(inter.guild, "loa")
        low = []
        for m in (personnel.members if personnel else []):
            if loa and loa in m.roles:
                continue
            h = await week_hours(m.id) / 3600
            if h < minimum_hours:
                low.append((h, m))
        low.sort(key=lambda x: x[0])
        lines = [f"{m.mention} — {h:.1f}h" for h, m in low[:40]]
        await inter.followup.send(embed=embed(f"Under {minimum_hours:g}h this week ({len(low)})",
                                              "\n".join(lines) or "Everyone met the quota.", "warning"), ephemeral=True)

    @duty.command(name="forceout", description="Clock someone out (SSA+).")
    @require_rank("ssa")
    async def forceout(self, inter, member: discord.Member):
        t, x, c = await clock(member, "out")
        await audit(inter.guild, "Forced clock-out", f"{member.mention} by {inter.user.mention}: {x}")
        await inter.response.send_message(embed=embed(t, x, c), ephemeral=True)


async def setup(bot):
    await bot.add_cog(Duty(bot))
