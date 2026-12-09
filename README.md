# Clearwater FBI — Discord bot + role design

## Start it (first time)
1. https://discord.com/developers/applications → **New Application** (name it e.g. "FBI Bureau Systems").
2. **Bot** tab → **Reset Token** → copy it. Turn on **Server Members Intent**.
3. **OAuth2 → URL Generator** → scopes `bot` + `applications.commands`, permission **Administrator** → open the link and add it to your FBI server.
4. Open `.env` in this folder and paste `BOT_TOKEN=` and `GUILD_ID=` (your server's ID).
5. In Server Settings → Roles, drag the bot's role to the **very top**.
6. Run `powershell -ExecutionPolicy Bypass -File install_24_7.ps1` (auto-start + auto-restart).
7. In Discord type **/setup**. It builds every role, channel and panel. Run it again any time — it updates instead of duplicating.

## Ranks (real FBI special-agent ladder, lowest → highest)
NAT New Agent Trainee (Academy) → PSA Probationary Special Agent (GS-10) → SA Special Agent (GS-11–13)
→ SrSA Senior Special Agent (GS-13) → SSA Supervisory Special Agent (GS-14) → ASAC (GS-15) → SAC (SES)
→ AD Assistant Director → EAD Executive Assistant Director → ADD Associate Deputy Director → DD Deputy Director → Director.

Who can do what: **SSA+** duty tools, LOA approval, discipline, divisions/certs, briefings •
**SAC+** promotions (only below their own rank), suspensions/terminations, applications, announcements •
**EAD+** TS/SCI clearance. The server owner and admins can do everything.

## Commands
`/setup` · `/rank set|promote|demote|remove|history` · `/roster` · `/profile` · `/division assign|remove` ·
`/cert grant|revoke` · `/duty in|break|out|active|leaderboard|activity|forceout` · `/loa request|return` ·
`/discipline issue|history|void|unsuspend` · `/case open|close|cold|reopen|list` · `/bolo` · `/briefing` · `/announce`

Panels: Apply button (join-the-bureau), Duty clock (duty-log), Leave request (leave-requests), live Chain of Command.

## 24/7
`install_24_7.ps1` keeps it running whenever your PC is on and logged in. For true 24/7 with the PC off,
host the folder on a server with the `Dockerfile` (set `BOT_TOKEN` and `GUILD_ID` there) and stop the PC copy.

## Change things
Everything lives in `fbi/blueprint.py` (names, colors, channels, handbook, application questions). Edit, restart, `/setup`.
`python -m fbi.art` redraws the badge/banners/role_design.png. `python selftest.py` runs offline checks.
