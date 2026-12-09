"""Shared helpers: env, database, embeds, role lookup, rank math, permission checks."""
import json
import os
import sys
import time
from pathlib import Path

import aiosqlite
import discord

from . import blueprint as bp

for _s in (sys.stdout, sys.stderr):  # Windows consoles default to cp1252 and crash on emoji
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

ROOT = Path(__file__).resolve().parent.parent
ASSETS = ROOT / "assets"
DATA = ROOT / "data"
DATA.mkdir(exist_ok=True)

NAVY = discord.Colour(0x0B1F3A)
GOLD = discord.Colour(0xF4C542)
COLORS = {"primary": 0x1F4E8C, "gold": 0xF4C542, "success": 0x2ECC71, "warning": 0xF39C12,
          "danger": 0xE74C3C, "dark": 0x0B1F3A}
BRAND = {"icon": None}


def load_env():
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"'))


def embed(title=None, desc=None, color="primary"):
    col = discord.Colour(COLORS[color]) if isinstance(color, str) else color
    e = discord.Embed(title=title, description=desc, colour=col)
    e.set_footer(text=f"{bp.DEPT} • {bp.CITY} Field Office", icon_url=BRAND["icon"])
    e.timestamp = discord.utils.utcnow()
    return e


def asset(name):
    p = ASSETS / f"{name}.png"
    if not p.exists():
        return None, None
    return discord.File(p, filename=f"{name}.png"), f"attachment://{name}.png"


def now():
    return time.time()


def fmt_dur(seconds):
    seconds = int(seconds)
    h, rem = divmod(seconds, 3600)
    m = rem // 60
    return f"{h}h {m:02d}m" if h else f"{m}m"


# ── Database ───────────────────────────────────────────────────────────────
SCHEMA = """
CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT);
CREATE TABLE IF NOT EXISTS shifts (id INTEGER PRIMARY KEY, user_id INTEGER, start REAL, end REAL,
    break_total REAL DEFAULT 0, break_start REAL);
CREATE TABLE IF NOT EXISTS rank_log (id INTEGER PRIMARY KEY, target_id INTEGER, by_id INTEGER,
    old TEXT, new TEXT, reason TEXT, ts REAL);
CREATE TABLE IF NOT EXISTS discipline (id INTEGER PRIMARY KEY, target_id INTEGER, by_id INTEGER,
    kind TEXT, reason TEXT, ts REAL, active INTEGER DEFAULT 1);
CREATE TABLE IF NOT EXISTS loa (id INTEGER PRIMARY KEY, user_id INTEGER, start TEXT, end TEXT,
    reason TEXT, status TEXT, reviewer INTEGER, ts REAL);
CREATE TABLE IF NOT EXISTS cases (id INTEGER PRIMARY KEY, title TEXT, classification TEXT, lead_id INTEGER,
    status TEXT, summary TEXT, thread_id INTEGER, ts REAL, closed REAL);
CREATE TABLE IF NOT EXISTS applications (id INTEGER PRIMARY KEY, user_id INTEGER, answers TEXT,
    status TEXT, reviewer INTEGER, ts REAL);
"""


class DB:
    conn: aiosqlite.Connection = None

    @classmethod
    async def open(cls, path=None):
        if cls.conn is None:
            cls.conn = await aiosqlite.connect(path or DATA / "fbi.sqlite3")
            cls.conn.row_factory = aiosqlite.Row
            await cls.conn.executescript(SCHEMA)
            await cls.conn.commit()
        return cls.conn

    @classmethod
    async def close(cls):
        if cls.conn:
            await cls.conn.close()
            cls.conn = None

    @classmethod
    async def run(cls, sql, *args):
        cur = await cls.conn.execute(sql, args)
        await cls.conn.commit()
        return cur.lastrowid

    @classmethod
    async def all(cls, sql, *args):
        async with cls.conn.execute(sql, args) as cur:
            return [dict(r) for r in await cur.fetchall()]

    @classmethod
    async def one(cls, sql, *args):
        rows = await cls.all(sql, *args)
        return rows[0] if rows else None

    @classmethod
    async def get(cls, k, default=None):
        r = await cls.one("SELECT v FROM kv WHERE k=?", k)
        return json.loads(r["v"]) if r else default

    @classmethod
    async def set(cls, k, v):
        await cls.run("INSERT INTO kv(k,v) VALUES(?,?) ON CONFLICT(k) DO UPDATE SET v=excluded.v", k, json.dumps(v))


# ── Roles / channels ───────────────────────────────────────────────────────
async def role(guild: discord.Guild, key: str):
    ids = await DB.get("roles", {})
    r = guild.get_role(ids.get(key, 0))
    if r is None:
        r = discord.utils.get(guild.roles, name=bp.ROLE_BY_KEY[key]["name"])
    return r


async def channel(guild: discord.Guild, key: str):
    ids = await DB.get("channels", {})
    return guild.get_channel(ids.get(key, 0))


async def rank_of(member: discord.Member):
    """Highest blueprint rank key the member holds, or None."""
    ids = await DB.get("roles", {})
    have = {r.id for r in member.roles}
    best = None
    for k in bp.RANK_KEYS:
        rid = ids.get(k)
        if (rid and rid in have) or (not rid and discord.utils.get(member.roles, name=bp.RANK[k]["name"])):
            best = k
    return best


def level(rank_key):
    return -1 if rank_key is None else bp.RANK[rank_key]["level"]


def is_boss(member: discord.Member):
    return member.guild.owner_id == member.id or member.guild_permissions.administrator


async def has_rank(member: discord.Member, min_key: str):
    return is_boss(member) or level(await rank_of(member)) >= level(min_key)


def require_rank(min_key: str):
    """app_commands check: member must hold min_key or higher (owner/admins always pass)."""
    async def pred(inter: discord.Interaction):
        if isinstance(inter.user, discord.Member) and await has_rank(inter.user, min_key):
            return True
        await inter.response.send_message(embed=embed(
            "Access denied", f"This requires **{bp.RANK[min_key]['name']}** or higher.", "danger"), ephemeral=True)
        return False
    return discord.app_commands.check(pred)


async def audit(guild, title, desc, color="primary"):
    ch = await channel(guild, "audit")
    if ch:
        try:
            await ch.send(embed=embed(title, desc, color))
        except discord.HTTPException:
            pass


async def upsert_panel(ch, key, *, embeds, view=None, file=None):
    """Post a panel once; later runs edit the same message instead of posting again."""
    saved = await DB.get(f"panel:{key}")
    if saved and saved.get("channel") == ch.id:
        try:
            msg = await ch.fetch_message(saved["message"])
            await msg.edit(embeds=embeds, view=view, attachments=[file] if file else [])
            return msg
        except discord.HTTPException:
            pass
    msg = await ch.send(embeds=embeds, view=view, file=file) if file else await ch.send(embeds=embeds, view=view)
    await DB.set(f"panel:{key}", {"channel": ch.id, "message": msg.id})
    return msg


async def apply_rank(member: discord.Member, new_key: str | None):
    """Swap rank roles + access groups + personnel role, and set the nickname prefix."""
    guild = member.guild
    rank_roles = [await role(guild, k) for k in bp.RANK_KEYS]
    groups = {k: await role(guild, k) for k in ("g_exec", "g_cmd", "g_sup")}
    personnel = await role(guild, "personnel")
    applicant = await role(guild, "applicant")
    remove = [r for r in rank_roles + list(groups.values()) + [applicant] if r and r in member.roles]
    add = []
    if new_key:
        add.append(await role(guild, new_key))
        add += [groups[g] for g in bp.GROUP_OF_TIER[bp.RANK[new_key]["tier"]]]
        add.append(personnel)
    elif personnel in member.roles:
        remove.append(personnel)
    add = [r for r in add if r]
    remove = [r for r in remove if r not in add]
    reason = f"Rank set to {bp.RANK[new_key]['name'] if new_key else 'none'}"
    if remove:
        await member.remove_roles(*remove, reason=reason)
    if add:
        await member.add_roles(*[r for r in add if r not in member.roles], reason=reason)
    await set_prefix(member, bp.RANK[new_key]["abbr"] if new_key else None)


def strip_prefix(name: str):
    for k in bp.RANK_KEYS:
        p = bp.RANK[k]["abbr"] + " "
        if name.startswith(p):
            return name[len(p):]
    return name


async def set_prefix(member: discord.Member, abbr):
    base = strip_prefix(member.display_name)
    nick = f"{abbr} {base}"[:32] if abbr else base
    if nick == member.display_name:
        return
    try:
        await member.edit(nick=nick, reason="Rank prefix")
    except discord.HTTPException:
        pass  # owner / higher role than the bot: Discord won't allow it
