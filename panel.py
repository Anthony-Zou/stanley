"""Panel mode: a multi-person voice conversation.

Each persona lives in <vault>/Personas/<Name>/ :
  persona.md   frontmatter (name, label, look, voice_en, voice_zh) + who they are / how they think
  *.md         their own knowledge base (notes, excerpts, reports), searched separately with qmd

One Claude Haiku call per user turn writes the next round of the round-table as lines
"[Name] what they say". Lines stream in; each is spoken with that persona's voice and avatar.
Personas speak from their own position in society and build on each other. Saying a name ("let Capital answer") picks who speaks.
All turns go to the Daily note, labelled by speaker.
"""
from __future__ import annotations

import json
import re
import subprocess
import threading
from pathlib import Path

import compat
import stanley as S

PERSONAS = S.VAULT / "Personas"

# A round table of people from different walks of life. They are not there to argue with you:
# each shows how an event looks from where they stand, what they notice that others miss,
# and where they think it is heading.
DEFAULTS = {
    "Powerful": {
        "label": "Policy", "title": "Policy", "look": "vrm:Sakurada_Fumiriya.vrm", "voice_en": "Hugh", "voice_zh": "kokoro:zm_033|Han (Premium)",
        "active": True,
        "body": "Someone with power: a senior official who has drafted and implemented policy and sits close to "
                "decision makers. Reads events through political priorities, regulation, fiscal pressure, social "
                "stability, and the gap between what officials say and what they signal. Notices policy direction "
                "hidden in wording, timing, personnel moves and who is invited to the table.",
    },
    "Wealthy": {
        "label": "Capital", "title": "Capital", "look": "vrm:HairSample_Male.vrm", "voice_en": "Spencer", "voice_zh": "kokoro:zm_010|Rocko (Chinese (China mainland))",
        "active": True,
        "body": "Someone with money: a capital owner and investor who runs companies and a family office. Reads "
                "events through capital flows, asset prices, market structure, deals and lobbying. Notices who "
                "quietly benefits, where money moves before the news, and what big players are positioning for.",
    },
    "Scholar": {
        "label": "Academia", "title": "Academia", "look": "vrm:pixiv-sample.vrm", "voice_en": "Pippa", "voice_zh": "kokoro:zf_046|Tingting",
        "active": True,
        "body": "Someone with knowledge: a professor who studies economics, history and society. Reads events "
                "through long-term patterns, historical parallels, research and data, and the structural forces "
                "behind the headlines. Notices what the evidence really shows and which precedent this resembles.",
    },
    "OfficeWorker": {
        "label": "Worker", "title": "Worker", "look": "vrm:Sendagaya_Shino.vrm", "voice_en": "Lottie", "voice_zh": "Flo (Chinese (China mainland))",
        "active": False,
        "body": "An ordinary white-collar employee in a big city: salary, rent, mortgage, job security, overtime, "
                "kids' schooling. Notices the mood of the middle class and what people don't say out loud.",
    },
    "GigWorker": {
        "label": "Rider", "title": "Rider", "look": "vrm:Seed-san.vrm", "voice_en": "Lottie", "voice_zh": "Shelley (Chinese (China mainland))",
        "active": False,
        "body": "A delivery rider / gig worker from a small town. Reads events through daily income, platform "
                "rules and costs of living. Notices the first effects on the ground, long before the statistics.",
    },
    "Student": {
        "label": "Student", "title": "Student", "look": "vrm:Sendagaya_Shibu.vrm", "voice_en": "Zoey", "voice_zh": "Meijia",
        "active": False,
        "body": "A university student about to graduate, very online. Notices how young people really react and "
                "where attention and trends are shifting.",
    },
}


def ensure_defaults() -> None:
    """Create any missing default persona (never overwrites your edits)."""
    for name, p in DEFAULTS.items():
        d = PERSONAS / name
        if (d / "persona.md").exists():
            continue
        d.mkdir(parents=True, exist_ok=True)
        (d / "persona.md").write_text(
            "---\ntype: persona\ntags: [stanley, persona]\n"
            f"name: {name}\nlabel: {p['label']}\n" + (f"title: {p['title']}\n" if p.get("title") else "") + f"look: \"{p['look']}\"\n"
            f"voice_en: {p['voice_en']}\nvoice_zh: \"{p['voice_zh']}\"\nactive: {str(p.get('active', True)).lower()}\n---\n"
            f"# {name} · {p['label']}\n\n{p['body']}\n\n"
            "## Knowledge\nPut notes, excerpts and reports for this persona in this folder; "
            "they are searched when this persona speaks.\n", encoding="utf-8")
    readme = PERSONAS / "README.md"
    if not readme.exists():
        readme.write_text(
            "# Personas\n\nOne folder per persona. Copy a folder to add someone new, edit `persona.md` "
            "(who they are, how they think, `look` = avatar, `voice_en` = phonon voice, `voice_zh` = Chinese voices, first available wins (kokoro:zm_010|Han (Premium)), "
            "`active: false` to bench them). Drop their own notes / reports into their folder; that is "
            "their knowledge base.\n", encoding="utf-8")


def _fm(text: str) -> tuple[dict, str]:
    m = re.match(r"^---\n(.*?)\n---\n?(.*)$", text, re.S)
    if not m:
        return {}, text
    meta = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            meta[k.strip()] = v.strip().strip('"')
    return meta, m.group(2)


def load(include_inactive: bool = False) -> list[dict]:
    ensure_defaults()
    out = []
    for f in sorted(PERSONAS.glob("*/persona.md")):
        meta, body = _fm(f.read_text(encoding="utf-8"))
        active = meta.get("active", "true").lower() != "false"
        if not active and not include_inactive:
            continue
        name = meta.get("name") or f.parent.name
        out.append({"name": name, "label": meta.get("label", name), "title": meta.get("title", ""), "look": meta.get("look", "stanley"),
                    "voice_en": meta.get("voice_en", "Hugh"), "voice_zh": meta.get("voice_zh", "Tingting"),
                    "about": body.split("## Knowledge")[0].strip()[:2600], "dir": f.parent, "active": active})
    return out


def _collection(p: dict) -> str:
    return "persona-" + re.sub(r"[^a-z0-9]+", "-", p["name"].lower()).strip("-")


_indexed: set = set()


def knowledge(p: dict, query: str) -> str:
    """Search only this persona's folder."""
    col = _collection(p)
    try:
        if col not in _indexed:
            subprocess.run([*compat.tool("qmd"), "collection", "add", str(p["dir"]), "--name", col],
                           capture_output=True, timeout=30)
            subprocess.run([*compat.tool("qmd"), "update"], capture_output=True, timeout=60)
            _indexed.add(col)
        r = subprocess.run([*compat.tool("qmd"), "search", query, "-c", col, "-n", "3", "--json"],
                           capture_output=True, text=True, timeout=5)
        hits = [h for h in json.loads(r.stdout or "[]") if not h.get("file", "").endswith(("persona.md", "memory.md"))]
        return "\n".join(f"  - {h['title']}: " + re.sub(r"@@.*?@@[^\n]*\n", "", h.get("snippet", "")).replace("\n", " ")[:280]
                         for h in hits)
    except Exception:
        return ""


SYSTEM = """You run a live spoken round-table with {user}, who is thinking out loud about events,
reports and papers. The people at the table come from different walks of life:

{roster}

They are NOT here to challenge or debate {user}. They help {user} understand the event better by each
speaking from their own position in society:
- how the event looks and feels from where they stand, and how it actually affects people like them;
- the hidden information: signals, motives, incentives and second-order effects others would miss;
- the hidden direction: where they think this is heading and what to watch next.
They build on each other ("from where I sit…", "to add to what she said…"), connect the dots, and may see things
differently, but the tone is collaborative, concrete and grounded in real life, not abstract.

Write the NEXT round as {turns} turns, each on its own line, starting with the speaker's English name in
square brackets, exactly like:
[{first}] what they say

Rules:
- Only use the names above. Each turn is 1-3 short spoken sentences (under 50 words), plain talk.
- Respond to {user}'s LATEST message. Earlier conversation is background only: don't bring back old
  topics unless {user} does. A greeting or small talk gets a short, warm reply in kind from each person.
- For a greeting, a new topic or a broad question, every panelist speaks once, each from their own angle.
  For a follow-up aimed at one person, that person answers and at most one other adds to it.
- If {user} addresses someone by name or role (e.g. "let the rider talk" / "what does the official think"),
  that person speaks first. Otherwise pick whoever has the most revealing angle on this point.
- Use the SAME language as {user}'s last message (English by default; if they spoke Chinese, answer
  in Chinese). No markdown, lists or emoji.
- If someone was cut off ([interrupted]) and {user} asks them to continue, continue from where they stopped.
- After the round, stop and let {user} talk."""


def build_system(personas: list[dict], query: str, memory: str) -> str:
    roster = []
    for p in personas:
        kb = knowledge(p, query)
        mem = recall(p)
        roster.append(f"- {p['name']} ({p['label']}{' · ' + p['title'] if p.get('title') else ''}): {p['about']}"
                      + (f"\n  What {p['name']} said and learned in earlier sessions (stay consistent, build on it):\n{mem}" if mem else "")
                      + (f"\n  Their notes:\n{kb}" if kb else ""))
    s = SYSTEM.format(user=S.CFG["user"], roster="\n".join(roster), first=personas[0]["name"] if personas else "Name",
                 turns=f"1-{max(3, len(personas))}")
    s += "\n\nShared context:\n" + memory if memory else ""
    return s + ("\n\n" + S.lang_rule("Every panelist") if S.lang_rule() else "")


# ------------------------------------------------------------------ persona memory ----
# Once a day (first panel round), the PREVIOUS days' conversations are distilled into
# Personas/<Name>/memory.md: views stated, predictions made, what the user agreed with or corrected.
# persona.md is never changed automatically. One Haiku call per day, all personas together.
MEMORY_DAYS = 7          # look back this far for days not yet distilled
RECALL_CHARS = 1500      # how much of the memory goes into each round
_mem_lock = threading.Lock()


def memory_file(p: dict) -> Path:
    return p["dir"] / "memory.md"


def recall(p: dict) -> str:
    f = memory_file(p)
    if not f.exists():
        return ""
    text = f.read_text(encoding="utf-8")
    body = text[text.index("\n## "):].strip() if "\n## " in text else ""
    return body[-RECALL_CHARS:]


def _day_transcript(d, names: set) -> tuple[str, set]:
    import live
    f = S.note_path(d)
    if not f.exists():
        return "", set()
    lines, spoke = [], set()
    for _, who, body in live.ENTRY.findall(f.read_text(encoding="utf-8")):
        name = who.split("|")[-1]
        body = re.sub(r"\n> .*", "", "\n" + body).strip()
        if not body or name == S.CFG["agent"]:
            continue
        if name in names:
            spoke.add(name)
        elif name != S.CFG["user"]:
            continue
        lines.append(f"{name}: {body}")
    return "\n".join(lines), spoke


def _distilled(p: dict, day: str) -> bool:
    f = memory_file(p)
    return f.exists() and f"## {day}" in f.read_text(encoding="utf-8")


def distill_day(d, personas: list[dict]) -> int:
    """Write one day's lessons into each persona's memory.md. Returns how many personas got notes."""
    day = d.isoformat()
    names = {p["name"] for p in personas}
    talk, spoke = _day_transcript(d, names)
    todo = [p for p in personas if p["name"] in spoke and not _distilled(p, day)]
    if not todo:
        return 0
    sys_ = ("You keep the long-term memory of panelists in a discussion group. From the day's transcript, "
            "for each listed panelist write their memory notes in the language they mostly spoke. "
            "Reply with JSON only: {\"Name\": {\"views\": [...], \"predictions\": [...], \"feedback\": [...]}}. "
            "views = their own key judgments and positions (short, concrete); predictions = forecasts they made, "
            "with any timeframe, so they can be checked later; feedback = where " + S.CFG["user"] +
            " agreed with, pushed back on, or corrected them. Max 5 items each, empty list if none. "
            "Never include emails, phone numbers or other personal identifiers.")
    prompt = f"Panelists: {', '.join(p['name'] for p in todo)}\n\nTranscript of {day}:\n{talk[-20000:]}"
    raw = S.llm(prompt, sys_, kind="persona-memory")
    m = re.search(r"\{.*\}", raw, re.S)
    data = json.loads(m.group(0)) if m else {}
    n = 0
    for p in todo:
        notes = data.get(p["name"]) or {}
        f = memory_file(p)
        if not f.exists():
            f.write_text(f"---\ntype: persona-memory\ntags: [stanley, persona]\npersona: {p['name']}\n---\n"
                         f"# {p['name']} · {p['label']} · memory\n\nWritten once a day from [[Daily]] conversations. "
                         "Edit or delete anything; persona.md stays the source of who they are.\n", encoding="utf-8")
        parts = [f"\n## {day} ([[{S.day_str(d)}]])"]
        for key, title in (("views", "Views"), ("predictions", "Predictions (check later)"),
                           ("feedback", f"Feedback from {S.CFG['user']}")):
            items = [S.redact(str(x)) for x in notes.get(key) or []]
            if items:
                parts.append(f"**{title}**\n" + "\n".join(f"- {x}" for x in items))
        if len(parts) == 1:
            parts.append("- (nothing notable)")
        with open(f, "a", encoding="utf-8") as fh:
            fh.write("\n".join(parts) + "\n")
        n += 1
    return n


def ensure_memories() -> None:
    """Distill earlier days that haven't been distilled yet (never today: it's still going)."""
    import datetime as dt
    if not _mem_lock.acquire(blocking=False):
        return
    try:
        personas = load(include_inactive=True)
        today = dt.date.today()
        for back in range(MEMORY_DAYS, 0, -1):
            try:
                distill_day(today - dt.timedelta(days=back), personas)
            except Exception as e:
                print(f"persona memory failed for {today - dt.timedelta(days=back)}: {e}")
    finally:
        _mem_lock.release()


def _line_re(personas: list[dict]) -> re.Pattern:
    names = sorted({p["name"] for p in personas} | {p["label"] for p in personas}, key=len, reverse=True)
    alt = "|".join(re.escape(n) for n in names)
    # "[Investor] ...", "Investor: ...", "Investor ...", "**Investor**: ..." all accepted
    return re.compile(rf"^\s*\**\[?({alt})\]?\**\s*[:：-]?\s*(.+)$", re.I)


def run_round(text: str, history: list[dict], memory: str, cancelled):
    """Yield (persona, words) for each turn as the round streams in."""
    personas = load()
    by_name = {p["name"].lower(): p for p in personas} | {p["label"]: p for p in personas}
    line_re = _line_re(personas)
    convo = "\n".join(f"{m.get('name') or S.CFG['user']}: {m['content']}" for m in history[-24:])
    prompt = (f"Conversation so far:\n{convo}\n\n" if convo else "") + f"{S.CFG['user']}: {text}\n\nNext round:"

    def parse(line: str):
        m = line_re.match(line)
        if m:
            p = by_name.get(m.group(1).lower()) or by_name.get(m.group(1))
            if p and m.group(2).strip():
                return p, m.group(2).strip()
        return None

    buf = ""
    for tok in S.llm_stream(prompt, build_system(personas, text, memory), cancelled, kind="panel"):
        buf += tok
        while "\n" in buf:
            line, buf = buf.split("\n", 1)
            if (r := parse(line)):
                yield r
    if (r := parse(buf)):
        yield r


def public(personas: list[dict] | None = None) -> list[dict]:
    return [{k: v for k, v in p.items() if k not in ("dir", "about", "active")} for p in (personas or load())]


def roster() -> list[dict]:
    """Everyone, with whether they sit at the table."""
    return [{k: v for k, v in p.items() if k not in ("dir", "about")} for p in load(include_inactive=True)]


def set_active(name: str, on: bool) -> None:
    for f in PERSONAS.glob("*/persona.md"):
        meta, _ = _fm(f.read_text(encoding="utf-8"))
        if (meta.get("name") or f.parent.name) == name:
            t = f.read_text(encoding="utf-8")
            t = re.sub(r"^active:.*$", f"active: {'true' if on else 'false'}", t, count=1, flags=re.M) \
                if re.search(r"^active:", t, re.M) else t.replace("\n---\n", f"\nactive: {'true' if on else 'false'}\n---\n", 1)
            f.write_text(t, encoding="utf-8")
