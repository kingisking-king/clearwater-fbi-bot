"""Join the Bureau: Apply button → modal → command review with Accept/Deny → NAT rank."""
import json
import re

import discord
from discord.ext import commands

from .. import blueprint as bp
from ..core import DB, apply_rank, channel, embed, has_rank, now, rank_of, role


class AppModal(discord.ui.Modal, title="FBI Application"):
    def __init__(self):
        super().__init__()
        self.inputs = {}
        for key, label, kind, req in bp.APP_QUESTIONS:
            ti = discord.ui.TextInput(label=label[:45], required=req, max_length=900 if kind == "long" else 100,
                                      style=discord.TextStyle.paragraph if kind == "long" else discord.TextStyle.short)
            self.inputs[key] = ti
            self.add_item(ti)

    async def on_submit(self, inter: discord.Interaction):
        answers = {k: str(v) for k, v in self.inputs.items()}
        aid = await DB.run("INSERT INTO applications(user_id,answers,status,ts) VALUES(?,?,?,?)",
                           inter.user.id, json.dumps(answers), "pending", now())
        e = embed(f"Application #{aid}", f"**Applicant:** {inter.user.mention} (`{inter.user}`)\n"
                  f"**Account created:** <t:{int(inter.user.created_at.timestamp())}:R>", "gold")
        for key, label, _, _ in bp.APP_QUESTIONS:
            e.add_field(name=label, value=answers[key][:1000] or "—", inline=False)
        e.set_thumbnail(url=inter.user.display_avatar.url)
        view = discord.ui.View(timeout=None)
        view.add_item(AppButton(aid, "accept"))
        view.add_item(AppButton(aid, "deny"))
        ch = await channel(inter.guild, "apps")
        if ch:
            await ch.send(embed=e, view=view)
        ap = await role(inter.guild, "applicant")
        if ap:
            await inter.user.add_roles(ap, reason="Applied")
        await inter.response.send_message(embed=embed("Application received", "Command staff will review it soon. "
                                                      "You'll get a DM with the result.", "success"), ephemeral=True)


class AppButton(discord.ui.DynamicItem[discord.ui.Button], template=r"fbi:app:(?P<act>accept|deny):(?P<id>\d+)"):
    def __init__(self, aid: int, act: str):
        self.aid, self.act = aid, act
        super().__init__(discord.ui.Button(
            label="Accept → Academy" if act == "accept" else "Deny",
            style=discord.ButtonStyle.success if act == "accept" else discord.ButtonStyle.danger,
            custom_id=f"fbi:app:{act}:{aid}"))

    @classmethod
    async def from_custom_id(cls, inter, item, match: re.Match):
        return cls(int(match["id"]), match["act"])

    async def callback(self, inter: discord.Interaction):
        if not await has_rank(inter.user, "sac"):
            return await inter.response.send_message("Command staff (SAC+) review applications.", ephemeral=True)
        r = await DB.one("SELECT * FROM applications WHERE id=?", self.aid)
        if not r or r["status"] != "pending":
            return await inter.response.send_message("Already reviewed.", ephemeral=True)
        status = "accepted" if self.act == "accept" else "denied"
        await DB.run("UPDATE applications SET status=?, reviewer=? WHERE id=?", status, inter.user.id, self.aid)
        m = inter.guild.get_member(r["user_id"])
        if m and status == "accepted":
            await apply_rank(m, "nat")
            await DB.run("INSERT INTO rank_log(target_id,by_id,old,new,reason,ts) VALUES(?,?,?,?,?,?)",
                         m.id, inter.user.id, None, "nat", f"Application #{self.aid}", now())
        elif m:
            ap = await role(inter.guild, "applicant")
            if ap and ap in m.roles:
                await m.remove_roles(ap)
        e = inter.message.embeds[0]
        e.colour = discord.Colour.green() if status == "accepted" else discord.Colour.red()
        e.add_field(name="Decision", value=f"**{status.title()}** by {inter.user.mention}", inline=False)
        await inter.response.edit_message(embed=e, view=None)
        if m:
            msg = (f"Congratulations — you've been accepted into the **{bp.DEPT}**! You start as a "
                   "**New Agent Trainee** at the Academy. Check the training channel for your first session."
                   if status == "accepted" else "Your FBI application was not accepted this time. You may reapply later.")
            try:
                await m.send(embed=embed(f"Application #{self.aid} {status}", msg,
                                         "success" if status == "accepted" else "danger"))
            except discord.HTTPException:
                pass


class JoinView(discord.ui.View):
    def __init__(self):
        super().__init__(timeout=None)

    @discord.ui.button(label="Apply", style=discord.ButtonStyle.success, emoji="📝", custom_id="fbi:app:open")
    async def apply(self, inter, _):
        if await rank_of(inter.user):
            return await inter.response.send_message("You're already Bureau personnel.", ephemeral=True)
        pend = await DB.one("SELECT id FROM applications WHERE user_id=? AND status='pending'", inter.user.id)
        if pend:
            return await inter.response.send_message(f"Application #{pend['id']} is still being reviewed.", ephemeral=True)
        await inter.response.send_modal(AppModal())


class Applications(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        bot.add_view(JoinView())
        bot.add_dynamic_items(AppButton)

    @commands.Cog.listener()
    async def on_member_join(self, member: discord.Member):
        if member.bot:
            r = await role(member.guild, "bots")
            if r:
                try:
                    await member.add_roles(r)
                except discord.HTTPException:
                    pass
            return
        ch = await channel(member.guild, "welcome")
        join = await channel(member.guild, "join")
        if ch:
            e = embed(None, f"Welcome {member.mention} to the **{bp.DEPT}**, {bp.CITY} Field Office."
                      + (f" Want a badge? Apply in {join.mention}." if join else ""), "dark")
            try:
                await ch.send(embed=e, delete_after=86400)
            except discord.HTTPException:
                pass


async def setup(bot):
    await bot.add_cog(Applications(bot))
