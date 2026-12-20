"""Sort my day: sort a day of talking into topics, without needing the PDF.

You read reports out loud, say what you think, and tell Stanley what you did. All of it lands in
the Daily note, mixed together. This module:

  1. propose(day)  one Haiku call reads your lines of the day and proposes topics: each report or
                   article you read (matched to a reading you already have, if any), things you did,
                   and loose ideas. Nothing is written yet; the page lets you rename, merge or skip.
  2. apply(day, topics)  for each report / idea, one Haiku call (in parallel) writes
                   Reading/<title> · Spoken notes.md from what you read out loud (a section per day) and
                   adds your judgments to Reading/<title>.md, so "Done reading" (one-pager) and Practice work
                   from it. Then Daily/<day> Day summary.md indexes the day: what you read, did, thought.
"""
from __future__ import annotations

import datetime as dt
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import reading as R
import stanley as S

ENTRY = re.compile(r"^#### (\d\d:\d\d:\d\d) · \[\[([^\]|]+)(?:\|[^\]]*)?\]\][^\n]*\n(.*?)(?=^#### |^## |\Z)", re.M | re.S)
MARKERS = ("📄", "🗂")  # lines Stanley wrote itself (one-pager done, day index)
KINDS = {"reading": "Read", "activity": "Did", "idea": "Ideas"}
PROMPT_CHARS = 30_000


def state_file(day: dt.date) -> Path:
    return S.STATE_DIR / "topics" / f"{day.isoformat()}.json"


def index_file(day: dt.date) -> Path:
    return S.DAILY / f"{day.isoformat()} Day summary.md"


def entries(day: dt.date) -> list[dict]:
    """Your own lines of the day, numbered from 1."""
    f = S.note_path(day)
    if not f.exists():
        return []
    out, marker = [], ""
    for t, who, text in ENTRY.findall(f.read_text(encoding="utf-8")):
        text = re.sub(r"!\[\[[^\]]+\]\]", "", text).strip()
        m = re.match(r"📖 Started reading “(.+)”", text)
        if m and who == S.CFG["agent"]:  # "New report": everything after this is about that report
            marker = m.group(1)
            continue
        if who != S.CFG["user"] or not text or text.startswith(MARKERS):
            continue
        m = re.match(r"📖 \[\[([^\]]+)\]\] · (.*)", text, re.S)
        reading = m.group(1) if m else ""
        text = (m.group(2) if m else text.lstrip("💭 ")).strip()
        if len(re.sub(r"\W", "", text)) < 4:  # "hello?" / okay / um
            continue
        out.append({"n": len(out) + 1, "time": t[:5], "text": text, "reading": reading, "marker": marker})
    return out


def known_readings() -> list[str]:
    if not S.READING.exists():
        return []
    fs = [f for f in S.READING.glob("*.md") if " · " not in f.stem]
    return [f.stem for f in sorted(fs, key=lambda f: -f.stat().st_mtime)[:30]]


def _json(raw: str):
    return json.loads(raw[raw.find("{"): raw.rfind("}") + 1])


def _topic_title(topic: dict) -> str:
    # Keep the display title until safe_name makes the stem. Trimming a clipped
    # title again during apply can lose a space at the filename limit.
    title = re.sub(r"[\[\]|#^]", " ", str(topic.get("title", ""))).strip()
    return title[:S.READING_TITLE_CHARS] if topic.get("kind") == "activity" else title


# ------------------------------------------------------------------ 1. propose ----
PROPOSE = """Below is what {user} said to Stanley today (numbered, in time order). {user} reads reports and articles
out loud, says what they think, and also talks about what they did today.
Group these lines by topic.

Existing reading-note titles (for the same report, use this exact title; don't make up a new one):
{known}

Today's lines:
{lines}

Output JSON only:
{{"topics": [{{"title": "short title", "kind": "reading|activity|idea", "items": [numbers...], "summary": "one sentence on what this group is"}}], "skip": [numbers...]}}

Rules:
- reading: one report or article that was read (the text read aloud + the takes on it together).
  Use the existing title exactly if there is one. Otherwise use the report's name, up to {title_chars} characters.
- activity: things done today, people met, meetings.
- idea: a stand-alone idea unrelated to what was read.
- Each number goes in exactly one group; mic tests, greetings and meaningless fragments go in skip.
- One report spread over different times is still one group. Lines tagged [reading: X] belong to report X
  and use X as the title; when the report being read changes, it's a new group.
- Prefer fewer groups. Don't make a group for one or two lines of small talk (skip them).
- Write titles and summaries in {lang}."""


def propose(day: dt.date | None = None) -> dict:
    day = day or dt.date.today()
    es = entries(day)
    if not es:
        raise RuntimeError("Nothing from you today yet")
    lines, used = [], 0
    for e in es:
        l = f"{e['n']}. [{e['time']}]" + (f" [reading: {e['reading'] or e.get('marker')}]" if e["reading"] or e.get("marker") else "") + " " + e["text"][:400]
        used += len(l)
        if used > PROMPT_CHARS:
            break
        lines.append(l)
    known = known_readings()
    current = S.reading().get("title")
    out = _json(S.llm(PROPOSE.format(user=S.CFG["user"], known="\n".join(f"- {k}" for k in known) or "(none)",
                                     lines="\n".join(lines), lang=S.out_lang(), title_chars=S.READING_TITLE_CHARS),
                      "Output only valid JSON, nothing else.", kind="topics"))
    valid = {e["n"] for e in es}
    seen: set[int] = set()
    topics = []
    for t in out.get("topics", []):
        items = [int(i) for i in t.get("items", []) if str(i).isdigit() and int(i) in valid and int(i) not in seen]
        seen.update(items)
        title = _topic_title(t)
        if not items or not title:
            continue
        kind = t.get("kind") if t.get("kind") in KINDS else "idea"
        # An existing filename can end in a space where safe_name clipped the title.
        # Restore the full active title before the UI trims the suggestion again.
        if kind == "reading" and current and title not in known and title == S.safe_name(current).rstrip():
            title = current
        topics.append({"title": title, "kind": kind, "items": items, "summary": str(t.get("summary", "")).strip(),
                       "existing": S.safe_name(title) in known})
    prop = {"date": day.isoformat(), "entries": es, "topics": topics,
            "skip": sorted(valid - seen), "applied": None}
    state_file(day).parent.mkdir(parents=True, exist_ok=True)
    state_file(day).write_text(json.dumps(prop, ensure_ascii=False, indent=1), encoding="utf-8")
    return prop


def load(day: dt.date | None = None) -> dict:
    f = state_file(day or dt.date.today())
    return json.loads(f.read_text(encoding="utf-8")) if f.exists() else {}


# ------------------------------------------------------------------ 2. apply ----
REPORT = """{user} is reading “{title}”, reading the report out loud and now and then adding their own takes and
questions (marked). Below is exactly what {user} said (speech-to-text, with typos and broken sentences):

{lines}

Turn it into a reading report a colleague could read. Output only the Markdown below, no preamble or closing:

### Summary
(3-5 bullets: what the report is about, its core conclusions, the most important numbers)
### Report contents
(organized by the report's own sections, one level-4 heading per section, e.g. "#### 3.1.3 Provably fair and
self-custody"; if a section number is unclear, name it by topic. 2-6 bullets per section, compressing what
was read into clear points; keep numbers, company names and section numbers; only what {user} read, add nothing)
### To verify
(sentences marked [MY QUESTION], names or numbers the transcript garbled, places cut off mid-way; if none,
write "Nothing yet". Don't mention sentence numbers)

Sentences marked [MY TAKE] are {user}'s own views, not the report: keep them out of "Summary" and "Report
contents", and don't write a section of takes yourself. Having no marks at all is normal (they read the
report the whole time); don't mention the marks in the output.

Write in {lang}; keep proper nouns and key terms in their original form (e.g. provably fair, GGR, wagered
volume). Fix obvious transcription errors (e.g. probably fair → provably fair); put anything uncertain under
"To verify"."""


def _section(f: Path, day: str, title: str, body: str) -> None:
    """Replace (or add) this day's section of the "Spoken notes" note."""
    head = (f"---\ntype: reading-spoken\ntags: [stanley, reading]\nreport: \"[[{S.safe_name(title)}]]\"\n---\n"
            f"# {title} · Spoken notes\n\n> What I read out loud from this report and my takes at the time, "
            f"organized by Stanley, one section per day. The one-pager and Practice use it.\n")
    text = f.read_text(encoding="utf-8") if f.exists() else head
    text = re.sub(rf"\n## {day}\n.*?(?=\n## \d{{4}}-|\Z)", "", text, flags=re.S).rstrip() + "\n"
    f.write_text(text + f"\n## {day}\n\n{body.strip()}\n", encoding="utf-8")
    S.emit("spoken-notes.written", note=str(f), title=title, day=day)


def _report(day: dt.date, topic: dict, by_n: dict) -> dict:
    title = topic["title"]
    es = [by_n[i] for i in topic["items"] if i in by_n]
    labelled = R.classify([e["text"] for e in es], title=title)  # your own remarks vs. the report read aloud
    mine: list[tuple[str, str, str]] = []  # (time, label, sentence)
    lines = []
    for e, sents in zip(es, labelled):
        parts = []
        for sent, lab in sents:
            if lab in R.KINDS:
                mine.append((e["time"], lab, sent))
                if lab == "UNKNOWN":
                    continue
                sent = f"[MY {lab}] {sent}"
            parts.append(sent)
        if parts:
            lines.append(f"[{e['time']}] " + " ".join(parts))
    out = S.llm(REPORT.format(user=S.CFG["user"], title=title, lines="\n".join(lines)[:PROMPT_CHARS], lang=S.out_lang()),
                "You are a careful note organizer. Output only the requested format.", kind="topics")
    body = out.strip()
    body = body[body.find("### "):] if "### " in body else body
    body = re.sub(r"\n### My takes\n.*?(?=\n### |\Z)", "", body, flags=re.S)  # we write that one ourselves
    js = [(t, sent) for t, lab, sent in mine if lab == "TAKE"]
    mj = "\n### My takes\n" + ("\n".join(f"- \"{sent}\" ({t})" for t, sent in js) if js
                                else "- None yet: this time it was mostly the report read out loud.") + "\n"
    body = body.replace("\n### To verify", mj + "\n### To verify", 1) if "\n### To verify" in body else body + "\n" + mj
    note = S.reading_note(title)
    _section(R.spoken_file(title), day.isoformat(), title, body)
    added = 0
    for t, lab, sent in mine:
        when = dt.datetime.combine(day, dt.time.fromisoformat(t))
        added += S.add_judgment(title, sent, when, R.KINDS[lab]) and lab == "TAKE"
    return {"title": title, "kind": topic["kind"], "note": str(note), "spoken": str(R.spoken_file(title)),
            "judgments": added, "questions": sum(lab == "QUESTION" for _, lab, _ in mine), "lines": len(es)}


def apply(day: dt.date | None, topics: list[dict]) -> dict:
    """Write the topic notes and the day's index. topics: [{title, kind, items}] as edited on the page."""
    day = day or dt.date.today()
    prop = load(day)
    by_n = {e["n"]: e for e in prop.get("entries") or entries(day)}
    merged: dict[tuple[str, str], dict] = {}  # activities don't write reading notes
    for t in topics:
        title = _topic_title(t)
        kind = t.get("kind")
        items = [int(i) for i in t.get("items", []) if int(i) in by_n]
        if not title or kind not in KINDS or not items:
            continue
        key = ("activity", title) if kind == "activity" else ("note", S.safe_name(title))
        m = merged.setdefault(key, {"title": title, "kind": kind, "items": [], "summary": t.get("summary", "")})
        m["items"] = sorted(set(m["items"] + items))
    todo = [t for t in merged.values() if t["kind"] in ("reading", "idea")]
    with ThreadPoolExecutor(4) as ex:
        done = list(ex.map(lambda t: _report(day, t, by_n), todo))
    f = write_index(day, list(merged.values()), by_n)
    prop.update({"topics": list(merged.values()), "applied": dt.datetime.now().isoformat(timespec="minutes"),
                 "results": done, "index": str(f)})
    state_file(day).parent.mkdir(parents=True, exist_ok=True)
    state_file(day).write_text(json.dumps(prop, ensure_ascii=False, indent=1), encoding="utf-8")
    return prop


def write_index(day: dt.date, topics: list[dict], by_n: dict) -> Path:
    def span(t):
        ts = [by_n[i]["time"] for i in t["items"]]
        return ts[0] if len(set(ts)) == 1 else f"{min(ts)}–{max(ts)}"
    out = [f"---\ndate: {day.isoformat()}\ntype: stanley-day-index\ntags: [stanley, daily]\n---\n"
           f"# {day.isoformat()} · Day summary\n\n← [[{day.isoformat()}]] (full log)\n"]
    for kind, head in (("reading", "## Read today"), ("activity", "## Did today"), ("idea", "## Ideas")):
        ts = [t for t in topics if t["kind"] == kind]
        if not ts:
            continue
        out.append(f"\n{head}\n")
        for t in sorted(ts, key=span):
            s = f" — {t['summary']}" if t.get("summary") else ""
            if kind == "activity":
                out.append(f"- **{span(t)}** {t['title']}{s}")
                continue
            one = R.onepager_file(t["title"])
            extra = f" · [[{one.stem}|One-pager]]" if one.exists() else ""
            out.append(f"- **{span(t)}** [[{S.safe_name(t['title'])}]] · "
                       f"[[{R.spoken_file(t['title']).stem}|Spoken notes]]{extra}{s}")
    f = index_file(day)
    first = not f.exists()
    f.write_text("\n".join(out) + "\n", encoding="utf-8")
    if first:
        S.append_entry(S.CFG["agent"], f"🗂 Day summary → [[{f.stem}]]", None, dt.datetime.now(), source="text")
    S.emit("day-summary.written", note=str(f), day=day.isoformat())
    return f
