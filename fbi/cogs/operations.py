"""Field operations: case files (with real FBI classification numbers), BOLOs, briefings."""
import re

import discord
from discord import app_commands
from discord.ext import commands

from ..core import DB, channel, embed, has_rank, now, rank_of, require_rank, role

# Real FBI case classification numbers (the first part of a real case number, e.g. 91A-CW-0001)
CLASSIFICATIONS = {
    "7": "Kidnapping",
    "91": "Bank Robbery",
    "92": "Racketeering / Organized Crime",
    "245": "Drug Trafficking",
    "266": "Domestic Terrorism",
    "315": "International Terrorism",
    "288": "Computer Intrusion (Cyber)",
    "196": "Fraud",
    "56": "Public Corruption",
    "88": "Unlawful Flight to Avoid Prosecution",
}
CLASS_CHOICES = [app_commands.Choice(name=f"{k} — {v}", value=k) for k, v in CLASSIFICATIONS.items()]
STATUS_COLOR = {"open": 0xF39C12, "closed": 0x2ECC71, "cold": 0x7F8C8D}


def case_no(row):
    return f"{row['classification']}A-CW-{row['id']:04d}"


async def personnel_only(inter):
    if await rank_of(inter.user) or await has_rank(inter.user, "dir"):
        return True
    await inter.response.send_message("Bureau personnel only.", ephemeral=True)
    return False


class BoloClear(discord.ui.DynamicItem[discord.ui.Button], template=r"fbi:bolo:clear"):
    def __init__(self):
        super().__init__(discord.ui.Button(label="Mark Cleared", style=discord.ButtonStyle.success, emoji="✅",
                                           custom_id="fbi:bolo:clear"))

    @classmethod
    async def from_custom_id(cls, inter, item, match):
        return cls()

    async def callback(self, inter):
        if not await rank_of(inter.user) and not await has_rank(inter.user, "dir"):
            return await inter.response.send_message("Bureau personnel only.", ephemeral=True)
        e = inter.message.embeds[0]
        e.title = "CLEARED — " + (e.title or "").replace("🚨 ", "")
        e.colour = discord.Colour.green()
        e.add_field(name="Cleared by", value=f"{inter.user.mention} <t:{int(now())}:R>", inline=False)
        await inter.response.edit_message(embed=e, view=None)


class Operations(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        bot.add_dynamic_items(BoloClear)

    case = app_commands.Group(name="case", description="Bureau case files")

    @case.command(name="open", description="Open a new case file.")
    @app_commands.choices(classification=CLASS_CHOICES)
    async def open(self, inter, title: str, classification: app_commands.Choice[str], summary: str,
                   suspect: str = "Unknown"):
        if not await personnel_only(inter):
            return
        cid = await DB.run("INSERT INTO cases(title,classification,lead_id,status,summary,ts) VALUES(?,?,?,?,?,?)",
                           title, classification.value, inter.user.id, "open", summary, now())
        row = await DB.one("SELECT * FROM cases WHERE id=?", cid)
        e = embed(f"{case_no(row)} — {title}", summary, discord.Colour(STATUS_COLOR["open"]))
        e.add_field(name="Classification", value=f"{classification.value} — {CLASSIFICATIONS[classification.value]}")
        e.add_field(name="Case agent", value=inter.user.mention)
        e.add_field(name="Suspect(s)", value=suspect, inline=False)
        e.add_field(name="Status", value="OPEN")
        ch = await channel(inter.guild, "cases")
        if not ch:
            return await inter.response.send_message("Run `/setup` first.", ephemeral=True)
        msg = await ch.send(embed=e)
        th = await msg.create_thread(name=f"{case_no(row)} {title}"[:100], auto_archive_duration=10080)
        await th.send(f"Case file opened by {inter.user.mention}. Post evidence, notes and updates here.")
        await DB.run("UPDATE cases SET thread_id=? WHERE id=?", th.id, cid)
        await DB.set(f"case_msg:{cid}", [ch.id, msg.id])
        await inter.response.send_message(embed=embed("Case opened", f"**{case_no(row)}** → {th.mention}", "success"),
                                          ephemeral=True)

    async def _set_status(self, inter, case_id, status, note):
        row = await DB.one("SELECT * FROM cases WHERE id=?", case_id)
        if not row:
            return await inter.response.send_message("No such case.", ephemeral=True)
        if row["lead_id"] != inter.user.id and not await has_rank(inter.user, "ssa"):
            return await inter.response.send_message("Only the case agent or a supervisor can do that.", ephemeral=True)
        await DB.run("UPDATE cases SET status=?, closed=? WHERE id=?", status, now() if status != "open" else None, case_id)
        saved = await DB.get(f"case_msg:{case_id}")
        if saved:
            try:
                msg = await inter.guild.get_channel(saved[0]).fetch_message(saved[1])
                e = msg.embeds[0]
                e.colour = discord.Colour(STATUS_COLOR[status])
                label = {"open": "OPEN", "closed": "CLOSED", "cold": "COLD CASE"}[status]
                for i, f in enumerate(e.fields):
                    if f.name == "Status":
                        e.set_field_at(i, name="Status", value=f"{label}\n{note}"[:1000], inline=False)
                await msg.edit(embed=e)
            except (discord.HTTPException, AttributeError):
                pass
        th = inter.guild.get_thread(row["thread_id"] or 0)
        if th:
            await th.send(embed=embed(f"Case {status.upper()}", f"{note}\n— {inter.user.mention}"))
        await inter.response.send_message(f"{case_no(row)} marked **{status}**.", ephemeral=True)

    @case.command(name="close", description="Close a case with its outcome.")
    async def close(self, inter, case_id: int, outcome: str):
        await self._set_status(inter, case_id, "closed", outcome)

    @case.command(name="cold", description="Mark a case cold.")
    async def cold(self, inter, case_id: int, reason: str):
        await self._set_status(inter, case_id, "cold", reason)

    @case.command(name="reopen", description="Reopen a case.")
    async def reopen(self, inter, case_id: int, reason: str):
        await self._set_status(inter, case_id, "open", reason)

    @case.command(name="list", description="Open cases.")
    async def list_(self, inter):
        rows = await DB.all("SELECT * FROM cases WHERE status='open' ORDER BY ts DESC LIMIT 25")
        lines = [f"`#{r['id']}` **{case_no(r)}** {r['title']} — <@{r['lead_id']}>"
                 + (f" <#{r['thread_id']}>" if r["thread_id"] else "") for r in rows]
        await inter.response.send_message(embed=embed(f"Open cases ({len(rows)})", "\n".join(lines) or "No open cases."),
                                          ephemeral=True)

    @app_commands.command(name="bolo", description="Post a Be On the Lookout alert.")
    async def bolo(self, inter, subject: str, description: str, vehicle: str = "Unknown",
                   last_seen: str = "Unknown", armed: bool = False, image: discord.Attachment | None = None):
        if not await personnel_only(inter):
            return
        e = embed(f"BOLO — {subject}", description, "danger")
        e.add_field(name="Vehicle", value=vehicle)
        e.add_field(name="Last seen", value=last_seen)
        e.add_field(name="Armed & dangerous", value="YES" if armed else "No")
        e.add_field(name="Issued by", value=inter.user.mention)
        if image:
            e.set_image(url=image.url)
        ch = await channel(inter.guild, "bolo")
        if not ch:
            return await inter.response.send_message("Run `/setup` first.", ephemeral=True)
        view = discord.ui.View(timeout=None)
        view.add_item(BoloClear())
        on = await role(inter.guild, "onduty")
        await ch.send(content=on.mention if on else None, embed=e, view=view,
                      allowed_mentions=discord.AllowedMentions(roles=True))
        await inter.response.send_message("BOLO posted.", ephemeral=True)

    @app_commands.command(name="briefing", description="Post an operations briefing (SSA+).")
    @require_rank("ssa")
    async def briefing(self, inter, title: str, details: str, time: str = "Now", ping: bool = True):
        e = embed(f"Briefing — {title}", details, "dark")
        e.add_field(name="When", value=time)
        e.add_field(name="Briefed by", value=inter.user.mention)
        ch = await channel(inter.guild, "briefing")
        p = await role(inter.guild, "personnel")
        await ch.send(content=p.mention if (ping and p) else None, embed=e,
                      allowed_mentions=discord.AllowedMentions(roles=True))
        await inter.response.send_message("Briefing posted.", ephemeral=True)

    @app_commands.command(name="announce", description="Post a department announcement (SAC+).")
    @require_rank("sac")
    async def announce(self, inter, title: str, message: str, ping: bool = False):
        ch = await channel(inter.guild, "announcements")
        p = await role(inter.guild, "personnel")
        e = embed(f"{title}", message.replace("\\n", "\n"), "gold")
        e.set_author(name=inter.user.display_name, icon_url=inter.user.display_avatar.url)
        await ch.send(content=p.mention if (ping and p) else None, embed=e,
                      allowed_mentions=discord.AllowedMentions(roles=True))
        await inter.response.send_message("Announcement posted.", ephemeral=True)


async def setup(bot):
    await bot.add_cog(Operations(bot))
