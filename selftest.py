"""Offline checks: every module imports, every slash command is valid for Discord, DB + rank logic work.
   python selftest.py"""
import asyncio
import os
import tempfile

import discord

from fbi import blueprint as bp
from fbi.core import DB, level
from fbi.main import COGS, BureauBot

ok = 0


def check(cond, msg):
    global ok
    assert cond, msg
    ok += 1


async def main():
    tmp = os.path.join(tempfile.mkdtemp(), "t.sqlite3")
    await DB.open(tmp)
    bot = BureauBot()
    import importlib
    for c in COGS:
        await importlib.import_module(f"fbi.cogs.{c}").setup(bot)
    bot.get_cog("Personnel").roster_loop.cancel()
    cmds = bot.tree.get_commands()
    names = sorted(c.name for c in cmds)
    print("commands:", names)
    check(len(cmds) <= 100, "too many top-level commands")
    for c in cmds:
        d = c.to_dict(bot.tree)
        check(len(d["description"]) <= 100, c.name)
        for o in d.get("options", []):
            check(len(o.get("description", "")) <= 100, f"{c.name}.{o['name']}")
            for sub in o.get("options", []) or []:
                check(len(sub.get("choices", [])) <= 25, f"{c.name}.{o['name']}.{sub['name']} choices")
    # roles / channels
    check(len(bp.ROLES) < 250, "role limit")
    check(all(len(r["name"]) <= 100 for r in bp.ROLES), "role name length")
    check(len({r["key"] for r in bp.ROLES}) == len(bp.ROLES), "duplicate role keys")
    keys = [i[0] for _, _, items in bp.CATEGORIES for i in items]
    check(len(set(keys)) == len(keys), "duplicate channel keys")
    for _, _, items in bp.CATEGORIES:
        for key, name, view, post in items:
            for spec in (view, post):
                for rk in bp.access_roles(spec):
                    check(rk in bp.ROLE_BY_KEY, f"{key}: unknown role {rk}")
        check(len(items) <= 50, "category size")
    check(bp.RANK_KEYS[0] == "nat" and bp.RANK_KEYS[-1] == "dir", "rank order")
    check(level("sac") > level("asac") > level("ssa") > level(None), "levels")
    for t, gs in bp.GROUP_OF_TIER.items():
        for g in gs:
            check(g in bp.ROLE_BY_KEY, g)
    # db + duty math
    from fbi.cogs.duty import worked
    await DB.run("INSERT INTO shifts(user_id,start,end,break_total) VALUES(1,0,3600,600)")
    s = await DB.one("SELECT * FROM shifts WHERE user_id=1")
    check(abs(worked(s) - 3000) < 1, "worked() math")
    await DB.set("x", {"a": 1})
    check((await DB.get("x"))["a"] == 1, "kv")
    from fbi.core import strip_prefix
    check(strip_prefix("SSA John") == "John" and strip_prefix("SrSA Bob") == "Bob" and strip_prefix("Sam") == "Sam", "prefix")
    from fbi.cogs.operations import case_no
    check(case_no({"classification": "91", "id": 7}) == "91A-CW-0007", "case number")
    await DB.close()
    print(f"{ok} checks passed")


asyncio.run(main())
