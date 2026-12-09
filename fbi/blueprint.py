"""Everything the department looks like: ranks, divisions, roles, channels.

Ranks follow the real FBI special-agent career ladder (lowest first). The pay grade is the
real federal grade for that post (GS = General Schedule, SES = Senior Executive Service).
Change names/colors here and run /setup again: it updates roles in place by key.
"""

DEPT = "Federal Bureau of Investigation"
SHORT = "FBI"
MOTTO = "Fidelity • Bravery • Integrity"
CITY = "Clearwater"

# key, name, abbreviation (nickname prefix), pay grade, color, tier
# tier: academy < agent < supervisor < command < executive
RANKS = [
    ("nat",  "New Agent Trainee",                     "NAT",  "GS-10 (Academy)", "#8A94A6", "academy"),
    ("psa",  "Probationary Special Agent",            "PSA",  "GS-10",           "#7FB3E8", "agent"),
    ("sa",   "Special Agent",                         "SA",   "GS-11 – GS-13",   "#4C9BF0", "agent"),
    ("srsa", "Senior Special Agent",                  "SrSA", "GS-13",           "#2F80ED", "agent"),
    ("ssa",  "Supervisory Special Agent",             "SSA",  "GS-14",           "#2BB3A3", "supervisor"),
    ("asac", "Assistant Special Agent in Charge",     "ASAC", "GS-15",           "#1E9E6A", "supervisor"),
    ("sac",  "Special Agent in Charge",               "SAC",  "SES",             "#6E56CF", "command"),
    ("ad",   "Assistant Director",                    "AD",   "SES",             "#9B59D0", "command"),
    ("ead",  "Executive Assistant Director",          "EAD",  "SES",             "#C0392B", "executive"),
    ("add",  "Associate Deputy Director",             "ADD",  "SES",             "#D35400", "executive"),
    ("dd",   "Deputy Director",                       "DD",   "SES",             "#E0A526", "executive"),
    ("dir",  "Director",                              "DIR",  "Presidential appointee", "#F4C542", "executive"),
]
RANK_KEYS = [r[0] for r in RANKS]
RANK = {r[0]: dict(key=r[0], name=r[1], abbr=r[2], grade=r[3], color=r[4], tier=r[5], level=i)
        for i, r in enumerate(RANKS)}
TIER_ORDER = ["academy", "agent", "supervisor", "command", "executive"]
TIER_TITLE = {
    "executive": "Executive Leadership",
    "command": "Headquarters & Field Office Command",
    "supervisor": "Supervisory Staff",
    "agent": "Special Agents",
    "academy": "FBI Academy — Quantico",
}


def ranks_from(key):
    """This rank and every rank above it."""
    return RANK_KEYS[RANK_KEYS.index(key):]


SUPERVISOR = ranks_from("ssa")   # can run duty/LOA/discipline/division tools
COMMAND = ranks_from("sac")      # can promote up to below their own rank, review applications
EXECUTIVE = ranks_from("ead")    # full department control

# Real FBI divisions / units. key, name, short, color, channel
DIVISIONS = [
    ("hrt",  "Hostage Rescue Team",                   "HRT",  "#B03A2E", "hrt-ops"),
    ("swat", "SWAT",                                  "SWAT", "#CD6155", "swat-ops"),
    ("cid",  "Criminal Investigative Division",       "CID",  "#2E86C1", "criminal-investigations"),
    ("ctd",  "Counterterrorism Division",             "CTD",  "#A04000", "counterterrorism"),
    ("cyber","Cyber Division",                        "CYD",  "#17A589", "cyber-division"),
    ("bau",  "Behavioral Analysis Unit",              "BAU",  "#7D3C98", "behavioral-analysis"),
    ("ert",  "Evidence Response Team",                "ERT",  "#B7950B", "evidence-response"),
    ("cnu",  "Crisis Negotiation Unit",               "CNU",  "#5D6D7E", "crisis-negotiation"),
    ("trd",  "Training Division",                     "TRD",  "#839192", "training-division"),
    ("opr",  "Office of Professional Responsibility", "OPR",  "#A9CCE3", "professional-responsibility"),
]
DIVISION = {d[0]: dict(key=d[0], name=d[1], short=d[2], color=d[3], channel=d[4]) for d in DIVISIONS}

CERTS = [
    ("fta",  "Field Training Agent"),
    ("fi",   "Firearms Instructor"),
    ("tdr",  "Tactical Driver"),
    ("air",  "Air Operations Pilot"),
    ("ts",   "TS/SCI Clearance"),
]

STATUS = [
    ("onduty",    "On Duty",          "#2ECC71"),
    ("loa",       "Leave of Absence", "#95A5A6"),
    ("suspended", "Suspended",         "#E74C3C"),
]


def sep(title):
    return f"━━━━ {title} ━━━━"


# Every role, top of the list first. kind: sep / rank / group / division / cert / status / base
ROLES = []
ROLES.append(dict(key="bots", name="Bureau Systems", color="#5865F2", hoist=True, kind="base"))
for tier in reversed(TIER_ORDER):
    ROLES.append(dict(key=f"sep_{tier}", name=sep(TIER_TITLE[tier]), color="#2B2D31", kind="sep"))
    for k in reversed(RANK_KEYS):
        r = RANK[k]
        if r["tier"] == tier:
            ROLES.append(dict(key=k, name=r["name"], color=r["color"], hoist=True, kind="rank"))
ROLES.append(dict(key="sep_access", name=sep("Access Groups"), color="#2B2D31", kind="sep"))
ROLES.append(dict(key="g_exec", name="FBI Executive Staff", color="#000000", kind="group"))
ROLES.append(dict(key="g_cmd", name="FBI Command Staff", color="#000000", kind="group"))
ROLES.append(dict(key="g_sup", name="FBI Supervisors", color="#000000", kind="group"))
ROLES.append(dict(key="personnel", name="FBI Personnel", color="#000000", kind="base"))
ROLES.append(dict(key="sep_div", name=sep("Divisions & Units"), color="#2B2D31", kind="sep"))
for d in DIVISIONS:
    ROLES.append(dict(key=f"div_{d[0]}", name=f"{d[1]} ({d[2]})", color=d[3], kind="division"))
ROLES.append(dict(key="sep_cert", name=sep("Certifications"), color="#2B2D31", kind="sep"))
for k, n in CERTS:
    ROLES.append(dict(key=f"cert_{k}", name=n, color="#000000", kind="cert"))
ROLES.append(dict(key="sep_status", name=sep("Status"), color="#2B2D31", kind="sep"))
for k, n, c in STATUS:
    ROLES.append(dict(key=k, name=n, color=c, kind="status"))
ROLES.append(dict(key="applicant", name="Bureau Applicant", color="#000000", kind="base"))
ROLE_BY_KEY = {r["key"]: r for r in ROLES}

GROUP_OF_TIER = {"executive": ["g_exec", "g_cmd", "g_sup"], "command": ["g_cmd", "g_sup"],
                 "supervisor": ["g_sup"], "agent": [], "academy": []}


# ── Channels ────────────────────────────────────────────────────────────────
# view: who can read. "all" = everyone, "personnel", "sup", "cmd", "exec", "div:<key>", "cert:ts"
# post: who can write (default same as view). "none" = read-only (bot posts there)
CATEGORIES = [
    ("cat_info", "BUREAU HEADQUARTERS", [
        ("welcome", "welcome", "all", "none"),
        ("announcements", "announcements", "all", "cmd"),
        ("handbook", "bureau-handbook", "all", "none"),
        ("chain", "chain-of-command", "all", "none"),
        ("join", "join-the-bureau", "all", "none"),
    ]),
    ("cat_personnel", "PERSONNEL", [
        ("duty", "duty-log", "personnel", "none"),
        ("loa", "leave-requests", "personnel", "none"),
        ("promotions", "promotions", "personnel", "none"),
        ("discipline", "discipline-log", "sup", "none"),
        ("apps", "application-review", "cmd", "none"),
    ]),
    ("cat_ops", "FIELD OPERATIONS", [
        ("briefing", "briefing-room", "personnel", "sup"),
        ("bolo", "bolo-board", "personnel", "none"),
        ("cases", "case-files", "personnel", "none"),
        ("reports", "field-reports", "personnel", "personnel"),
        ("ops_chat", "agent-chat", "personnel", "personnel"),
    ]),
    ("cat_div", "DIVISIONS & UNITS", [
        (f"div_{d[0]}", f"{d[4]}", f"div:{d[0]}", f"div:{d[0]}") for d in DIVISIONS
    ]),
    ("cat_academy", "FBI ACADEMY", [
        ("academy", "quantico-training", "personnel", "personnel"),
        ("training_req", "training-requests", "personnel", "personnel"),
    ]),
    ("cat_cmd", "COMMAND", [
        ("sup_chat", "supervisor-office", "sup", "sup"),
        ("cmd_chat", "command-office", "cmd", "cmd"),
        ("exec_chat", "directors-office", "exec", "exec"),
        ("classified", "classified-briefings", "cert:ts", "cert:ts"),
        ("audit", "bot-audit-log", "cmd", "none"),
    ]),
    ("cat_voice", "VOICE", [
        ("vc_brief", "Briefing Room", "personnel", "personnel"),
        ("vc_ops1", "Field Ops 1", "personnel", "personnel"),
        ("vc_ops2", "Field Ops 2", "personnel", "personnel"),
        ("vc_cmd", "Command Office", "cmd", "cmd"),
    ]),
]
VOICE_KEYS = {"vc_brief", "vc_ops1", "vc_ops2", "vc_cmd"}

ACCESS = {  # access keyword -> role keys that get it
    "personnel": ["personnel"],
    "sup": ["g_sup"],
    "cmd": ["g_cmd"],
    "exec": ["g_exec"],
    "cert:ts": ["cert_ts", "g_exec"],
}


def access_roles(spec):
    if spec in ("all", "none"):
        return []
    if spec.startswith("div:"):
        return [spec.replace("div:", "div_"), "g_sup"]
    return ACCESS[spec]


DISCIPLINE = [
    ("verbal", "Verbal Warning", "#F1C40F"),
    ("written", "Written Reprimand", "#E67E22"),
    ("strike", "Strike", "#E74C3C"),
    ("suspension", "Suspension", "#C0392B"),
    ("termination", "Termination", "#000000"),
]

APP_QUESTIONS = [
    ("roblox", "Roblox username", "short", True),
    ("age", "How old are you?", "short", True),
    ("why", "Why do you want to join the FBI?", "long", True),
    ("exp", "Law-enforcement RP experience", "long", True),
    ("scenario", "Suspect flees a bank robbery. What do you do?", "long", True),
]

HANDBOOK = [
    ("Mission", "Protect the people of Clearwater and uphold the Constitution. The Bureau handles "
                "major crimes: bank robbery, kidnapping, organized crime, terrorism and cyber crime. "
                "Routine traffic and patrol belong to local departments."),
    ("Chain of command", "Follow the ladder in #chain-of-command. Orders come from the highest-ranking agent "
                         "on scene. Field ranks run NAT → PSA → SA → SrSA → SSA → ASAC → SAC; headquarters runs AD → EAD → ADD → DD → Director."),
    ("On duty", "Clock in with the **Duty** panel before going on scene and clock out when you leave. "
                "Use your rank prefix in your callsign, e.g. `SA Smith`."),
    ("Conduct", "No FRP, no power-gaming, no abusing federal authority. Respect every department. "
                "Misconduct goes to the Office of Professional Responsibility (OPR)."),
    ("Discipline ladder", "Verbal Warning → Written Reprimand → Strike → Suspension → Termination. "
                          "3 active strikes = review for termination."),
    ("Leave", "Going inactive? File a request with `/loa request`. Inactivity without leave can lead to removal."),
]
