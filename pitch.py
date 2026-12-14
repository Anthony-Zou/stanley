"""Practice mode: after reading a report, pitch what you found and get grilled.

A scenario puts one role on stage (boss, merchant customer, interviewer, investor). You give a
~60-second pitch: what you found, why it matters, what you propose. The role stays in character and
asks pointed questions grounded in the report and your one-pager, one at a time, reacting to how you
answered. "End and review" writes a coaching card to Stanley/Pitch/ (linked from the reading note and the
Daily note): did you lead with the conclusion, where you rambled, your most convincing line, how you
handled the questions, one thing to change next time, plus timing and speaking rate, so progress can
be tracked across sessions (the numbers are in the frontmatter).

This is deliberately separate from the panel: the panel helps you understand, this tests you.
"""
from __future__ import annotations

import datetime as dt
import re
import threading

import stanley as S

PITCH_DIR = S.VAULT / "Pitch"
MAX_QUESTIONS = 4

ROLES = {
    "boss": {"label": "Boss", "title": "Briefing", "look": "stanley_warm", "voice_en": "Miles", "voice_zh": "kokoro:zm_009|Han (Premium)",
             "who": "{user}'s direct manager, who leads the team. Busy and practical: only cares what this does for the "
                    "team and the business, what it costs, where the risk is, and why now. Hates long background, "
                    "wants the conclusion first.",
             "goal": "brief the boss on what they learned from the report and win support for a small experiment"},
    "client": {"label": "Client", "title": "Pitch", "look": "vrm:Sendagaya_Shino.vrm", "voice_en": "Pippa", "voice_zh": "kokoro:zf_059|Tingting",
               "who": "a small-business owner, always busy and wary of anything new. Only cares about making more money, "
                      "less hassle, whether the process has to change, what it costs, and who is responsible if it "
                      "goes wrong. Doesn't know the jargon and will say \"I don't follow\" straight away.",
               "goal": "turn the report's findings into useful advice for the client and convince them to try it"},
    "interview": {"label": "Interviewer", "title": "Interview", "look": "vrm:Seed-san.vrm", "voice_en": "Lottie", "voice_zh": "kokoro:zf_005|Tingting",
                  "who": "a senior interviewer (fintech / AI). Probes the reasoning, the evidence, and the candidate's own "
                         "judgment and contribution; asks things like \"what if you're wrong?\" and \"how would you check?\"",
                  "goal": "explain their understanding of and view on this industry clearly in an interview"},
    "investor": {"label": "Investor", "title": "Investor", "look": "vrm:HairSample_Male.vrm", "voice_en": "Spencer", "voice_zh": "kokoro:zm_029|Rocko (Chinese (China mainland))",
                 "who": "a demanding investor. Asks how big the market is, why now, what the evidence is, what competitors "
                        "will do, the biggest risk, and why you. Cuts off vague talk and wants concrete numbers.",
                 "goal": "use the report's insights to convince the investor this direction is worth backing"},
}

_lock = threading.Lock()
session: dict | None = None  # {scenario, title, started, turns:[{who, text, secs}]}


def active() -> bool:
    return session is not None


def public() -> dict:
    s = session
    roles = {k: {"label": v["label"], "title": v["title"], "look": v["look"],
                 "voice": {"en": v["voice_en"], "zh": v["voice_zh"]}} for k, v in ROLES.items()}
    if not s:
        return {"active": False, "roles": roles}
    return {"active": True, "roles": roles, "scenario": s["scenario"], "title": s["title"],
            "questions": sum(1 for t in s["turns"] if t["who"] != "me")}


def _context(query: str = "") -> str:
    """The one-pager if there is one, else report passages; empty when nothing is being read."""
    import reading as R
    r = S.reading()
    if not r.get("title"):
        return ""
    one = R.onepager_file(r["title"])
    parts = [f"Report: “{r['title']}”"]
    if one.exists():
        parts.append("The one-pager {user} wrote after reading:\n".format(user=S.CFG["user"]) + one.read_text(encoding="utf-8").split("\n---\n", 1)[-1][:3000])
    text = R.report_text(r["title"])
    if text:
        ex = R.excerpts(text, query or r["title"], k=3, size=800)
        parts.append("Excerpts from the report:\n" + "\n---\n".join(ex))
    return "\n\n".join(parts)


def start(scenario: str) -> tuple[dict, str]:
    """Begin a session; returns (role, opening line)."""
    global session
    role = ROLES.get(scenario) or ROLES["boss"]
    title = S.reading().get("title", "")
    with _lock:
        session = {"scenario": scenario if scenario in ROLES else "boss", "title": title,
                   "started": dt.datetime.now(), "turns": []}
    subject = f"what you found in “{title}”" if title else "an idea you've been thinking about"
    opening = {
        "boss": f"Okay, you have one minute. Tell me {subject}, and why we should care.",
        "client": "You said this could help my business? One minute, go.",
        "interview": f"Let's start. Take one minute: tell me {subject}, and your own view.",
        "investor": f"One minute. Tell me {subject}, and why I should care.",
    }[session["scenario"]]
    session["turns"].append({"who": role["label"], "text": opening, "secs": None})
    return role, opening


SYSTEM = """In a speaking-practice session you play: {who}
Scenario: {user} wants to {goal}. {user} is practising how to explain and persuade. Your job is to ask
questions the way the real person would, so the practice feels pressured but fair.

{context}

Rules:
- Stay in character. Don't teach, don't comment on speaking technique, no "great question" pleasantries.
- Say 1-3 spoken sentences each time: first a short, honest reaction to what {user} just said (if they
  dodged, say "you didn't answer my question"), then ONE specific, pointed question about the report.
- Ask from what your character really cares about; go after whatever {user} said most vaguely, with the
  least evidence, or that matters most.
- You have asked {asked} questions. After question {max}, stop asking and close in one sentence, like
  "Okay, got it, let's leave it there for today."
- Write only spoken words: no lists, markdown, emoji, or stage directions like (frowns). Speak {lang}.
{lang_rule}"""


def turn(text: str, secs: float | None) -> tuple[dict, str]:
    """The user said something; the role answers in character."""
    s = session
    if not s:
        raise RuntimeError("Practice has not started")
    role = ROLES[s["scenario"]]
    s["turns"].append({"who": "me", "text": text, "secs": round(secs, 1) if secs else None})
    asked = sum(1 for t in s["turns"] if t["who"] != "me") - 1  # minus the opening line
    convo = "\n".join(("{u}: ".format(u=S.CFG["user"]) if t["who"] == "me" else "You: ") + t["text"] for t in s["turns"])
    lang = S.out_lang()
    system = SYSTEM.format(who=role["who"].format(user=S.CFG["user"]), user=S.CFG["user"], goal=role["goal"],
                           context=_context(text), asked=asked, max=MAX_QUESTIONS, lang=lang,
                           lang_rule=S.lang_rule("you"))
    out = S.llm(f"The conversation so far:\n{convo}\n\nYour turn.", system=system, kind="pitch").strip()
    out = re.sub(r"^(You|{label})[：:]\s*".format(label=role["label"]), "", out)
    out = re.sub(r"[（(][^（）()\d]{1,10}[）)]", "", out).strip()  # stage directions are not spoken
    s["turns"].append({"who": role["label"], "text": out, "secs": None})
    return role, out


# ------------------------------------------------------------------ coaching card ----
COACH_SYSTEM = ("You are {user}'s speaking coach: direct, specific and kind. {user} is practising briefing and "
                "persuading out loud, to speak better in meetings and interviews.")
COACH = """Scenario: {scenario} (audience: {role})
{topic}

Below is the practice transcript (speech-to-text, may contain errors; brackets show how many seconds that
part actually took):
{convo}

Write a coaching card in Markdown, using only these level-2 headings, 1-3 bullets each, under 300 words:
## In one line
## Did you lead with the conclusion?
## Where you rambled
## Your most convincing line
## Handling the questions
## Change one thing next time

Rules:
- Quote {user}'s own words in "quotes" and point to the exact sentence.
- "Did you lead with the conclusion?": check whether the first two sentences of the pitch state the
  finding and the proposal.
- "Handling the questions": for each one, was it answered directly, with evidence, without being led off.
- "Change one thing next time": only one thing, with a rewrite they can say as-is.
- No title, preamble or closing. Write in {lang}."""


def finish() -> tuple[str, str, dict]:
    """End the session: coaching card → Stanley/Pitch/. Returns (path, markdown body, stats)."""
    global session
    with _lock:
        s, session = session, None
    if not s or not any(t["who"] == "me" for t in s["turns"]):
        raise RuntimeError("Nothing to review yet: you haven't said anything")
    role = ROLES[s["scenario"]]
    mine = [t for t in s["turns"] if t["who"] == "me"]
    first = mine[0]
    secs = [t["secs"] for t in mine if t["secs"]]
    chars = sum(len(re.sub(r"\s", "", t["text"])) for t in mine if t["secs"])
    stats = {"pitch_secs": first["secs"], "rate_cpm": round(chars / sum(secs) * 60) if secs else None,
             "questions": max(0, sum(1 for t in s["turns"] if t["who"] != "me") - 1), "turns": len(mine)}
    convo = "\n".join((f"{S.CFG['user']}" + (f" ({t['secs']} s)" if t["secs"] else "") if t["who"] == "me" else role["label"])
                      + ": " + t["text"] for t in s["turns"])
    body = S.llm(COACH.format(scenario=role["goal"], role=role["label"], user=S.CFG["user"], convo=convo,
                              topic=f"Topic: findings from “{s['title']}”" if s["title"] else "", lang=S.out_lang()),
                 system=COACH_SYSTEM.format(user=S.CFG["user"]), kind="pitch").strip()
    body = body[body.find("## "):] if "## " in body else body
    body = re.split(r"\n-{3,}\s*\n", body)[0].strip()
    now = dt.datetime.now()
    PITCH_DIR.mkdir(parents=True, exist_ok=True)
    name = f"{now.strftime('%Y-%m-%d %H%M')} {role['label']}" + (f" · {S.safe_name(s['title'])[:60]}" if s["title"] else "")
    f = PITCH_DIR / f"{name}.md"
    timing = []
    if stats["pitch_secs"]:
        timing.append(f"Opening pitch {stats['pitch_secs']:.0f} s (target 60 s)")
    if stats["rate_cpm"]:
        timing.append(f"about {stats['rate_cpm']} characters/min")
    timing.append(f"{stats['questions']} follow-up questions")
    transcript = "\n".join(f"> **{S.CFG['user'] if t['who'] == 'me' else role['label']}**: {t['text']}" + ("\n>" if i < len(s["turns"]) - 1 else "")
                           for i, t in enumerate(s["turns"]))
    f.write_text(
        "---\ntype: pitch-practice\ntags: [stanley, pitch]\n"
        f"date: {now.date().isoformat()}\nscenario: {s['scenario']}\n"
        + (f"report: \"[[{S.safe_name(s['title'])}]]\"\n" if s["title"] else "")
        + "".join(f"{k}: {v}\n" for k, v in stats.items() if v is not None)
        + f"---\n# Practice feedback · {role['label']}{(' (' + s['title'] + ')') if s['title'] else ''}\n\n> "
        + " · ".join(timing) + "\n\n" + body + "\n\n## Transcript\n\n" + transcript + "\n",
        encoding="utf-8")
    if s["title"]:
        import reading as R
        note = S.READING / f"{S.safe_name(s['title'])}.md"
        if note.exists():
            with open(note, "a", encoding="utf-8") as fh:
                fh.write(f"\n**Practice** {now.strftime('%Y-%m-%d %H:%M')} · {role['label']} → [[{f.stem}]]\n")
    S.append_entry(S.CFG["user"], f"🎤 Practice ({role['label']}) → [[{f.stem}]]", None, now, source="text")
    S.emit("practice.card", note=str(f), title=s["title"], scenario=s["scenario"], stats=stats)
    card = f"# Practice feedback · {role['label']}\n\n> " + " · ".join(timing) + "\n\n" + body
    return str(f), card, stats


def cancel() -> None:
    global session
    with _lock:
        session = None
