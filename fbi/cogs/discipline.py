"""Discipline ladder (OPR): warnings → reprimands → strikes → suspension → termination."""
import discord
from discord import app_commands
from discord.ext import commands

from .. import blueprint as bp
from ..core import DB, apply_rank, channel, embed, is_boss, level, now, rank_of, require_rank, role

KINDS = {k: (n, c) for k, n, c in bp.DISCIPLINE}
CHOICES = [app_commands.Choice(name=n, value=k) for k, n, _ in bp.DISCIPLINE]


class Discipline(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    disc = app_commands.Group(name="discipline", description="Office of Professional Responsibility")

    @disc.command(name="issue", description="Issue discipline to an agent (SSA+; suspension/termination SAC+).")
    @app_commands.choices(action=CHOICES)
    @require_rank("ssa")
    async def issue(self, inter, member: discord.Member, action: app_commands.Choice[str], reason: str):
        k = action.value
        if not is_boss(inter.user):
            mine, theirs = level(await rank_of(inter.user)), level(await rank_of(member))
            if theirs >= mine:
                return await inter.response.send_message("You can only discipline agents below your rank.", ephemeral=True)
            if k in ("suspension", "termination") and mine < level("sac"):
                return await inter.response.send_message("Suspensions and terminations need **SAC** or higher.",
                                                         ephemeral=True)
        await inter.response.defer(ephemeral=True)
        cid = await DB.run("INSERT INTO discipline(target_id,by_id,kind,reason,ts) VALUES(?,?,?,?,?)",
                           member.id, inter.user.id, k, reason, now())
        name, color = KINDS[k]
        if k == "suspension":
            r = await role(inter.guild, "suspended")
            if r:
                await member.add_roles(r, reason=reason)
            on = await role(inter.guild, "onduty")
            if on and on in member.roles:
                await member.remove_roles(on)
            await DB.run("UPDATE shifts SET end=? WHERE user_id=? AND end IS NULL", now(), member.id)
        elif k == "termination":
            await apply_rank(member, None)
            for key in [f"div_{d}" for d in bp.DIVISION] + [f"cert_{c}" for c, _ in bp.CERTS] + ["onduty", "loa", "suspended"]:
                r = await role(inter.guild, key)
                if r and r in member.roles:
                    await member.remove_roles(r, reason="Terminated")
        strikes = (await DB.one("SELECT COUNT(*) c FROM discipline WHERE target_id=? AND kind='strike' AND active=1",
                                member.id))["c"]
        e = embed(f"{name} — Case #{cid}", f"**Agent:** {member.mention}\n**Issued by:** {inter.user.mention}\n"
                  f"**Reason:** {reason}", discord.Colour(int(color.lstrip('#'), 16)))
        e.add_field(name="Active strikes", value=f"{strikes}/3")
        e.set_thumbnail(url=member.display_avatar.url)
        ch = await channel(inter.guild, "discipline")
        if ch:
            await ch.send(embed=e)
        try:
            await member.send(embed=e)
        except discord.HTTPException:
            pass
        note = "\n⚠️ **3 active strikes — review for termination.**" if strikes >= 3 and k == "strike" else ""
        await inter.followup.send(embed=embed("Recorded", f"Case #{cid} logged.{note}", "success"), ephemeral=True)

    @disc.command(name="history", description="An agent's discipline record (SSA+).")
    @require_rank("ssa")
    async def history(self, inter, member: discord.Member):
        rows = await DB.all("SELECT * FROM discipline WHERE target_id=? ORDER BY ts DESC LIMIT 20", member.id)
        lines = [f"{'' if r['active'] else '~~'}`#{r['id']}` **{KINDS[r['kind']][0]}** <t:{int(r['ts'])}:d> — "
                 f"{r['reason'][:80]} (<@{r['by_id']}>){'' if r['active'] else '~~'}" for r in rows]
        await inter.response.send_message(embed=embed(f"Record — {member.display_name}", "\n".join(lines) or "Clean record."),
                                          ephemeral=True)

    @disc.command(name="void", description="Void (expunge) a discipline entry (SAC+).")
    @require_rank("sac")
    async def void(self, inter, case_id: int, reason: str):
        r = await DB.one("SELECT * FROM discipline WHERE id=?", case_id)
        if not r:
            return await inter.response.send_message("No such case.", ephemeral=True)
        await DB.run("UPDATE discipline SET active=0 WHERE id=?", case_id)
        if r["kind"] == "suspension":
            m = inter.guild.get_member(r["target_id"])
            s = await role(inter.guild, "suspended")
            if m and s:
                await m.remove_roles(s, reason="Suspension lifted")
        ch = await channel(inter.guild, "discipline")
        if ch:
            await ch.send(embed=embed(f"Case #{case_id} voided", f"By {inter.user.mention}: {reason}", "success"))
        await inter.response.send_message(f"Case #{case_id} voided.", ephemeral=True)

    @disc.command(name="unsuspend", description="Lift a suspension (SAC+).")
    @require_rank("sac")
    async def unsuspend(self, inter, member: discord.Member):
        s = await role(inter.guild, "suspended")
        if s:
            await member.remove_roles(s, reason=f"Lifted by {inter.user}")
        await DB.run("UPDATE discipline SET active=0 WHERE target_id=? AND kind='suspension'", member.id)
        ch = await channel(inter.guild, "discipline")
        if ch:
            await ch.send(embed=embed("Suspension lifted", f"{member.mention} by {inter.user.mention}", "success"))
        await inter.response.send_message("Done.", ephemeral=True)


async def setup(bot):
    await bot.add_cog(Discipline(bot))
