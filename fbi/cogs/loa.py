"""Leave of absence: modal request → supervisor Approve/Deny → LOA role."""
import re

import discord
from discord import app_commands
from discord.ext import commands

from ..core import DB, audit, channel, embed, has_rank, now, rank_of, role


class LoaModal(discord.ui.Modal, title="Leave of Absence Request"):
    start = discord.ui.TextInput(label="Start date", placeholder="e.g. Dec 10", max_length=40)
    end = discord.ui.TextInput(label="Return date", placeholder="e.g. Dec 20", max_length=40)
    reason = discord.ui.TextInput(label="Reason", style=discord.TextStyle.paragraph, max_length=500)

    async def on_submit(self, inter: discord.Interaction):
        if await rank_of(inter.user) is None:
            return await inter.response.send_message("Only Bureau personnel can request leave.", ephemeral=True)
        lid = await DB.run("INSERT INTO loa(user_id,start,end,reason,status,ts) VALUES(?,?,?,?,?,?)",
                           inter.user.id, str(self.start), str(self.end), str(self.reason), "pending", now())
        e = embed(f"Leave request #{lid}", f"**Agent:** {inter.user.mention}\n**From:** {self.start}\n"
                  f"**Until:** {self.end}\n**Reason:** {self.reason}", "warning")
        ch = await channel(inter.guild, "loa")
        view = discord.ui.View(timeout=None)
        view.add_item(LoaButton(lid, "approve"))
        view.add_item(LoaButton(lid, "deny"))
        if ch:
            await ch.send(embed=e, view=view)
        await inter.response.send_message(embed=embed("Submitted", "A supervisor will review your request.", "success"),
                                          ephemeral=True)


class LoaButton(discord.ui.DynamicItem[discord.ui.Button], template=r"fbi:loa:(?P<act>approve|deny):(?P<id>\d+)"):
    def __init__(self, lid: int, act: str):
        self.lid, self.act = lid, act
        super().__init__(discord.ui.Button(
            label="Approve" if act == "approve" else "Deny",
            style=discord.ButtonStyle.success if act == "approve" else discord.ButtonStyle.danger,
            custom_id=f"fbi:loa:{act}:{lid}"))

    @classmethod
    async def from_custom_id(cls, inter, item, match: re.Match):
        return cls(int(match["id"]), match["act"])

    async def callback(self, inter: discord.Interaction):
        if not await has_rank(inter.user, "ssa"):
            return await inter.response.send_message("Supervisors (SSA+) review leave.", ephemeral=True)
        r = await DB.one("SELECT * FROM loa WHERE id=?", self.lid)
        if not r or r["status"] != "pending":
            return await inter.response.send_message("Already handled.", ephemeral=True)
        status = "approved" if self.act == "approve" else "denied"
        await DB.run("UPDATE loa SET status=?, reviewer=? WHERE id=?", status, inter.user.id, self.lid)
        m = inter.guild.get_member(r["user_id"])
        if m and status == "approved":
            lr = await role(inter.guild, "loa")
            if lr:
                await m.add_roles(lr, reason=f"LOA #{self.lid}")
        e = inter.message.embeds[0]
        e.colour = discord.Colour.green() if status == "approved" else discord.Colour.red()
        e.add_field(name="Decision", value=f"**{status.title()}** by {inter.user.mention}")
        await inter.response.edit_message(embed=e, view=None)
        if m:
            try:
                await m.send(embed=embed(f"Leave request #{self.lid} {status}", f"Reviewed by {inter.user.display_name}.",
                                         "success" if status == "approved" else "danger"))
            except discord.HTTPException:
                pass


class LoaPanel(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Request Leave", style=discord.ButtonStyle.primary, emoji="🌙", custom_id="fbi:loa:open")
    async def open(self, inter, _):
        await inter.response.send_modal(LoaModal())


class Loa(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        bot.add_view(LoaPanel())
        bot.add_dynamic_items(LoaButton)

    loa = app_commands.Group(name="loa", description="Leave of absence")

    @loa.command(name="request", description="Request a leave of absence.")
    async def request(self, inter):
        await inter.response.send_modal(LoaModal())

    @loa.command(name="return", description="End your leave and come back to duty.")
    async def back(self, inter):
        lr = await role(inter.guild, "loa")
        if lr and lr in inter.user.roles:
            await inter.user.remove_roles(lr, reason="Returned from LOA")
        await DB.run("UPDATE loa SET status='ended' WHERE user_id=? AND status='approved'", inter.user.id)
        await audit(inter.guild, "Returned from leave", inter.user.mention)
        await inter.response.send_message(embed=embed("Welcome back", "Your LOA role was removed.", "success"), ephemeral=True)


async def setup(bot):
    await bot.add_cog(Loa(bot))
